"""Lesson plans: a reviewed plan for each course topic's video (lesson_plans/*.json).

A plan fixes the video's scenes, in order: each scene's title, its lecture slides and
picture, the calculator that works out its numbers, and the facts it must say. When a
video is asked for a topic that has a plan, the storyboard follows it exactly and the AI
only writes the sentences inside each scene (then the beats and zoom targets, as for
any video). After writing, problems() checks the script against the plan: every
must_say fact said, nothing of never_say said, no scene with a slide or picture the
plan does not give.

    lesson_plans/<topic>.json          reviewed plans: used for videos
    lesson_plans/drafts/<topic>.json   drafts (make_lesson_plans.py): used only when
                                       asked for (the regression test, ROUSANGPT_DRAFT_PLANS=1)

A topic without a plan is planned by the AI as before, and the chat says NO_PLAN_NOTE.

A plan file:
{
  "topic": "Web caching",
  "aliases": ["web cache", "proxy server", "conditional GET"],
  "chapter": 2,
  "calculator": "web_caching",                  (optional: its values fill "{name}" below)
  "calculator_inputs": {},                      (optional: the plan's example numbers for it)
  "scenes": [
    {"title": "What is a web cache",
     "slides": ["Chapter_2_V7.01-DrRousan-July2023.pptx#49"],   (file#number in the course)
     "picture": "course_slide",        course_slide | explainer:<kind> | anim_explainer:<kind>
                                       | sequence:<name> | anim_message_exchange:<name> | none
     "inputs": [],                     a figure's inputs ("{m}": a calculator's value)
     "calculator": "",                 this scene's numbers (course_facts.CALCULATOR_BY_NAME)
     "must_say": ["acts as server to the browser and client to the origin server"]},
     ...],                             a must_say is a phrase, or {"say": ..., "said": [regex, ...]}
  "prediction": {"before_scene": 4, "question": "...", "answer": "..."},
  "pause_question": {"question": "...", "answer": "...{c}...", "answer_from": "calculator"},
  "never_say": ["caching guarantees accuracy"],
  "slide_typos": [{"slide": "file#n", "shows": "9.7%", "correct": "0.97%"}]
}
"""
import json
import os
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel

import app_paths
import courses
import slide_images

PLANS_DIR = app_paths.CODE_DIR / "lesson_plans"
DRAFTS_DIR = PLANS_DIR / "drafts"
AUTO_DIR = app_paths.DATA_DIR / "auto_plans"       # drafted on the spot (plan_router.auto_plan): an update of the
                                                   # app replaces its program folder, never this one
NO_PLAN_NOTE = "No reviewed lesson plan for this topic yet - please check this video before sharing."
PICTURES = ("course_slide", "explainer", "anim_explainer", "sequence", "anim_message_exchange", "none")


class PlanScene(BaseModel):
    title: str
    slides: list[str] = []
    picture: str = "none"
    inputs: list[str] = []
    calculator: str = ""
    must_say: list[Any] = []
    narration: str = ""                # written and reviewed: said word for word ("{name}": a calculator value)
    bullets: list[str] = []            # (with a written narration: its bullets)
    points: list[str] = []             # (with a written narration, on a slide) what each sentence points at: words of
                                       # a line ("ACKnum=34", "Seq=92#2": the second such line), "-" nothing, "" the app finds it
    steps: list[str] = []              # practical work: what to do, one step after the other
    code: list[str] = []               # and what to type: "$ command", "> a line of Python", "| what the computer answers"


class Prediction(BaseModel):
    before_scene: int
    question: str
    answer: str = ""


class PauseQuestion(BaseModel):
    question: str
    answer: str = ""
    answer_from: str = ""              # "calculator": the answer is a template of calculator values


class SlideTypo(BaseModel):
    slide: str
    shows: str
    correct: str


class LessonPlan(BaseModel):
    topic: str
    video_title: str = ""
    aliases: list[str] = []
    chapter: Any = ""
    course: str = ""
    calculator: str = ""
    calculator_inputs: dict = {}       # the plan's example for its calculator ({"client_isn": 10})
    inputs: dict = {}                  # the same: the template's inputs with their defaults ({"cidr": "200.23.16.42/23"})
    map_id: str = ""                   # its topic in course_map.json ("" : the file name)
    auto: bool = False                 # drafted on the spot for a request (no review yet)
    reviewed: bool = False             # (a plan made for one request: from a reviewed plan)
    facts: dict = {}                   # (a plan made for one request: its calculators' facts, worked out)
    key: str = ""                      # (a plan made for one request: remember()'s key, in board.lesson_plan)
    scenes: list[PlanScene]
    prediction: Prediction | None = None
    pause_question: PauseQuestion | None = None
    never_say: list[str] = []
    never_scope: dict[str, list[int]] = {}  # (a chapter video: phrase -> [first, last) scenes of its topic)
    slide_typos: list[SlideTypo] = []
    notes: str = ""


# ---------- finding a plan ----------
def _files(drafts=False):
    folders = [PLANS_DIR] + ([DRAFTS_DIR, AUTO_DIR] if drafts else [])
    return [f for folder in folders if folder.is_dir() for f in sorted(folder.glob("*.json"))]


def load(path):
    """The plan in a file, or None (a broken file is reported, never used)."""
    try:
        return LessonPlan.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))
    except Exception as e:
        print(f"  (lesson plan {Path(path).name} not used: {str(e)[:120]})", flush=True)
        return None


_read = (None, [])                # (what the folders looked like, the plans that were read then)


def _mark():
    """Name, time and size of every plan file: when it is the same as last time, no file has changed."""
    out = []
    for folder in (PLANS_DIR, DRAFTS_DIR, AUTO_DIR):
        try:
            with os.scandir(folder) as files:
                out += [(f.path, (s := f.stat()).st_mtime_ns, s.st_size) for f in files if f.name.endswith(".json")]
        except OSError:                                        # (there is no such folder yet)
            pass
    return out


def all_plans(drafts=True):
    """[(file, plan, "reviewed" or "draft")] of every readable plan. The files are read again only after a change:
    the course guide asks for every topic, and reading 170 files each time took seconds. Nobody may change a plan
    that came from here (model_copy makes another one)."""
    global _read
    mark = _mark()
    if mark != _read[0]:
        plans = ((f, load(f)) for f in _files(True))
        found = [(f, plan, "reviewed" if f.parent == PLANS_DIR else "draft") for f, plan in plans if plan]
        have = {plan.map_id or f.stem for f, plan, _ in found}
        found += [(f, plan, "draft") for f, text in courses.plans() if f.stem not in have and (plan := LessonPlan.model_validate_json(text))]
        _read = (mark, found)
    return [p for p in _read[1] if drafts or p[2] == "reviewed"]


def _norm(text):
    return " " + re.sub(r"[^a-z0-9]+", " ", str(text or "").lower().replace("-", " ")).strip() + " "


def drafts_allowed():
    """Drafts are used for videos only when asked for (the regression test)."""
    return os.environ.get("ROUSANGPT_DRAFT_PLANS", "").strip() == "1"


def find(topic, request="", drafts=None):
    """(plan, file) of the topic, matched by its name or an alias (the longest match wins;
    a reviewed plan before a draft), or (None, None)."""
    drafts = drafts_allowed() if drafts is None else drafts
    text = _norm(f"{topic} {request}")
    best = None
    for f, plan, status in all_plans(drafts):
        for name in [plan.topic, *plan.aliases]:
            key = _norm(name)
            if key.strip() and key in text:
                score = (status == "reviewed", len(key))
                if best is None or score > best[0]:
                    best = (score, plan, f)
    return (best[1], best[2]) if best else (None, None)


def plans_text():
    """What /plans shows: the course map's coverage per chapter (course_map.py), then the
    plans themselves."""
    import course_map
    plans = all_plans(True)
    reviewed = [p.topic for _, p, s in plans if s == "reviewed"]
    drafts = [p.topic + (" (auto)" if p.auto else "") for _, p, s in plans if s == "draft" and p.topic not in reviewed]
    lines = [course_map.coverage_text(), ""]
    lines.append("Reviewed plans: " + (", ".join(sorted(reviewed)) if reviewed else "none yet"))
    lines.append("Drafts: " + (", ".join(sorted(drafts)) if drafts else "none"))
    lines.append("")
    lines.append(f"Draft plans are in {DRAFTS_DIR}; a reviewed plan is moved to {PLANS_DIR}.")
    return "\n".join(lines)


# ---------- the plan's numbers ----------
def _unfilled(plan, values):
    """Sorted names of "{name}" placeholders in the plan's texts that no calculator gave a
    value for (they would ship verbatim — into narration and even into regexes)."""
    import json
    found = set()
    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            found.update(re.findall(r"\{([A-Za-z_]\w*)\}", o))
    walk(json.loads(plan.model_dump_json()))
    return sorted(n for n in found if n not in values)


def computed(plan, request=""):
    """(facts, values) of every calculator the plan names, with the student's numbers."""
    import course_facts
    facts, values = {}, {}
    facts.update(plan.facts)
    for name in dict.fromkeys([plan.calculator, *(s.calculator for s in plan.scenes)]):
        if name:
            f, v = course_facts.calculate(name, request, (plan.inputs or plan.calculator_inputs)
                                          if name == plan.calculator else None)
            facts.update(f)
            values.update(v)
    missing = _unfilled(plan, values)
    if missing:                                   # reported, never silent (an old review's N5)
        print(f"  (lesson plan {plan.topic!r}: no value for {{{', '.join(missing[:6])}}}"
              f"{'...' if len(missing) > 6 else ''} — it stays as written)", flush=True)
    return facts, values


def fill(text, values):
    """A plan's text with "{name}" replaced by the calculator's value (unknown names stay)."""
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), m.group(0))), str(text))


def fill_pattern(pattern, values):
    """A must_say regex with "{name}" replaced by the value, escaped ("{mask}" ->
    255\\.255\\.254\\.0); a regex count like {1,3} stays. A name with no value becomes its
    plain word (escaped), never a "{...}" that would break the regex."""
    def sub(m):
        name = m.group(1)
        if name in values:
            return re.escape(str(values[name]))
        print(f"  (must_say pattern has no value for {{{name}}} — matched as the plain word)", flush=True)
        return re.escape(name)
    return re.sub(r"\{([A-Za-z_]\w*)\}", sub, str(pattern))


def slide_ref(ref):
    """(slide file, number) of "file#number" ("Chapter_2#49" finds Chapter_2_....pptx),
    or None."""
    import knowledge
    m = re.match(r"\s*(.+?)\s*#\s*(\d+)\s*$", str(ref or ""))
    if not m:
        return None
    name, number = m.group(1), int(m.group(2))
    files = list(knowledge.SOURCES.get("slides") or [])
    if name in files:
        return name, number
    stem = Path(name).stem.lower()
    match = [f for f in files if Path(f).stem.lower().startswith(stem) or stem.startswith(Path(f).stem.lower())]
    return (match[0], number) if match else (name, number)


def _on_this_computer(name, scene):
    """False when the course has slides here but not this deck: the scene is one of bullets from the
    start, so each comes with its sentence (else all came at once, and nothing was pointed at)."""
    folder = slide_images.MATERIALS
    return not scene.bullets or (folder / name).exists() or \
        not any(f.suffix.lower() in slide_images.PICTURED for f in folder.glob("*"))


def picture_fields(scene, values, request=""):
    """The storyboard Scene fields of a plan scene's picture."""
    import video_tools
    kind, _, name = scene.picture.partition(":")
    blank = {"diagram_type": "none", "explainer_kind": "", "explainer_inputs": [], "sequence_participants": [],
             "sequence_messages": [], "slide_file": "", "slide_number": 0, "slide_zoom": []}
    if kind == "course_slide" and scene.slides:
        ref = slide_ref(scene.slides[0])
        if ref and _on_this_computer(ref[0], scene):
            return {**blank, "diagram_type": "course_slide", "slide_file": ref[0], "slide_number": ref[1]}
    if kind in ("explainer", "anim_explainer") and name:
        return {**blank, "diagram_type": kind, "explainer_kind": name,
                "explainer_inputs": [fill(x, values) for x in scene.inputs]}
    if kind in ("sequence", "anim_message_exchange") and name in video_tools.SEQUENCES:
        _, _, parties, messages, _ = video_tools.SEQUENCES[name]
        return {**blank, "diagram_type": kind, "sequence_participants": list(parties),
                "sequence_messages": list(messages)}
    return blank


# ---------- does a scene teach, or only state? (lesson_plans/WRITING.md) ----------
LONG_SENTENCE, LONG_AVERAGE, DENSE_BULLET = 30, 18, 60
_REASONS = re.compile(r"\b(?:because|so|why|if|suppose|imagine|like|for example|say|let's|take|otherwise|without|instead|"
                      r"that means|means|but|then|when)\b", re.I)


def hard_to_follow(scene, last=False):
    """What makes a written scene a textbook summary and not an explanation: [] when it teaches."""
    import video_beats
    sentences = video_beats.split_sentences(scene.narration)
    if not sentences:
        return []
    sizes = [len(x.split()) for x in sentences]
    found = [f"a sentence of {n} words: '{x[:60]}...'" for x, n in zip(sentences, sizes) if n > LONG_SENTENCE]
    if sum(sizes) / len(sizes) > LONG_AVERAGE:
        found.append(f"{sum(sizes) / len(sizes):.0f} words a sentence on average (at most {LONG_AVERAGE})")
    if not last and not _REASONS.search(scene.narration):
        found.append("no reason and no example: it only states facts")
    if not last and len(sentences) < 4:
        found.append(f"only {len(sentences)} sentences")
    found += [f"a long bullet: '{b[:40]}...'" for b in scene.bullets if len(b) > DENSE_BULLET]
    return found


# ---------- must_say and never_say ----------
_NUMBER = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?:/\d{1,2})?|\d+(?:\.\d+)?%?")
_STOP = set("""a an the of to and or in on at by for with from as is are be it its this that these those
which who what when how why than then so not no into over under per via each every any all one two
three four five six seven eight nine ten its their there here acts act""".split())


def _stem(word):
    return word.lower()[:6]


def _content(text):
    return [w for w in re.findall(r"[A-Za-z][A-Za-z']+", str(text)) if w.lower() not in _STOP and len(w) > 2]


def must_items(scene, values):
    """[{"say", "said", "words", "need"}] of a plan scene's must_say. {"say", "said"} in
    the plan: every "said" regex must match. A phrase: every number in it (97% also as
    "97 percent") must be said, and at least 2 of its 3 longest words (by stem)."""
    out = []
    for item in scene.must_say:
        if isinstance(item, dict):
            say = fill(item.get("say", ""), values)
            said_ = [fill_pattern(p, values) for p in item.get("said") or []]
            words = [] if said_ else word_patterns(say)
            said_ = said_ or number_patterns(say)
        else:
            say = fill(item, values)
            said_, words = number_patterns(say), word_patterns(say)
        if say:
            out.append({"say": say, "said": said_, "words": words, "need": min(2, len(words))})
    return out


def number_patterns(phrase):
    out = []
    for number in _NUMBER.findall(phrase):
        if number.endswith("%"):
            out.append(rf"(?<![\d.]){re.escape(number[:-1])}\s*(?:%|percent)")
        else:
            out.append(rf"(?<![\d.]){re.escape(number)}(?![\d])")
    return out


def word_patterns(phrase):
    words = sorted(dict.fromkeys(_stem(w) for w in _content(phrase)), key=len, reverse=True)[:3]
    return [rf"\b{re.escape(w)}" for w in words]


def patterns(phrase):
    """Every regex of a phrase: its numbers and its 3 longest words."""
    return number_patterns(phrase) + word_patterns(phrase)


def said(item, text):
    """True when the text says a must_say item (its numbers, and enough of its words)."""
    text = str(text)
    return all(re.search(p, text, re.I) for p in item["said"]) and \
        sum(1 for p in item.get("words") or [] if re.search(p, text, re.I)) >= item.get("need", 0)


def never_said(phrase, text):
    """The sentence of the text that says a never_say phrase ("re:<regex>" is a regex; a
    phrase: all its words, by stem, in one sentence), or ""."""
    import video_beats
    for sentence in video_beats.split_sentences(str(text)):
        if phrase.startswith("re:"):
            if re.search(phrase[3:], sentence, re.I):
                return sentence
            continue
        want = {_stem(w) for w in _content(phrase)}
        have = {_stem(w) for w in _content(sentence)}
        if want and want <= have:
            return sentence
    return ""


# ---------- writing the script of a plan ----------
class PlanSceneScript(BaseModel):
    number: int
    bullets: list[str]
    narration: str


class PlanScript(BaseModel):
    video_title: str
    scenes: list[PlanSceneScript]


def _picture_text(scene, fields):
    """What a scene's picture is, for the prompt (a slide with its text lines)."""
    kind = fields["diagram_type"]
    if kind == "course_slide":
        try:
            import slide_lines
            lines = slide_lines.lines(fields["slide_file"], fields["slide_number"])
            text = slide_lines.as_text(lines)
        except Exception as e:
            text = f"(its text could not be read: {str(e)[:60]})"
        return f"the lecture slide {Path(fields['slide_file']).stem} #{fields['slide_number']}. Its text:\n{text}"
    if kind in ("explainer", "anim_explainer"):
        return (f"the app's figure '{fields['explainer_kind']}' with inputs {fields['explainer_inputs'] or 'its own'}"
                " (every number on it is computed by the app)")
    if kind in ("sequence", "anim_message_exchange"):
        return "a message exchange: " + "; ".join(fields["sequence_messages"])
    return "bullets only (no picture)"


WRITE_PROMPT = """You write the narration of an educational video about "{topic}" for university
students. The LESSON PLAN below is fixed by the teacher: its scenes, their order, their
pictures and slides cannot change. Write ONLY the words: for every scene, 2 to 4 short
bullets (at most 8 words each) and its narration.

{style}
{rules}
The plan's rules:
- Keep every scene, in order, with its number. Never add, drop, merge or move a scene,
  and never talk about a picture or slide other than the scene's own.
- Every MUST SAY fact of a scene is SAID in that scene, in plain words, with its
  numbers exactly as given (the meaning is enough; never skip one).
- Never say anything from NEVER SAY.
- Numbers: only the ones of the FACTS, the MUST SAY lines and the scene's picture or
  slide. A FACT wins over a slide: when the slide shows another value, say the FACT's
  and kindly point out the slide's ("the slide says 9.7%, but it is really 0.97%").
- The first scene is the short introduction and the last the short summary when the
  plan makes them so; every other scene explains its picture: what it shows, step by
  step, with its numbers, and what they mean.
- Every bullet is taught in the narration, in at least 2 sentences (what it is, how it works).
- Every scene but the first and the last has at least {low} words of narration.
{facts}{typos}{never}
THE PLAN:
{scenes}

Answer with a video_title and every scene by its number."""


def scene_prompt(plan, request="", only=None):
    """The prompt that writes the plan's sentences (only: the scene numbers to write)."""
    import teaching_style
    import video_rules
    facts, values = computed(plan, request)
    blocks = []
    for k, scene in enumerate(plan.scenes, start=1):
        if only and k not in only:
            continue
        fields = picture_fields(scene, values, request)
        musts = must_items(scene, values)
        blocks.append(f"Scene {k}: {fill(scene.title, values)}\n  PICTURE: {_picture_text(scene, fields)}\n"
                      + ("  MUST SAY:\n" + "\n".join(f"    - {m['say']}" for m in musts) if musts else
                         "  MUST SAY: (nothing fixed: teach the picture)"))
    facts_text = ("\nFACTS (computed by the app: use them exactly):\n" +
                  "\n".join(f"  - {n}: {v}" for n, v in facts.items()) + "\n") if facts else ""
    typos = ("\nSLIDE MISTAKES (say the right value, and kindly point out the slide's):\n" +
             "\n".join(f"  - {t.slide}: the slide shows {t.shows}, the right value"
                       f" is {fill(t.correct, values)}" for t in plan.slide_typos) + "\n") if plan.slide_typos else ""
    never = ("\nNEVER SAY:\n" + "\n".join(f"  - {fill(x, values)}" for x in plan.never_say) + "\n") \
        if plan.never_say else ""
    import video_beats
    low = video_beats.DETAILS[video_beats.detail_level(None)]["words"][0]
    return WRITE_PROMPT.format(topic=plan.topic, style=teaching_style.BEGINNER, rules=video_rules.VIDEO_RULES,
                               facts=facts_text, typos=typos, never=never, scenes="\n\n".join(blocks), low=low)


def written(plan):
    """True when every scene of the plan has its narration written (no AI writes words)."""
    return plan is not None and bool(plan.scenes) and all(s.narration.strip() for s in plan.scenes)


def scene_written(plan, k):
    """True when scene k (from 0) of the plan has its narration written: it is said
    word for word, and no pass rewrites it."""
    return plan is not None and 0 <= k < len(plan.scenes) and bool(plan.scenes[k].narration.strip())


def written_script(plan, request="", got=None):
    """The plan's written scenes as a PlanScript (the AI's, got, for the others)."""
    _, values = computed(plan, request)
    theirs = {s.number: s for s in (got.scenes if got else [])}
    scenes = []
    for k, scene in enumerate(plan.scenes, start=1):
        if scene.narration.strip():
            scenes.append(PlanSceneScript(number=k, bullets=[fill(b, values) for b in scene.bullets],
                                          narration=" ".join(fill(scene.narration, values).split())))
        elif k in theirs:
            scenes.append(theirs[k])
    title = fill(plan.video_title, values) or (got.video_title if got else "") or plan.topic
    return PlanScript(video_title=title, scenes=scenes)


def write_board(plan, topic, request="", detail=None):
    """The storyboard of a plan: its scenes and pictures as planned, the sentences written
    in the plan, or by the AI (asked again, once, for the scenes that still miss a
    must_say fact). None when the AI does not answer."""
    import video_beats
    import video_tools
    if written(plan):                         # reviewed words: no AI
        print("  (lesson plan: the narration is written in the plan)", flush=True)
        board = assemble(plan, written_script(plan, request), request, detail)
        return board.model_copy(update={"detail": video_beats.detail_level(detail)})
    got = video_tools._ask_json(scene_prompt(plan, request), PlanScript, "lesson plan script")
    if not got or not got.scenes:
        return None
    got = written_script(plan, request, got)
    board = assemble(plan, got, request, detail)
    found = all_problems(plan, board, request)
    missing = sorted({k for k, _ in found if k})
    if missing:
        print(f"  (lesson plan: scenes {missing} asked again for what they miss)", flush=True)
        again = video_tools._ask_json(scene_prompt(plan, request, only=set(missing)) + "\n\nTHESE SCENES MISSED:\n"
                                      + "\n".join(f"  - scene {k}: {p}" for k, p in found),
                                      PlanScript, "lesson plan script (again)")
        if again and again.scenes:
            redone = assemble(plan, written_script(plan, request, again), request, detail, board)
            if len(all_problems(plan, redone, request)) < len(found):
                board = redone
    return board.model_copy(update={"detail": video_beats.detail_level(detail)})


def all_problems(plan, board, request=""):
    """[(scene, problem)] of the scenes the AI wrote: the plan's checks, and the script
    rules about words and topic (video_rules.check_storyboard)."""
    import video_rules
    found = [(k, p) for k, p in problems(plan, board, request) if k and not scene_written(plan, k - 1)]
    try:
        found += [(k, p) for k, kind, p in video_rules.check_storyboard(board, request, plan.topic)
                  if k and kind in (video_rules.WORDS, "on topic") and not scene_written(plan, k - 1)]
    except Exception as e:                    # a check never stops a video
        print(f"  (script not checked: {str(e)[:80]})", flush=True)
    return found


def assemble(plan, script, request="", detail=None, before=None):
    """A storyboard from the plan and the AI's words (before: an earlier storyboard whose
    scenes stay where the AI wrote nothing new)."""
    import video_tools
    _, values = computed(plan, request)
    written = {s.number: s for s in script.scenes}
    scenes = []
    for k, scene in enumerate(plan.scenes, start=1):
        old = before.scenes[k - 1] if before is not None and k - 1 < len(before.scenes) else None
        words = written.get(k)
        bullets = [b for b in (words.bullets if words else []) if b.strip()][:4] or \
            (list(old.bullets) if old else [fill(m["say"], values)[:60] for m in must_items(scene, values)][:3])
        narration = (words.narration.strip() if words and words.narration.strip() else
                     (old.narration if old else " ".join(m["say"].rstrip(".") + "." for m in must_items(scene,
                                                                                                         values))))
        scenes.append(video_tools.Scene.model_validate({**video_tools._BLANK_SCENE, "title": fill(scene.title, values),
                                                        "bullets": bullets, "narration": narration,
                                                        **picture_fields(scene, values, request)}))
    board = video_tools.Storyboard(video_title=(script.video_title or plan.topic).strip(), scenes=scenes,
                                   detail=detail or "", lesson_plan=plan.key or plan.topic)
    return follow(plan, board, request)


_SAME_PICTURE = {"anim_explainer": "explainer", "anim_message_exchange": "sequence"}   # built step by step


def same_picture(scene, fields):
    """True when a scene shows the planned picture (still or built step by step alike)."""
    kind = _SAME_PICTURE.get(scene.diagram_type, scene.diagram_type)
    if kind != _SAME_PICTURE.get(fields["diagram_type"], fields["diagram_type"]):
        return False
    if kind == "course_slide":
        return (scene.slide_file, scene.slide_number) == (fields["slide_file"], fields["slide_number"])
    if kind == "explainer":
        return scene.explainer_kind == fields["explainer_kind"] and \
            list(scene.explainer_inputs) == list(fields["explainer_inputs"])
    if kind == "sequence":
        return list(scene.sequence_messages) == list(fields["sequence_messages"])
    return True


def follow(plan, board, request=""):
    """The storyboard put back on its plan after any pass: each scene's title kept as
    written, its picture and slide the plan's, the plan's prediction and pause question,
    and must_lines that keep the sentences saying each must_say fact."""
    import video_beats
    _, values = computed(plan, request)
    scenes = list(board.scenes)
    if len(scenes) != len(plan.scenes):
        print(f"  (lesson plan: {len(scenes)} scenes, the plan has {len(plan.scenes)}: the plan's kept)", flush=True)
        scenes = (scenes + [scenes[-1]] * len(plan.scenes))[:len(plan.scenes)]
    out, lines = [], []
    for k, (scene, planned) in enumerate(zip(scenes, plan.scenes), start=1):
        fields = picture_fields(planned, values, request)
        update = {} if same_picture(scene, fields) else {**fields, "beats": [], "step_frames": []}
        out.append(scene.model_copy(update=update))
        for m in must_items(planned, values):
            sentence = next((x for x in video_beats.split_sentences(scene.narration) if said(m, x)), "")
            key = (m["said"] or m["words"] or [""])[0]
            if sentence and key:
                lines.append(f"{m['say'][:40]}\t{key}\t{sentence}")
    update = {"scenes": out, "lesson_plan": plan.key or plan.topic, "must_lines": list(dict.fromkeys(list(board.must_lines) +
                                                                                     lines))}
    if plan.prediction and 1 <= plan.prediction.before_scene <= len(out):
        update.update(predict_question=fill(plan.prediction.question, values),
                      predict_answer=fill(plan.prediction.answer, values) or board.predict_answer,
                      predict_before=plan.prediction.before_scene)
    if plan.pause_question:
        update.update(think_question=fill(plan.pause_question.question, values),
                      think_answer=fill(plan.pause_question.answer, values) or board.think_answer)
    return board.model_copy(update=update)


def scene_patterns(plan, k, request=""):
    """The patterns of scene k's (from 0) must_say facts: what its beats must keep saying."""
    if not 0 <= k < len(plan.scenes):
        return []
    _, values = computed(plan, request)
    return [p for m in must_items(plan.scenes[k], values) for p in m["said"]]   # (its numbers or regexes)


# ---------- checking a script against its plan ----------
def problems(plan, board, request=""):
    """[(scene number from 1, or 0 for the whole video, problem)]: a must_say fact not
    said in its scene, a never_say phrase said, a scene whose picture or slide is not the
    plan's, a scene added or dropped."""
    _, values = computed(plan, request)
    found = []
    if len(board.scenes) != len(plan.scenes):
        found.append((0, f"the plan has {len(plan.scenes)} scenes, the video {len(board.scenes)}"))
    for k, (scene, planned) in enumerate(zip(board.scenes, plan.scenes), start=1):
        text = " ".join([scene.narration, *(b.sentence for b in scene.beats)])
        for m in must_items(planned, values):
            if not said(m, text):
                found.append((k, f"it must say: {m['say']}"))
        fields = picture_fields(planned, values, request)
        if not same_picture(scene, fields):
            found.append((k, f"its picture is not the plan's ({planned.picture} {', '.join(planned.slides)})"))
    nxt = getattr(board, "next_part", "")      # "Part 4 covers DHCP..." is the series' sentence, not the plan's

    def spoken(scenes):
        text = " ".join(" ".join([s.narration, *(b.sentence for b in s.beats)]) for s in scenes)
        return text.replace(nxt, " ") if nxt else text
    every = spoken(board.scenes)
    for phrase in plan.never_say:
        lo, hi = (plan.never_scope.get(phrase) or [0, len(board.scenes)])[:2]
        part = every if (lo, hi) == (0, len(board.scenes)) else spoken(board.scenes[lo:hi])
        hit = never_said(fill(phrase, values), part)
        if hit:
            k = next((i for i, s in enumerate(board.scenes, start=1) if hit in s.narration or
                      any(hit in b.sentence for b in s.beats)), 0)
            found.append((k, f"it says what the plan never says ({phrase}): '{hit[:80]}'"))
    return found


# ---------- plans made for one request (plan_router.py) ----------
def _made_dir():
    return Path("videos") / "plans"


def remember(plan):
    """Keeps a plan made for one request (the student's numbers, a chapter part, a few
    scenes) next to the videos, and returns its key "topic#id" for board.lesson_plan:
    the video made later from an approved draft follows the same plan."""
    import hashlib
    text = plan.model_dump_json()
    h = hashlib.sha256(text.encode()).hexdigest()[:12]
    key = f"{plan.topic}#{h}"
    _made_dir().mkdir(parents=True, exist_ok=True)
    (_made_dir() / f"{h}.json").write_text(plan.model_copy(update={"key": key}).model_dump_json(), encoding="utf-8")
    return key


def made(key):
    """The plan remember() kept under key, or None."""
    _, _, h = str(key or "").rpartition("#")
    if not re.fullmatch(r"[0-9a-f]{12}", h):
        return None
    path = _made_dir() / f"{h}.json"
    return load(path) if path.exists() else None


def board_plan(board, request=""):
    """The plan a storyboard follows (board.lesson_plan), or None."""
    name = getattr(board, "lesson_plan", "") or ""
    if not name:
        return None
    if "#" in name:
        return made(name)
    for _, plan, _ in all_plans(True):
        if plan.topic == name:
            return plan
    return None
