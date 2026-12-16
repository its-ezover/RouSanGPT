"""The video script, made better after the AI writes it (polish): one pass after another,
in the order PASSES gives. Split out of video_tools.py; it uses video_tools (vt) for the
shared things (the AI, scenes, slides), so a test that replaces vt._ask_json replaces it
here too. Import video_tools, not this module, first."""
import hashlib
import json
import re

from pydantic import BaseModel

import slide_lines
import video_beats
import video_rules
import visual_kit

import video_tools as vt
from video_rules import (  # noqa: E402,F401  (the rules live in video_rules.py)
    TERM_WORDS,
    MUST_COVER_SCENES,
    REMIND_MOST,
    SLIDE_WINS,
    ELSEWHERE_FITS,
    ELSEWHERE_MOST,
)


def polish_plan(topic, board, plan, on_status=None):
    """A lesson plan's script made better without changing its scenes or pictures (the
    plan fixed them): no repeats, every NEW term explained, no padding, every must_say
    sentence kept, then put back on its plan (lesson_plans.follow)."""
    import lesson_plans
    request = vt.REQUEST.get() or ""
    if lesson_plans.written(plan):            # reviewed words: kept as written
        return lesson_plans.follow(plan, board, request)
    board = without_repeats(board)
    board = explain_terms(topic, board, on_status)
    board = no_padding(topic, board)
    board = keep_must_lines(board)
    board = with_numeric_think(topic, video_rules.safe_question(board))
    return lesson_plans.follow(plan, board, request)


def keep_must_lines(board):
    """The script still saying every part of its must-cover sub-topics (board.must_lines,
    recorded when their scenes were made): a part no scene says any more (a later pass
    rewrote or dropped it) is put back, in the scene that says most of the rest of its
    sub-topic, before its closing "So ..." sentence."""
    if not board.must_lines:
        return board
    said = [video_beats.split_sentences(s.narration) for s in board.scenes]
    groups = {}
    for entry in board.must_lines:
        name, pattern, line = (entry.split("\t") + ["", "", ""])[:3]
        groups.setdefault(name, []).append((pattern, line))
    for name, parts in groups.items():
        for pattern, line in parts:
            if not line or any(re.search(pattern, " ".join(x), re.I) for x in said):
                continue
            score = [(sum(1 for p, _ in parts if re.search(p, " ".join(x), re.I)), -k, k)
                     for k, x in enumerate(said[1:-1], start=1)]
            if not score:
                continue
            k = max(score)[2]
            at = len(said[k]) - 1 if said[k] and re.match(r"\s*So\b", said[k][-1]) else len(said[k])
            said[k].insert(at, line)
            print(f"  (put back in scene {k + 1}: {line[:60]!r})", flush=True)
    return board.model_copy(update={"scenes": [s.model_copy(update={"narration": " ".join(x)})
                                               for s, x in zip(board.scenes, said)]})


LESSON_PROMPT = """You are RouSanGPT, the tutor. Explain "{topic}" as one complete lesson for a
video, in plain text (no Markdown tables, no emojis), following the teaching style and
the video rules below, in this order:
1. why it matters: the problem it solves, in one sentence;
2. what it builds on: a reminder of at most 2 sentences (never a lesson of its own);
3. every NEW term of this topic, explained in plain words (never the basic course words);
4. how it works, step by step;
5. a worked example with the course's own numbers, every operation written out;
6. common mistakes;
7. in short: the main points.
Use ONLY facts supported by these course excerpts:
{context}

{style}"""

class Lesson(BaseModel):
    lesson: str


class Prediction(BaseModel):
    question: str
    answer: str

PREDICT_PROMPT = """Scene {number} of a short video about "{topic}" works out a result:
{narration}
Write a question (at most 15 words) that asks the student to GUESS this result before
the scene shows it (two choices are best: faster or slower, bigger or smaller), and its
answer in one short sentence with the scene's own numbers. No countdown. The scene's
picture is shown next to the question: it may ask about that picture; put the numbers it
needs in the question."""

# a question that points at something on the screen: the Predict card comes before the scene's picture
_ON_SCREEN = re.compile(r"\b(?:diagrams?|pictures?|figures?|slides?|images?|tables?|graphs?|charts?|drawings?|"
                        r"illustrations?|screen|shown|pictured|depicted|displayed|"
                        r"(?:this|these|the above|the below) (?:network|topology|setup|layout|example|subnets?|"
                        r"routers?|hosts?|links?))\b", re.I)

def needs_picture(question):
    """True when a Predict question can only be answered by looking at the scene's picture
    ("How many subnets are in this network diagram?"): it is asked before the picture."""
    return bool(_ON_SCREEN.search(str(question or "")))

def with_prediction(topic, board):
    """The storyboard with its "Predict" question set when it works out a result: the
    topic's own (key_facts.json), else the script's, else one asked from Gemini. Never
    the first or the last scene."""
    import course_facts
    known = course_facts.prediction(f"{topic} {board.video_title}", board.scenes)
    if known:
        question, answer, k = known
        return board.model_copy(update={"predict_question": question, "predict_answer": answer,
                                        "predict_before": k + 1})
    none = {"predict_question": "", "predict_answer": "", "predict_before": 0}
    if board.predict_question.strip() and 1 < board.predict_before < len(board.scenes):
        if not needs_picture(board.predict_question) or board.scenes[board.predict_before - 1].diagram_type != "none":
            return board                      # its picture is on the Predict card (scene_picture)
        print(f"  (prediction asks about a picture not shown yet, asked again: {board.predict_question!r})", flush=True)
        board = board.model_copy(update=none)
    worked = [k for k in range(1, len(board.scenes) - 1) if video_beats.worked_example(board.scenes[k])]
    if not worked:
        return board.model_copy(update=none)
    k = worked[0]
    got = vt._ask_json(PREDICT_PROMPT.format(number=k + 1, topic=topic, narration=board.scenes[k].narration),
                    Prediction, "prediction question", fast=True)
    if not got or not got.question.strip():
        return board
    if needs_picture(got.question) and board.scenes[k].diagram_type == "none":
        print(f"  (prediction left out: it asks about a picture not shown yet: {got.question!r})", flush=True)
        return board.model_copy(update=none)
    return board.model_copy(update={"predict_question": video_rules.no_countdown(got.question),
                                    "predict_answer": video_rules.no_countdown(got.answer), "predict_before": k + 1})

TERMS_PROMPT = """A student of this course watches this video about "{topic}" (its plan, JSON,
below). The student already knows the basic course words ({basic}). Go through the
scenes IN ORDER and list every NEW technical term, acronym, symbol or notation of this
topic (for example "prefix", "/24", "broadcast", "XOR", "modulo", "octet") that a scene's
narration USES before the video has explained it: not in that scene before it, and not
in an earlier scene. For each one give: the scene number (from 1), the term exactly as it
is written in that narration, and ONE short sentence (at most 18 words) that says what it
is, plainly and without any comparison or analogy, to be said right after the sentence
that first uses it. Use only facts from the plan and the course. Never list everyday
words or the basic course words, and never a term already explained where it is first
used or before.

THE PLAN (JSON):
{plan}"""

class Term(BaseModel):
    scene: int
    term: str
    explanation: str

class Terms(BaseModel):
    terms: list[Term]


def explain_terms(topic, board, on_status=None):
    """The storyboard with every term a beginner would not know explained where it is
    first used: the AI lists the terms used before they are explained (and a one-sentence
    explanation of each); the code puts each explanation right after the first sentence
    that uses the term (only when the term is really there, once per video, never with a
    known mistake) and keeps them in board.glossary, so the beats keep them too."""
    if len(board.scenes) < 2:
        return board
    vt._say(on_status, "Checking that every term is explained...")
    about = video_beats.video_about(f"{topic} {vt.REQUEST.get() or ''}")
    basic = [t for t in video_beats.BASIC_TERMS if not video_beats._about(t, about)]
    got = vt._ask_json(TERMS_PROMPT.format(topic=topic, basic=", ".join(basic), plan=board.model_dump_json(
        indent=1, include={"video_title": True, "scenes": {"__all__": {"title", "bullets", "narration"}}})),
        Terms, "terms to explain")
    if not got or not got.terms:
        return board
    import fact_check
    said = [video_beats.split_sentences(s.narration) for s in board.scenes]
    glossary, done = list(board.glossary), set()
    for t in got.terms:
        k, term, why = t.scene - 1, t.term.strip(), " ".join(t.explanation.split())
        if not (0 <= k < len(said)) or not term or term.lower() in done or not why:
            continue
        if len(why.split()) > TERM_WORDS or fact_check.mistakes(why):
            continue
        if any(re.fullmatch(video_beats._plural(b), term, re.I) for b in basic) or \
                video_beats.padding_reason(why, board.scenes[k], about):
            continue                          # a basic course word, or an analogy: never said
        why = why[0].upper() + why[1:] + ("" if why[-1] in ".!?" else ".")
        where = re.compile(rf"(?<![\w/]){re.escape(term)}(?![\w])", re.I)
        first = next((j for j, x in enumerate(said[k]) if where.search(x)), None)
        if first is None or any(video_beats.same_idea(why, x) for x in said[k]):
            continue
        said[k].insert(first + 1, why)
        done.add(term.lower())
        glossary.append(f"{k}\t{term}\t{why}")
        print(f"  (term explained in scene {k + 1}: {term!r})", flush=True)
    if not done:
        return board
    return board.model_copy(update={"glossary": glossary, "scenes": [
        s.model_copy(update={"narration": " ".join(x)}) for s, x in zip(board.scenes, said)]})

def key_patterns(topic):
    """The "said" patterns of the topic's key facts, must-cover sub-topics and conclusion."""
    import course_facts
    entry = course_facts.key_facts(f"{topic} {vt.REQUEST.get() or ''}") or {}
    groups = list(entry.get("facts") or []) + list(entry.get("must_cover") or []) + \
        ([entry["conclusion"]] if entry.get("conclusion") else [])
    return [p for f in groups for p in f.get("said") or []]


def key_sentence(topic, board=None):
    """keep(sentence): True for a sentence that says one of the topic's key facts or
    must-cover parts (key_facts.json "said" patterns), or a must-cover line the script
    recorded (board.must_lines). Padding never takes these out."""
    patterns = key_patterns(topic)
    lines = {x.split("\t")[2] for x in (getattr(board, "must_lines", None) or []) if x.count("\t") >= 2}

    def keep(sentence):
        return sentence in lines or any(re.search(p, sentence, re.I) for p in patterns)
    return keep


def no_padding(topic, board):
    """The storyboard without padding sentences (video_beats.padding: filler, a generic
    consequence, a basic word defined, an analogy its slide does not make, a second "why
    it matters" in a scene), whatever the topic. Key facts are kept (key_sentence)."""
    about = video_beats.video_about(f"{topic} {vt.REQUEST.get() or ''}")
    keep = key_sentence(topic, board)
    scenes = []
    for k, scene in enumerate(board.scenes):
        said = video_beats.split_sentences(scene.narration)
        dropped = video_beats.padding(said, scene, about, keep)
        if dropped and len(dropped) < len(said):
            for j, why in dropped:
                print(f"  (padding left out of scene {k + 1}: {said[j][:60]!r}: {why})", flush=True)
            scene = scene.model_copy(update={"narration": video_beats.without_padding_text(
                scene.narration, scene, about, keep)})
        scenes.append(scene)
    glossary = [g for g in board.glossary if not video_beats.padding_reason(g.split("\t")[-1], None, about)]
    return board.model_copy(update={"scenes": scenes, "glossary": glossary})


THINK_PROMPT = """A short educational video about "{topic}" works out these results:
{worked}
Write a "Pause and think" question for its end (at most 20 words) that asks the student
to WORK OUT one number like those, with different numbers than the video's own, and its
answer (at most 40 words) with the working ("2^6 - 2 = 62 hosts, because..."). Use only
rules the video teaches. Digits, not words, for numbers."""

class ThinkQuestion(BaseModel):
    question: str
    answer: str

class ThinkInputs(BaseModel):
    question: str
    inputs: list[str]

THINK_INPUTS_PROMPT = """A short educational video about "{topic}" works out this calculation: {about}
The course's own example gives: {example}
Write a "Pause and think" question for its end (at most 20 words) that asks the student to
work out the result for NEW inputs (different from the video's, small enough to do by
hand), with every input written in the question, and give those inputs in this exact
format: {inputs}. Digits, not words, for numbers. Do NOT give the answer: the app works it
out."""

def computed_think(topic, kind):
    """(question, answer) of a "Pause and think" for any topic with a calculation: the AI
    picks new inputs for the topic's explainer and writes the question; the ANSWER is the
    explainer's own result, worked out by code. None when it cannot be worked out."""
    entry = visual_kit.KINDS.get(kind) or {}
    if not entry or "no inputs" in entry.get("inputs", ""):
        return None
    try:
        example = str(visual_kit.build(kind, []).get("result") or "")
    except Exception:
        example = ""
    prompt = THINK_INPUTS_PROMPT.format(topic=topic, about=entry["about"], example=example, inputs=entry["inputs"])
    default = re.search(r"default (\[[^\]]*\])", entry["inputs"])
    if default:
        prompt += f"\nNever use the course's own inputs {default.group(1)}."
    for attempt in range(3):                  # again when its inputs are the course's, fail, or are not in the question
        got = vt._ask_json(prompt, ThinkInputs, "numeric question", fast=True)
        if not got or not got.inputs:
            return None
        unsaid = [x for x in got.inputs if len(x) <= 40 and re.sub(r"\s+", "", x).lower()
                  not in re.sub(r"\s+", "", got.question).lower()]
        if unsaid or not re.search(r"\d", got.question):   # the student cannot answer without them
            prompt += f"\n\nWrite every input in the question itself; {unsaid or got.inputs} are missing from it."
            continue
        try:
            result = str(visual_kit.build(kind, got.inputs).get("result") or "").strip()
        except Exception as e:
            print(f"  (numeric question: its inputs cannot be worked out: {str(e)[:80]})", flush=True)
            prompt += f"\n\nThe inputs {got.inputs} cannot be worked out ({str(e)[:120]}): give valid ones."
            continue
        if result == example:
            prompt += f"\n\nThe inputs {got.inputs} are the course's own example: choose DIFFERENT inputs."
            continue
        if not result or len(result.split()) > 40:
            return None
        return got.question.strip(), result[0].upper() + result[1:] + ("" if result.endswith(".") else ".")
    return None

def with_numeric_think(topic, board):
    """A topic with calculations ends on a "Pause and think" question that asks for a
    NUMBER: the topic's own, worked out by code (course_facts.think_question), else one
    asked from Gemini when the script's has no number (kept only when both the question
    and its answer have numbers)."""
    import course_facts
    about = f"{topic} {vt.REQUEST.get() or ''}"
    seed = int(hashlib.sha256(board.video_title.encode()).hexdigest(), 16) % 1000
    said = " ".join([board.predict_question, board.predict_answer] + [s.narration for s in board.scenes])
    known = None
    for k in range(10):                        # not a prefix the video (or its Predict question) already uses
        known = course_facts.think_question(about, seed + k)
        if not known or not any(p in said for p in re.findall(r"/\d+", known[0])):
            break
    if known:
        return board.model_copy(update={"think_question": known[0], "think_answer": known[1]})
    kind = course_facts.worked_kind(about)
    if not kind:
        return board
    computed = computed_think(topic, kind)     # any subject: the answer worked out by the topic's explainer
    if computed:
        return video_rules.safe_question(board.model_copy(update={"think_question": computed[0],
                                                                  "think_answer": computed[1]}))
    if re.search(r"\d", board.think_question):
        return board
    worked = "\n".join(f"- {s.title}: {s.narration[:400]}" for s in board.scenes[1:-1]
                       if re.search(r"\d", s.narration))
    got = vt._ask_json(THINK_PROMPT.format(topic=topic, worked=worked or "(its scenes)"), ThinkQuestion,
                    "numeric question", fast=True) if worked else None
    if got and re.search(r"\d", got.question) and re.search(r"\d", got.answer):
        return video_rules.safe_question(board.model_copy(update={"think_question": got.question.strip(),
                                                                  "think_answer": got.answer.strip()}))
    return board

ADD_SCENE_PROMPT = """This is the plan of a short educational video about "{topic}" (JSON).
It leaves out a part the topic must cover: {about}.
Write ONE new scene that teaches it (it goes {where}), following these
rules. Teach it like a patient teacher: what each NEW term means, every step of the
calculation with its numbers, WHY each step is done, and what the result means; it is
about the topic itself, never a neighbouring one. Say every number and address in full (never "this block"). Use ONLY facts
supported by these course excerpts:
{context}
{picture}
{rules}

THE PLAN (JSON):
{plan}"""


_GENERATED = ("topology", "flowchart", "none")         # drawings a real slide can replace

def slide_match(scene, name, number):
    """How well a lecture slide shows what a scene says: the scene's numbers the slide
    shows (each worth 2; small counts are not counted) and the words they share."""
    try:
        lines = slide_lines.lines(name, number, read_pictures=False)
    except Exception:
        lines = []
    text = " ".join(line["text"] for line in lines)
    if not text:
        return 0.0
    said = " ".join([scene.title, *scene.bullets, scene.narration])
    heading = " ".join(line["text"] for line in lines[:2])          # the slide's title: about the same thing?
    if not set(video_beats._idea_words(heading)) & set(video_beats._idea_words(" ".join([scene.title, *scene.bullets]))):
        return 0.0
    shown = slide_lines.numbers_in(text)
    numbers = {m for m in re.findall(r"(?<![\d.])(?:\d*\.\d+|\d+)", said) if float(m) > slide_lines.SMALL}
    supported = sum(1 for m in numbers if not slide_lines.unsupported(m, shown))
    words = set(video_beats._stems(said)) & set(video_beats._stems(text))
    return 2.0 * supported + 0.5 * len(words) if supported >= 2 else 0.0


def prefer_slides(topic, board):
    """Real slides win over new drawings: a middle scene drawn as a network, a flowchart
    or bullets becomes the lecture slide that shows its numbers and words (each slide
    once). Its narration stays: the camera zooms in on the lines it explains."""
    slides = vt.course_slides(topic, 10)
    if not slides or len(board.scenes) < 3:
        return board
    scenes = list(board.scenes)
    used = {(s.slide_file, s.slide_number) for s in scenes if s.diagram_type == "course_slide"}
    for k in range(1, len(scenes) - 1):
        scene = scenes[k]
        if scene.diagram_type not in _GENERATED:
            continue
        best = max(((slide_match(scene, name, n), name, n) for name, n, _ in slides if (name, n) not in used),
                   default=(0.0, "", 0))
        if best[0] < SLIDE_WINS:
            continue
        print(f"  (scene {k + 1}: lecture slide {best[2]} instead of a new {scene.diagram_type} "
              f"(match {best[0]:.1f}))", flush=True)
        blank = {name: ([] if isinstance(v, list) else 0 if isinstance(v, int) else "")
                 for name, v in scene.model_dump().items()
                 if name not in ("title", "bullets", "narration", "beats", "step_frames", "fast_frames", "fast_steps")}
        scenes[k] = scene.model_copy(update={**blank, "diagram_type": "course_slide", "slide_file": best[1],
                                             "slide_number": best[2], "slide_zoom": []})
        used.add((best[1], best[2]))
    return board.model_copy(update={"scenes": scenes})

def _slide_fit(scene, name, number):
    """How well a lecture slide fits a scene: 0 unless the slide's title shares a word with
    the scene's title and bullets; then the words they share (and the numbers, slide_match)."""
    import topic_scope
    title = topic_scope.slide_title(name, number)
    head = " ".join([scene.title, *scene.bullets])
    if not set(video_beats._stems(title)) & set(video_beats._stems(head)):
        return 0.0
    try:
        text = " ".join(line["text"] for line in slide_lines.lines(name, number, read_pictures=False))
    except Exception:
        text = title
    said = " ".join([scene.title, *scene.bullets, scene.narration])
    return max(slide_match(scene, name, number), 0.5 * len(set(video_beats._stems(said)) & set(video_beats._stems(text))))


def own_section_slides(topic, board):
    """Each scene's lecture slide from the topic's own section of the course
    (topic_scope.section_slides: DNS from chapter 2's DNS slides, subnetting from chapter
    4's addressing slides), whatever the topic. A slide from another section or chapter
    that only mentions the topic stays at most ELSEWHERE_MOST times, and only when the
    scene is about exactly what it shows (its title shares the scene's words and it fits:
    ELSEWHERE_FITS); otherwise the best-fitting unused slide of the section is shown
    instead, or, when none fits, the scene shows its bullets."""
    import topic_scope
    about = f"{topic} {vt.REQUEST.get() or ''}"
    section = topic_scope.section_slides(about)
    if section is None:
        return board
    scenes, elsewhere = list(board.scenes), 0
    used = {(s.slide_file, s.slide_number) for s in scenes if s.diagram_type == "course_slide"}
    for k, scene in enumerate(scenes):
        if scene.diagram_type != "course_slide" or (scene.slide_file, scene.slide_number) in section:
            continue
        if elsewhere < ELSEWHERE_MOST and 0 < k < len(scenes) - 1 and \
                _slide_fit(scene, scene.slide_file, scene.slide_number) >= ELSEWHERE_FITS:
            elsewhere += 1
            continue
        best = max(((_slide_fit(scene, name, n), name, n) for name, n in sorted(section) if (name, n) not in used),
                   default=(0.0, "", 0))
        if best[0] >= ELSEWHERE_FITS:
            print(f"  (scene {k + 1}: slide {best[2]} of the topic's own section instead of "
                  f"{scene.slide_file} slide {scene.slide_number})", flush=True)
            used.discard((scene.slide_file, scene.slide_number))
            used.add((best[1], best[2]))
            scenes[k] = scene.model_copy(update={"slide_file": best[1], "slide_number": best[2], "slide_zoom": []})
            continue
        print(f"  (scene {k + 1}: {scene.slide_file} slide {scene.slide_number} is not in the topic's section: "
              "bullets instead)", flush=True)
        used.discard((scene.slide_file, scene.slide_number))
        scenes[k] = scene.model_copy(update={"diagram_type": "none", "slide_file": "", "slide_number": 0,
                                             "slide_zoom": []})
    return board.model_copy(update={"scenes": scenes})


def only_on_topic(topic, board):
    """The storyboard without a middle scene about a neighbouring topic
    (topic_scope.on_topic: no DHCP scene in a subnetting video, no encapsulation or ICANN
    scene in a DNS video), whatever the topic: the check asked the AI to make it about the
    topic first (video_rules); what is still off topic is left out. A scene that says a key
    fact stays; so do the introduction and the summary, and at least one middle scene."""
    import topic_scope
    about = f"{topic} {vt.REQUEST.get() or ''}"
    last = len(board.scenes) - 1
    off = [k for k in range(1, last) if not topic_scope.on_topic(board.scenes[k], about)]
    if not off or len(off) >= last - 1:
        return board
    for k in off:
        print(f"  (scene {k + 1} left out: '{board.scenes[k].title}' is not about {topic})", flush=True)
    scenes = [s for k, s in enumerate(board.scenes) if k not in off]
    before = board.predict_before
    if before and before - 1 in off:
        update = {"predict_question": "", "predict_answer": "", "predict_before": 0}
    else:
        update = {"predict_before": before - sum(1 for k in off if k < before - 1)} if before else {}
    return board.model_copy(update={"scenes": scenes, **update})


def without_repeats(board):
    """Each scene's narration without a sentence that says again what an earlier sentence
    of the same scene said (video_beats.same_idea), an idea the video already said
    IDEA_MOST times (the summary not counted), or filler (video_beats.is_filler)."""
    scenes, earlier = [], []
    last = len(board.scenes) - 1
    for k, scene in enumerate(board.scenes):
        said = video_beats.split_sentences(scene.narration)
        kept = [x for x in video_beats.once_each(said) if not video_beats.is_filler(x)
                and (k == last or not video_beats.said_too_often(x, earlier))] or said
        scenes.append(scene.model_copy(update={"narration": " ".join(kept)}) if len(kept) < len(said) else scene)
        earlier += kept
    return board.model_copy(update={"scenes": scenes})
