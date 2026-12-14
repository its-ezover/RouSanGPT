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
import video_check
import visual_kit

import video_tools as vt


def polish(topic, board, chapter=None, on_status=None):
    """The script as the AI wrote it, made better, one pass after another. THE ORDER MATTERS:
    1. same_course_pictures: before the check, so the check rewrites a scene that lost a
       figure from the other course (an AES figure in a CRC video).
    2. check_and_fix: the script's rules (words, pictures, facts), asked from the AI again.
    3. prefer_slides: the student's own slide over a new drawing. Before 4, so a scene
       made for a must-cover sub-topic is never swapped for a slide.
    4. with_must_cover: every sub-topic the topic needs (foundations first, the worked
       example with its explainer); kept as made even when its own check rewrites it.
    5. to_their_pictures: a sentence about a figure moves to the scene that shows it.
       After 3 and 4: the scenes and their pictures are final.
    6. without_repeats: an idea at most twice, no closing filler. After 5 (a moved
       sentence can repeat its new scene).
    7. explain_terms: every term explained where first used. Last of the text changes, so
       an explanation is never taken out as a repeat.
    7b. keep_must_lines: every part of a must-cover sub-topic still said (a pass above may
       have rewritten or dropped it); the beats keep it too (video_beats.keep_said).
    8. safe_question, then with_numeric_think: the "Pause and think" question, with numbers
       worked out by code for a topic with calculations.
    A whole-chapter video skips 3 and 4 (its scenes are its chapter's sections)."""
    board = same_course_pictures(topic, board)
    board = vt.force_pictures(vt.check_and_fix(topic, board, on_status))
    if not chapter:
        board = prefer_slides(topic, board)
        board = with_must_cover(topic, board, on_status)
    board = to_their_pictures(board)
    board = without_repeats(board)
    board = explain_terms(topic, board, on_status)
    board = keep_must_lines(board)
    return with_numeric_think(topic, video_check.safe_question(board))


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


LESSON_PROMPT = """You are RouSanGPT, the tutor. Explain "{topic}" as one complete lesson, in plain
text (no Markdown tables, no emojis), following the teaching style below, in this order:
1. why it matters: the everyday problem it solves;
2. the foundations: everything it builds on, from zero;
3. every term, explained in plain words with an everyday comparison;
4. how it works, step by step;
5. a worked example with the course's own numbers, every operation written out;
6. common mistakes;
7. in short: the main points.
Use ONLY facts supported by these course excerpts:
{context}

{style}"""

class Lesson(BaseModel):
    lesson: str

def tutor_lesson(topic, context):
    """The tutor's explanation a video is made from: the one it just gave in the chat
    (LESSON) when it is about this topic, else a full lesson written now in the tutor's own
    teaching style (teaching_style.BEGINNER). "" when there is none."""
    import teaching_style
    said = vt.LESSON.get() or ""
    if len(said) > 400 and set(video_beats._idea_words(topic)) & set(video_beats._idea_words(said)):
        print("  (the video is made from the tutor's explanation in the chat)", flush=True)
        return said
    got = vt._ask_json(LESSON_PROMPT.format(topic=topic, context=context, style=teaching_style.BEGINNER), Lesson,
                    "the tutor's lesson")
    return got.lesson.strip() if got and got.lesson.strip() else ""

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
    return board.model_copy(update={"predict_question": video_check.no_countdown(got.question),
                                    "predict_answer": video_check.no_countdown(got.answer), "predict_before": k + 1})

TERMS_PROMPT = """A complete beginner, who knows nothing about computers or networks, watches
this video about "{topic}" (its plan, JSON, below). Go through the scenes IN ORDER and
list EVERY technical term, acronym, symbol or notation (for example "prefix", "/24",
"broadcast", "router", "XOR", "modulo", "octet") that a scene's narration USES before the
video has explained it in everyday words: not in that scene before it, and not in an
earlier scene. For each one give: the scene number (from 1), the term exactly as it is
written in that narration, and ONE short sentence (at most 18 words) that explains it in
everyday words, to be said right after the sentence that first uses it. Use only facts
from the plan and the course. Never list everyday words, and never a term already
explained where it is first used or before.

THE PLAN (JSON):
{plan}"""

class Term(BaseModel):
    scene: int
    term: str
    explanation: str

class Terms(BaseModel):
    terms: list[Term]

TERM_WORDS = 22            # words of one term's explanation at most

def explain_terms(topic, board, on_status=None):
    """The storyboard with every term a beginner would not know explained where it is
    first used: the AI lists the terms used before they are explained (and a one-sentence
    explanation of each); the code puts each explanation right after the first sentence
    that uses the term (only when the term is really there, once per video, never with a
    known mistake) and keeps them in board.glossary, so the beats keep them too."""
    if len(board.scenes) < 2:
        return board
    vt._say(on_status, "Checking that every term is explained...")
    got = vt._ask_json(TERMS_PROMPT.format(topic=topic, plan=board.model_dump_json(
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
        return video_check.safe_question(board.model_copy(update={"think_question": computed[0],
                                                                  "think_answer": computed[1]}))
    if re.search(r"\d", board.think_question):
        return board
    worked = "\n".join(f"- {s.title}: {s.narration[:400]}" for s in board.scenes[1:-1]
                       if re.search(r"\d", s.narration))
    got = vt._ask_json(THINK_PROMPT.format(topic=topic, worked=worked or "(its scenes)"), ThinkQuestion,
                    "numeric question", fast=True) if worked else None
    if got and re.search(r"\d", got.question) and re.search(r"\d", got.answer):
        return video_check.safe_question(board.model_copy(update={"think_question": got.question.strip(),
                                                                  "think_answer": got.answer.strip()}))
    return board

ADD_SCENE_PROMPT = """This is the plan of a short educational video about "{topic}" (JSON).
It leaves out a part the topic must cover: {about}.
Write ONE new scene that teaches it (it goes {where}), following these
rules. Teach it IN DEPTH, like a patient teacher with a beginner: what each term means,
every step of the calculation with its numbers, WHY each step is done, and what the
result means. Say every number and address in full (never "this block"). Use ONLY facts
supported by these course excerpts:
{context}
{picture}
{rules}

THE PLAN (JSON):
{plan}"""

MUST_COVER_SCENES = 12    # scenes a video may grow to so that every must-cover sub-topic has its scene

def _readable(pattern):
    """A must-cover pattern as words for the AI ("\\b32 bits|\\b32-bit" -> "32 bits or 32-bit")."""
    words = re.sub(r"\\b|\(\?:|\)|\\s\*|\\s\+|\\s\?|\?|\\", "", pattern).replace("|", " or ")
    return re.sub(r"\s+", " ", words).strip()

FOUNDATIONS_PROMPT = """A beginner (who knows nothing about networks or security) will watch
this video about "{topic}". Its plan (JSON) is below.
List the 3 to 6 basic ideas the topic BUILDS ON that a beginner must know first (for
subnetting: what an IP address is, that it is 32 bits in 4 octets, how binary place values
work, what a host and an interface are), each as a short phrase, with ONE key word that a
scene teaching it would surely say ("octet", "place value", "interface").

THE PLAN (JSON):
{plan}"""

class Basic(BaseModel):
    concept: str
    key_word: str

class Foundations(BaseModel):
    concepts: list[Basic]

def foundations_needed(topic, board):
    """For a topic without its own foundations in key_facts.json (any subject): a
    must-cover sub-topic for the basics it builds on, taught first (place "start"), when the
    plan's first scenes do not teach them already: the AI names the basics and a key word
    for each, and the code checks that word is in the opening scenes; else None."""
    import course_facts
    entry = course_facts.key_facts(f"{topic} {vt.REQUEST.get() or ''}") or {}
    if any(m.get("place") == "start" for m in entry.get("must_cover") or []) or len(board.scenes) < 3:
        return None
    got = vt._ask_json(FOUNDATIONS_PROMPT.format(topic=topic, plan=board.model_dump_json(indent=1)), Foundations,
                    "foundations", fast=True)
    if not got or not got.concepts:
        return None
    opening = " ".join(" ".join([s.title, *s.bullets, s.narration]) for s in board.scenes[:3]).lower()
    concepts = [c.concept.strip() for c in got.concepts[:6] if c.concept.strip() and
                (not c.key_word.strip() or c.key_word.strip().lower() not in opening)]   # checked here, in code
    if not concepts:
        return None
    print(f"  (foundations to teach first: {'; '.join(concepts)})", flush=True)
    return {"name": "foundations: " + ", ".join(concepts[:3]), "place": "start",
            "about": "the FOUNDATIONS, for a complete beginner, before any mechanics: " + "; ".join(concepts)
                     + ". Teach each in everyday words, with a small example",
            "search": f"{topic} introduction basics", "said": []}

def slide_about(scene, need):
    """True when a scene's lecture slide is about the must-cover sub-topic: the slide's own
    text shows at least half of what the sub-topic must say (its "said" patterns, at least
    2): slide 64 shows 200.23.16.0/20 and "Why 3 bits??" for the ISP example, a DHCP or an
    introduction slide shows none of it."""
    patterns = need.get("said") or []
    if len(patterns) < 2:
        return False
    try:
        text = " ".join(line["text"] for line in slide_lines.lines(scene.slide_file, scene.slide_number,
                                                                   read_pictures=True))
    except Exception:
        return False
    text = re.sub(r"\s*/\s*", "/", text)
    shown = sum(1 for p in patterns if re.search(p, text, re.I))
    return shown >= 2 and shown >= len(patterns) / 2

def _with_picture(scene, picture):
    """The scene drawn with a must-cover's explainer ({"kind", "inputs"})."""
    return scene.model_copy(update={"diagram_type": "explainer", "explainer_kind": picture["kind"],
                                    "explainer_inputs": list(picture.get("inputs") or [])})

def with_must_cover(topic, board, on_status=None):
    """The storyboard with a scene for each must-cover sub-topic it leaves out
    (key_facts.json; and a worked example for a topic with calculations that works out
    nothing, course_facts.missing_topics): asked from Gemini (once more if its scene still
    leaves it out), put just before the summary, then checked like the others. A
    sub-topic with a picture (an explainer) gets it: a scene that already teaches it with
    a new drawing or bullets is drawn with it instead, else the new scene is."""
    import course_facts
    about_topic = f"{topic} {vt.REQUEST.get() or ''}"
    missing = course_facts.missing_topics(about_topic, board.scenes, video_beats.worked_example)
    basics = foundations_needed(topic, board)            # any subject: the basics it builds on, taught first
    if basics:
        missing.insert(0, basics)
    if not missing:
        return board
    scenes, pictured, made, lines = list(board.scenes), {}, {}, list(board.must_lines)
    for need in missing:
        picture = need.get("picture")
        if picture:                           # taught already, but without its picture: drawn with it
            k = next((k for k in range(1, len(scenes) - 1) if scenes[k].diagram_type in _GENERATED
                      and need.get("said") and course_facts.said(need, " ".join(
                          [scenes[k].title, *scenes[k].bullets, scenes[k].narration]))), None)
            if k is not None:
                scenes[k] = _with_picture(scenes[k], picture)
                pictured[scenes[k].title] = picture
                print(f"  (scene {k + 1} drawn with {picture['kind']}: {need['name']})", flush=True)
                continue
        # a scene already shows a slide about it: that scene teaches it (never the same slide twice)
        same = None if picture or need.get("place") == "start" else next((k for k in range(1, len(scenes) - 1)
                                          if scenes[k].diagram_type == "course_slide" and id(scenes[k]) not in made
                                          and slide_about(scenes[k], need)), None)
        if same is None and len(scenes) >= (vt.FULL_SCENES if video_beats.detail_level(board.detail) == vt.FULL
                                            else MUST_COVER_SCENES):
            print(f"  (no room for a scene about {need['name']})", flush=True)
            continue
        vt._say(on_status, f"Adding a scene: {need['name']}...")
        search = need.get("search") or need["name"]
        slides = [] if picture else vt.course_slides(search, 4)
        rules = vt._script_rules(topic, board.detail, vt.scene_words(board)) + ("\n" + vt._slides_text(slides) if slides else "")
        drawn = (f"\nITS PICTURE (set by the app): the explainer \"{picture['kind']}\" with inputs "
                 f"{json.dumps(picture.get('inputs') or [])} (empty: the course's own example). Set diagram_type "
                 "\"explainer\" with that kind and inputs, and teach what it shows, step by step, with its numbers.\n"
                 if picture else "")
        missing_said = ""
        for attempt in range(2):
            got = vt._ask_json(ADD_SCENE_PROMPT.format(
                topic=topic, about=need["about"], context=vt._course_excerpts(search), picture=drawn,
                where=(f"IN PLACE OF scene {same + 1}, with the same slide (slide_file "
                       f"\"{scenes[same].slide_file}\", slide_number {scenes[same].slide_number}): teach it on that "
                       "slide" if same is not None else
                       "right after the introduction: the FOUNDATIONS, taught from zero to a complete beginner, "
                       "before any other scene" if need.get("place") == "start" else "just before the summary"),
                rules=rules, plan=board.model_copy(update={"scenes": scenes}).model_dump_json(indent=1))
                + (f"\n\nYour last scene did not teach it: teach exactly that part, with all its numbers. It still "
                   f"did not say: {missing_said}. Say each of these, in words a beginner follows." if attempt
                   else ""),
                vt.OneScene, "adding a scene")
            new = vt.Scene.model_validate(got.scene.model_dump()) if got else None
            if new is not None and picture:
                new = _with_picture(new, picture)
            elif new is not None and new.diagram_type == "course_slide" and not slide_about(new, need):
                print(f"  (slide {new.slide_number} is not about {need['name']}: bullets instead)", flush=True)
                new = new.model_copy(update={"diagram_type": "none", "slide_file": "", "slide_number": 0,
                                             "slide_zoom": []})
            if new is not None and same is not None:                 # on the slide that scene already shows
                new = new.model_copy(update={"diagram_type": "course_slide", "slide_file": scenes[same].slide_file,
                                             "slide_number": scenes[same].slide_number,
                                             "slide_zoom": list(scenes[same].slide_zoom)})
            if new is not None:
                text = " ".join([new.title, *new.bullets, new.narration])
                missing_said = "; ".join(_readable(p) for p in need.get("said") or [] if not re.search(p, text, re.I))
            if new is not None and course_facts.said(need, " ".join([new.title, *new.bullets, new.narration])):
                for p in need.get("said") or []:          # the sentence that says each part: kept to the end
                    line = next((x for x in video_beats.split_sentences(new.narration) if re.search(p, x, re.I)), "")
                    if line:
                        lines.append(f"{need['name']}\t{p}\t{line}")
                if same is not None:
                    scenes[same] = new                      # (made[id(new)] below: never rewritten again)
                else:
                    scenes.insert(1 if need.get("place") == "start" else len(scenes) - 1, new)   # foundations first
                made[id(new)] = need
                if picture:
                    pictured[new.title] = picture
                print(f"  (scene {'rewritten' if same is not None else 'added'}: {need['name']})", flush=True)
                break
        else:
            print(f"  (no scene could be added for {need['name']})", flush=True)
    if scenes == list(board.scenes):
        return board
    board = board.model_copy(update={"must_lines": lines})
    at = {k: pictured[s.title] for k, s in enumerate(scenes) if s.title in pictured}   # by place: titles may change
    kept = {k: (s, made[id(s)]) for k, s in enumerate(scenes) if id(s) in made}
    board = vt.force_pictures(vt.check_and_fix(topic, board.model_copy(update={"scenes": scenes}), on_status))
    if kept and len(board.scenes) == len(scenes):   # a fix that lost what a required scene teaches: as it was made
        board = board.model_copy(update={"scenes": [
            kept[k][0] if k in kept and not course_facts.said(kept[k][1], " ".join([s.title, *s.bullets, s.narration]))
            else s for k, s in enumerate(board.scenes)]})
    if at and len(board.scenes) == len(scenes):   # the check never takes a must-cover's picture away
        def as_made(k, s):
            want = at.get(k)
            if want and not (course_facts.shows(s, want) and
                             list(s.explainer_inputs) == list(want.get("inputs") or s.explainer_inputs)):
                return _with_picture(s, want)
            return s
        board = board.model_copy(update={"scenes": [as_made(k, s) for k, s in enumerate(board.scenes)]})
    return board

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

SLIDE_WINS = 7.0           # a slide that shows at least this much of a scene replaces its new drawing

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

def same_course_pictures(topic, board):
    """The storyboard without an explainer from the other course than the topic's (a
    cryptography figure, "GF(2^n) multiplication", in a CRC video): that scene shows its
    bullets. The course is the one of the explainer that works out the topic
    (course_facts.worked_kind); a topic without one is left as it is."""
    import course_facts
    kind = course_facts.worked_kind(f"{topic} {vt.REQUEST.get() or ''}")
    course = (visual_kit.KINDS.get(kind) or {}).get("course") if kind else None
    if not course:
        return board
    scenes = []
    for k, s in enumerate(board.scenes):
        other = (visual_kit.KINDS.get(s.explainer_kind) or {}).get("course")
        if s.diagram_type in ("explainer", "anim_explainer") and other and other != course:
            print(f"  (scene {k + 1}: {s.explainer_kind} is a {other} figure, not {course}: bullets instead)", flush=True)
            s = s.model_copy(update={"diagram_type": "none", "explainer_kind": "", "explainer_inputs": []})
        scenes.append(s)
    return board.model_copy(update={"scenes": scenes})

def to_their_pictures(board):
    """Each sentence about a figure said in the scene that shows it (video_beats.misplaced):
    moved there, before its closing "So ..." sentence, unless that scene says it already. A
    scene left with no sentence keeps its own."""
    moves = video_beats.misplaced(board.scenes)
    if not moves:
        return board
    said = [video_beats.split_sentences(s.narration) for s in board.scenes]
    for sentence, k, j in moves:
        if len(said[k]) <= 1 or sentence not in said[k]:
            continue
        said[k].remove(sentence)
        if not any(video_beats.same_idea(sentence, x) for x in said[j]):
            at = len(said[j]) - 1 if said[j] and re.match(r"\s*So\b", said[j][-1]) else len(said[j])
            said[j].insert(at, sentence)
        print(f"  (said with its picture: {sentence[:60]!r} moved from scene {k + 1} to {j + 1})", flush=True)
    return board.model_copy(update={"scenes": [s.model_copy(update={"narration": " ".join(x)})
                                               for s, x in zip(board.scenes, said)]})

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
