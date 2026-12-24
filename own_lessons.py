"""Plan B: a lesson about something the course guide does not have, made on request.

    make("QUIC")          -> {"topic": "own_quic", "title": "QUIC", ...}, or an error with a text for the student
    every()               -> the lessons made on this computer, the newest first
    page("own_quic")      -> one of them, in the shape of course_guide.page (to read)
    load("own_quic")      -> the same as a lesson for the player (short_lessons.compose)

The AI (Gemini, Groq, or the model on this computer) writes the words and says what happens on the stage, in a
small form (Written below). The app does the rest: it places the devices and boxes, so nothing overlaps, checks every
action against the player's stages, sends the mistakes back once, drops what is still wrong, and records the voice.
A lesson that has no two good animations at the end is not shown: the student gets the written answer instead.
"""
import json
import re
import threading
import time
from functools import lru_cache

from pydantic import BaseModel, Field

import cancel
import courses
import detail_check
import progress
from app_paths import CODE_DIR, DATA_DIR

FOLDER = DATA_DIR / "own_lessons"
PREFIX = "own_"
ICONS = ("laptop", "phone", "server", "router", "switch", "cloud", "person", "database", "browser", "printer", "firewall", "attacker", "wifi", "tower", "satellite", "house",
         "building", "bank", "shop", "camera", "modem", "lock", "key", "gear", "telephone", "mail", "file", "bot")
MOST = 60                       # saved lessons; the oldest one goes when there are more
_lock = threading.Lock()
_kept = {}


class LessonError(Exception):
    """Why there is no lesson, in words for the student."""


class NotOurSubject(LessonError):
    """The request is about something else than networks and security."""


# ---------- what the AI writes ----------
class Step(BaseModel):
    say: str = Field(description="one or two short spoken sentences, at most 24 words")
    do: list[str] = Field(description="what happens on the stage while this is said, one action per line")


class Animation(BaseModel):
    title: str
    stage: str = Field(description="network, timeline, board or table")
    things: list[str] = Field(description="network: 'id | icon | name'. timeline: 'icon | name'. board: 'id | text | small text'. table: the first line is the names of the columns, then the lines, cells separated by |")
    links: list[str] = Field(default=[], description="network only: 'id id'")
    steps: list[Step]


class Section(BaseModel):
    title: str
    text: str = Field(description="the explanation to read, 60 to 110 words")
    animation: Animation | None = None


class Choice(BaseModel):
    text: str
    why: str = Field(description="why it is right, or which mistake it is")


class Question(BaseModel):
    question: str
    right: Choice
    wrong: list[Choice]


class Written(BaseModel):
    fits: bool = Field(description="false when the request has nothing to do with computers, networks or security" + courses.subjects())
    title: str = Field(description="the name of the subject, at most 6 words")
    opening: str = Field(description="two short sentences; the last one is a question that the lesson answers")
    sections: list[Section]
    question: Question
    remember: list[str] = Field(description="four short facts")
    mistake: str = Field(description="a typical mistake of students, in one sentence")


class FromSlides(Written):
    seen: list[str] = Field(default=[], description="first of all: everything that stands on the slides and in their pictures, piece by piece: every number, name, label and step")


SLIDES = """

THIS LESSON IS ABOUT THESE SLIDES OF THE STUDENT'S LECTURE. They are new, and the course has no lesson about them yet.
Explain everything that stands on them, also what is only in a picture, with the slides' own numbers, names and examples. Leave nothing out.
Between 3 and 6 sections. Don't explain things that the slides don't mention, except when they are needed to understand them.
The lesson is spoken: never name a slide or its number ("as seen on slide 12"), only teach what is on it.
{text}"""

MATERIAL = """

FROM THE STUDENT'S OWN COURSE FILES (use it where it is about the subject, otherwise ignore it):
{text}"""

PROMPT = """You write a short animated lesson for a university student who is a beginner and whose first language is not English.
The subject the student asked for: "{subject}"
(The courses are Computer Networks, Kurose and Ross, and Cryptography, Stallings{more}.)

If this has nothing to do with computers, networks or security{more}, set fits to false and leave the rest almost empty.

HOW TO WRITE
- Simple words, short sentences. No hype, no filler. Explain every new word when it comes.
- Start with the problem. One example from the beginning to the end.
- Only facts you are sure of. If a number or a name is uncertain, leave it out.
- 3 or 4 sections. Each has a text to read. At least 3 of them have an animation of 3 to 5 steps.
- In every step, something must happen on the stage: 1 to 3 actions.

THE STAGES (choose the one that fits)
network: devices and links. things: "id | icon | name" with an icon of {icons}. links: "a r" for a link between a and r. At most 6 devices.
  actions: send a b "label"            a packet travels from a to b, along the links
           note a "short text" good    a small note at a device (kind: good, bad, warn, or nothing). note a "" removes it
           light a b                   these stand out
           drop b "label"              a packet is thrown away at b
           cut a b                     the link breaks
           table r "name" ["column", "column"] [["cell", "cell"]]     a small table at a device
           row r ["cell", "cell"]      one more line in it
timeline: computers side by side, time goes down. things: "icon | name", 2 or 3 of them. The first one has the number 0.
  actions: send "label" {{"from": 0, "to": 1}}          a message. Add "kind": "ack" for an answer, "bad" for an attack
           send "label" {{"from": 0, "to": 1, "lost": 0.6}}    it gets lost on the way
           note 1 "short text" good
board: boxes with arrows. things: "id | text | small text", in reading order. A thing "---" begins a new row. At most 4 in a row, 3 rows.
  actions: arrow a b "label"           an arrow between two boxes (the label may be left out)
           light a b                   these stand out
           show a                      a box appears (it is hidden until then)
           note a "short text" warn
table: a worked example or a comparison. things: first the names of the columns, then the lines, cells separated by |. At most 5 columns, 6 lines.
  actions: row 1                       line 1 appears
           cell 1 2                    only line 1, column 2 appears
           mark 1 2 good               a cell gets a frame
           calc "3 + 4 = 7"            a calculation under the table
WHEN: an action happens at the start of its sentence. To wait for a word of the sentence, end the action with @word: send a b "SYN" @answers
Labels have at most 18 letters. Notes at most 16.

AN EXAMPLE of one animation:
{{"title": "The router replaces the address", "stage": "network", "things": ["pc | laptop | 10.0.0.1", "r | router | NAT router", "s | server | web server"], "links": ["pc r", "r s"],
 "steps": [{{"say": "The laptop sends a request. Its private address is the source.", "do": ["send pc r \\"from 10.0.0.1\\"", "note pc \\"private\\" warn @private"]}},
           {{"say": "The router writes its own address on it, and remembers who asked.", "do": ["note r \\"table: 10.0.0.1\\" @remembers", "send r s \\"from 138.76.29.7\\" @own"]}},
           {{"say": "The answer comes back to the router, and the router knows where it belongs.", "do": ["send s r \\"answer\\"", "send r pc \\"answer\\" @knows"]}}]}}

THE QUESTION has 1 right and 3 wrong answers. A wrong answer is a mistake that students really make, and its "why" explains it.
Never ask about something the lesson does not say."""

LEFT_OUT = "The student's own files say more about this subject. Put it in, where it belongs to it, and leave out what doesn't: "
REPAIR = """{prompt}

You wrote this lesson:
{draft}

The app found these mistakes in it:
{problems}

Write the whole lesson again, with these mistakes repaired. Change nothing else."""


# ---------- asking ----------
def _ask(prompt, backend, pictures=()):
    """The AI's lesson, or None. backend as in the chat: local and lmstudio stay on this computer."""
    if backend in ("local", "lmstudio"):
        return _ask_here(prompt, backend == "lmstudio")
    import video_tools
    if pictures:
        from google.genai import types
        got = video_tools._ask_json([prompt, *(types.Part.from_bytes(data=x, mime_type="image/png") for x in pictures)], FromSlides, "own lesson")
    else:
        got = video_tools._ask_json(prompt, Written, "own lesson")
    if got is None and backend == "auto":
        try:
            return _ask_here(prompt, False)
        except Exception as e:
            print(f"  (own lesson: the local model did not answer: {str(e)[:100]})", flush=True)
    return got


def _ask_here(prompt, studio):
    if studio:
        import lmstudio
        text = lmstudio.chat(lmstudio.model(), [{"role": "user", "content": prompt + "\n\nAnswer only with JSON of this form:\n" + json.dumps(Written.model_json_schema())}], []).message.content
    else:
        import ollama

        import local_ai
        import settings
        model = settings.local_model()
        if local_ai.server_version() is None:
            local_ai.start()
        extra, _ = local_ai.fast_thinking(model)
        text = ollama.chat(model=model, messages=[{"role": "user", "content": prompt}], format=Written.model_json_schema(),
                           options={"num_ctx": 12288, "temperature": .3}, **extra).message.content
    found = re.search(r"\{.*\}", text or "", re.S)
    return Written.model_validate_json(found[0]) if found else None


# ---------- from its form to the format of the player ----------
@lru_cache(maxsize=1)
def _actions():
    """{stage: the actions it knows}, read from the player's own files."""
    folder = CODE_DIR / "web" / "player"
    names = lambda text: set(re.findall(r"^\s+on_([a-z_]+)\(", text, re.M))
    crew = (folder / "engine.js").read_text(encoding="utf-8")
    common = names(crew[crew.index("class Crew"):])
    return {s: common | names((folder / "stages" / f"{s}.js").read_text(encoding="utf-8")) for s in ("network", "timeline", "board", "table")}


def _split(line):
    return [p.strip() for p in str(line).split("|")]


def _id(text):
    return re.sub(r"\W", "", str(text))[:14] or "x"


def _setup(film, errors):
    """The stage of an animation: where every thing stands. And the names that its actions may use."""
    stage, things = film.stage.strip().lower(), [t for t in film.things if str(t).strip()]
    if stage == "network":
        nodes = [([_id(p[0]), (p[1].lower() if len(p) > 1 else "")], p[-1]) for p in map(_split, things[:7])]
        links = [[_id(a) for a in re.split(r"[\s,]+|--?>?", str(x).strip())[:2]] for x in film.links]
        ids = [n[0][0] for n in nodes]
        for a in links:
            if len(a) != 2 or a[0] not in ids or a[1] not in ids:
                errors.append(f'the link "{" ".join(a)}" names a device that is not in things')
        links = [a for a in links if len(a) == 2 and a[0] in ids and a[1] in ids and a[0] != a[1]] or [[a, b] for a, b in zip(ids, ids[1:])]
        for (i, icon), _ in nodes:
            if icon not in ICONS:
                errors.append(f'"{icon}" is no icon; use one of {", ".join(ICONS)}')
        at = _places(ids, links)
        icons = {i: icon if icon in ICONS else "laptop" for (i, icon), _ in nodes}
        return {"nodes": [{"id": i, "icon": icons[i], "x": at[i][0], "y": at[i][1], "label": label[:26]} for (i, _), label in nodes],
                "links": [[a, b, ""] for a, b in links], "area": [150, 250, 1560, 555]}, {"ids": ids, "links": links}
    if stage == "timeline":
        hosts = [(p[0].lower(), p[-1][:22]) for p in map(_split, things[:4])]
        for icon, _ in hosts:
            if icon not in ICONS:
                errors.append(f'"{icon}" is no icon; use one of {", ".join(ICONS)}')
        return {"hosts": [[i if i in ICONS else "laptop", n] for i, n in hosts], "slope": 70, "gap": 40}, {"hosts": len(hosts)}
    if stage == "board":
        rows = [[]]
        for t in things:
            if set(t.strip()) <= {"-"}:
                rows.append([])
            else:
                rows[-1].append(_split(t))
        rows = [r[k:k + 4] for r in rows if r for k in range(0, len(r), 4)][:3]
        most, boxes = max(map(len, rows), default=1), []
        wide, high = min(430, int(1620 / most * .72)), {1: 170, 2: 150, 3: 125}.get(len(rows), 125)
        for y, r in enumerate(rows):
            for x, p in enumerate(r):
                boxes.append({"id": _id(p[0]), "x": round((x + .5) / len(r) if len(r) != most else (x + .5) / most, 4), "y": round((y + .5) / len(rows), 4),
                              "w": wide, "h": high, "text": (p[1] if len(p) > 1 else p[0])[:28], "sub": (p[2] if len(p) > 2 else "")[:34]})
        shown = {_id(a) for s in film.steps for d in s.do if d.strip().startswith("show") for a in d.split()[1:]}
        for b in boxes:
            if b["id"] in shown:
                b["hidden"] = True
        return {"boxes": boxes, "area": [150, 200, 1620, 560]}, {"ids": [b["id"] for b in boxes]}
    if stage == "table":
        columns, rows = _split(things[0])[:6] if things else [], [_split(t)[:6] for t in things[1:8]]
        rows = [(r + [""] * len(columns))[:len(columns)] for r in rows]
        return {"columns": columns, "rows": rows}, {"lines": len(rows), "columns": len(columns)}
    errors.append(f'there is no stage "{film.stage}"')
    return None, {}


def _places(ids, links):
    """Where the devices of a network stand: in a row when they are a chain, else in columns by their distance
    from the first one, so the links cross as little as possible."""
    near = {i: [] for i in ids}
    for a, b in links:
        near[a].append(b)
        near[b].append(a)
    ends = [i for i in ids if len(near[i]) <= 1]
    first = ends[0] if ends else ids[0]
    depth, wave = {first: 0}, [first]
    while wave:
        wave = [b for a in wave for b in near[a] if b not in depth and depth.setdefault(b, depth[a] + 1)]
    for i in ids:
        depth.setdefault(i, max(depth.values()))
    columns = {}
    for i in sorted(ids, key=ids.index):
        columns.setdefault(depth[i], []).append(i)
    last = max(columns) or 1
    return {i: (round(d / last, 3), .45 if len(group) == 1 else round(.08 + .84 * k / (len(group) - 1), 3)) for d, group in columns.items() for k, i in enumerate(group)}


def _action(line, stage, names, say):
    """One action as a list, or a text that says what is wrong with it."""
    import guide_films
    try:
        parts = [guide_films._value(p) for p in guide_films._PIECE.findall(line.strip())]
    except ValueError:
        return f"cannot be read: {line}"
    if not parts:
        return "is empty"
    word, args = str(parts[0]).lower(), parts[1:]
    if word not in _actions()[stage]:
        return f'the stage {stage} cannot do "{word}"'
    at = args.pop() if args and isinstance(args[-1], str) and re.match(r"^(@.+|\+\d.*)$", args[-1]) else ""
    m = re.match(r"^@([^#+]+)(?:#(\d+))?(?:\+\d.*)?$", at)
    if m and [re.sub(r"[\W_]+", "", w.lower()) for w in say.split()].count(re.sub(r"[\W_]+", "", m[1].lower())) < int(m[2] or 1):
        at = ""                                                # the word is not said: then at the start of the sentence
    ids, wrong = names.get("ids", []), None
    if stage in ("network", "board"):
        places = {"send": 2, "arrow": 2, "cut": 2, "note": 1, "drop": 1, "table": 1, "row": 1, "mark": 1, "queue": 1, "broadcast": 1}.get(word, 99 if word in ("light", "show", "hide") else 0)
        args[:places] = [_id(a) for a in args[:places]]
        wrong = next((a for a in args[:places] if a not in ids), None)
        if wrong:
            return f'{word}: "{wrong}" is not in things'
        if word in ("send", "arrow", "cut") and (len(args) < 2 or args[0] == args[1]):
            return f"{word} needs two different names"
        if stage == "network" and word == "send" and not _way(args[0], args[1], names["links"]):
            return f"send: there is no link from {args[0]} to {args[1]}"
        if word == "table" and not (len(args) == 4 and isinstance(args[2], list) and isinstance(args[3], list) and all(isinstance(r, list) and len(r) == len(args[2]) for r in args[3])):
            return 'table needs: a device, "a name", [the columns], [[the cells of a line], ...]'
        if word == "row" and not (len(args) == 2 and isinstance(args[1], list)):
            return "row needs a device and [the cells]"
    if stage == "timeline":
        if word == "send":
            o = args[1] if len(args) > 1 and isinstance(args[1], dict) else {}
            if not all(isinstance(o.get(k, k == "to"), int) and 0 <= int(o.get(k, k == "to")) < names["hosts"] for k in ("from", "to")) or o.get("from", 0) == o.get("to", 1):
                return f'send needs {{"from": 0, "to": 1}}, with numbers from 0 to {names["hosts"] - 1}'
        elif word in ("note", "light", "timer") and args and not (isinstance(args[0], int) and 0 <= args[0] < names["hosts"]):
            return f"{word} needs the number of a computer, from 0 to {names['hosts'] - 1}"
    if stage == "table" and word in ("row", "cell", "mark", "light", "note"):
        if not args or not isinstance(args[0], int) or not 1 <= args[0] <= names["lines"] or word in ("cell", "mark") and (len(args) < 2 or not isinstance(args[1], int) or not 1 <= args[1] <= names["columns"]):
            return f"{word}: the table has {names['lines']} lines and {names['columns']} columns"
    if word == "note":
        args = [args[0], str(args[1])[:22] if len(args) > 1 else "", *([args[2]] if len(args) > 2 and args[2] in ("good", "bad", "warn") else [])]
    if word in ("send", "arrow") and stage != "timeline" and len(args) > 2:
        args = [args[0], args[1], str(args[2])[:24], *[a for a in args[3:] if isinstance(a, dict)]]
    if stage == "timeline" and word == "send":
        args = [str(args[0])[:34], *args[1:2]]
    return [word, *args, *([at] if at else [])]


def _way(a, b, links):
    seen, wave = {a}, [a]
    while wave:
        wave = [y for x in wave for p in links if x in p for y in p if y not in seen and not seen.add(y)]
    return b in seen


def _film(animation, errors, where):
    """An animation of the AI as a film of the guide, or None. What is wrong goes into errors, and is left out."""
    found = []
    setup, names = _setup(animation, found)
    beats, moved = [], 0
    if setup and (names.get("ids") or names.get("hosts", 0) > 1 or names.get("lines")):
        for n, step in enumerate(animation.steps[:7], 1):
            say, do = re.sub(r"\s+", " ", step.say).strip(), []
            if not say:
                continue
            if len(say.split()) > 44:
                found.append(f"step {n}: {len(say.split())} words are too many; at most 24")
            for line in step.do[:5]:
                action = _action(line, animation.stage.strip().lower(), names, say)
                if isinstance(action, str):
                    found.append(f"step {n}: {action}")
                else:
                    do.append(action)
            moved += bool(do)
            beats.append({"say": say, "do": do, "pause": .8})
    errors += [f"{where}, animation: {x}" for x in found]
    if len(beats) < 2 or moved < 2 or moved * 2 < len(beats):
        errors.append(f"{where}: its animation has too few steps in which something happens")
        return None
    return {"title": "", "scenes": [{"title": animation.title.strip()[:60], "stage": animation.stage.strip().lower(), "setup": setup, "beats": beats, "tail": 2.4}]}


def _said(page):
    return "\n".join(detail_check._strings([page["title"], page["intro"], page["remember"], page["mistake"], page["question"], page["sections"]]))


def _left_out(material, subject, page):
    """The lines of the student's files that the lesson doesn't talk about: only from pieces about this subject."""
    names = {w for w in re.findall(r"[a-z0-9]{3,}", subject.lower())}
    pieces = [p for p in re.split(r"\n\s*\n", material[:4000]) if names and names <= set(re.findall(r"[a-z0-9]{3,}", p.lower()))]
    return detail_check.missed([line.strip() for p in pieces for line in p.splitlines() if line.strip()], _said(page))[:12]


def _not_told(material, got, page):
    """The lines of the slides, and what the AI has read in their pictures, that the lesson doesn't talk about."""
    number = re.compile(r"(?:slide|page)?\s*\d+(?:\s*(?:/|of)\s*\d+)?", re.I)      # "SLIDE 119", "Slide 12 of 40": the slide's number, no detail
    lines = [x.strip() for x in [*material.splitlines(), *getattr(got, "seen", [])] if x.strip() and not number.fullmatch(x.strip())]
    return detail_check.missed(lines, _said(page))[:25]


def _build(got, topic):
    """(the page, what is wrong with it) from the AI's lesson."""
    errors, sections = [], []
    for n, s in enumerate(got.sections[:6]):
        film = _film(s.animation, errors, f'section "{s.title}"') if s.animation else None
        sections.append({"index": n, "title": s.title.strip()[:70], "text": [p.strip() for p in re.split(r"\n+", s.text) if p.strip()], "picture": None, "slide": None,
                         "film": film, "steps": [], "code": [], "slides": []})
    if sum(bool(s["film"]) for s in sections) < 2:
        errors.append("the lesson needs at least two animations that work")
    q = got.question
    if len(q.wrong) < 2 or not q.right.text.strip():
        errors.append("the question needs one right and three wrong answers")
    page = {"id": topic, "own": True, "title": got.title.strip()[:60], "course": "networks", "course_title": "Your own lessons", "chapter": 0, "chapter_title": "Made by AI on request",
            "chapter_name": "Made by AI on request", "section": "", "minutes": max(1, round(sum(len(p.split()) for s in sections for p in s["text"]) / 170)),
            "intro": got.opening.strip(), "opening": re.sub(r"\s+", " ", got.opening).strip(), "sections": sections, "remember": [r.strip() for r in got.remember if r.strip()][:4],
            "mistake": got.mistake.strip(), "question": {"question": q.question.strip(), "answer": f"{q.right.text.strip()}. {q.right.why.strip()}"},
            "choices": {"q": q.question.strip(), "right": [q.right.text.strip(), q.right.why.strip()], "wrong": [[w.text.strip(), w.why.strip()] for w in q.wrong[:3]]}}
    return page, errors


# ---------- the lessons on this computer ----------
def _file(topic):
    return FOLDER / f"{topic}.json" if re.fullmatch(PREFIX + r"[a-z0-9_]{1,50}", str(topic)) else None


def page(topic):
    path = _file(topic)
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path and path.is_file() else None
    except (OSError, ValueError) as e:                         # a damaged file: as if it weren't there
        print(f"  (own lesson {topic} not used: {str(e)[:80]})", flush=True)
        return None


def pages():
    """All lessons made on this computer, as they are saved. The guide asks for them many times, so they are kept until a file changes."""
    paths = sorted(FOLDER.glob(PREFIX + "*.json")) if FOLDER.is_dir() else []
    now = tuple((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in paths)
    if _kept.get("files") != now:
        _kept.update(files=now, pages=[p for path in paths if (p := page(path.stem)) and p.get("sections")])
    return _kept["pages"]


def guide_page(topic):
    """The same with what the course guide shows around it, or None."""
    import lesson_player
    found = page(topic)
    return found and {**found, "place": "", "from": found.get("place"), "lesson": lesson_player.card(topic), "full": None, "status": progress.status(topic) if found.get("place") else "seen", "practice": False, "before": None, "next": None}


def load(topic):
    """The lesson for the player, or None."""
    import random

    import short_lessons
    found = page(topic)
    if found is None:
        return None
    q, choices = found["choices"], None
    choices = [{"text": t, "why": w} for t, w in [q["right"], *q["wrong"]]]
    right = choices[0]
    random.Random(topic).shuffle(choices)
    question = {"say": q["q"], "do": [["think"]], "question": {"choices": choices, "answer": choices.index(right)}}
    return {**short_lessons.compose(found, question), "topic": topic, "own": True}


def every():
    """The lessons made on request, the newest first: [{"id", "title", "minutes", "made", "by"}]. The ones from the student's
    slides stand in their chapters (new_slides.py)."""
    import lesson_player
    out = []
    for path in sorted(FOLDER.glob(PREFIX + "*.json"), key=lambda p: p.stat().st_mtime, reverse=True) if FOLDER.is_dir() else []:
        try:
            p = json.loads(path.read_text(encoding="utf-8"))
            if p.get("place"):
                continue
            out.append({"id": path.stem, "title": p["title"], "minutes": (lesson_player.card(path.stem) or {}).get("minutes", 1), "made": p.get("made", ""), "by": p.get("by", "")})
        except (ValueError, KeyError) as e:
            print(f"  (own lesson {path.name} not used: {str(e)[:80]})", flush=True)
    return out


def forget(topic):
    """Delete a lesson and its voice."""
    import lesson_player
    path = _file(topic)
    if path:
        for p in (path, lesson_player.MADE / f"{topic}.json", lesson_player.MADE / f"{topic}.ogg", lesson_player.MADE / f"{topic}.m4a"):
            p.unlink(missing_ok=True)


def _words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in ("the", "a", "an", "of", "and", "in", "is", "how", "what", "to", "for", "works", "work")}


def known(subject):
    """A lesson that was already made about this, or None."""
    wanted = _words(subject)
    for p in pages():
        if wanted and (wanted == _words(p.get("asked", "")) or wanted == _words(p["title"])):
            return p["id"]
    return None


# ---------- making one ----------
def make(subject, status=None, backend="auto", material="", place=None, pictures=()):
    """A lesson about the subject: written, checked, recorded and saved. Returns its card for the chat
    (lesson_player.card). Raises LessonError, with a sentence for the student. material: what the search found in
    the student's own files. place: the lesson is about new slides (material: their text, pictures: PNGs), and this is where it
    stands in the course (new_slides.py). Then nothing of the slides may be missing: what the AI leaves out twice, the app adds."""
    import lesson_player
    import providers
    say = status or (lambda text: None)
    old = known(subject)
    if old and not place:
        return lesson_player.card(old)
    with _lock:
        say(f"Writing a lesson about {subject}...")
        providers.start_record()
        prompt = PROMPT.format(subject=subject[:200], more=courses.subjects(), icons=", ".join(ICONS))
        prompt += SLIDES.format(text=material[:12000]) if place else MATERIAL.format(text=material[:4000]) if material.strip() else ""
        see = (pictures,) if pictures else ()
        got = _ask(prompt, backend, *see)
        cancel.check()
        if got is None:
            raise LessonError("The AI could not write the lesson right now.")
        if not got.fits:
            raise NotOurSubject("This is not about networks or security.")
        topic = _free(PREFIX + (re.sub(r"[^a-z0-9]+", "_", got.title.lower()).strip("_")[:40] or "lesson"), place)
        built, errors = _build(got, topic)
        def left(got, built):
            return _not_told(material, got, built) if place else _left_out(material, subject, built)
        lost = left(got, built)
        if errors or lost:                                     # once back to the author, with the list of its mistakes
            say("Checking the animations...")
            print(f"  (own lesson: {len(errors)} mistakes, {len(lost)} details left out, asking once more: {[*errors, *lost][:3]})", flush=True)
            problems = [*errors[:25], *([LEFT_OUT + "; ".join(f'"{x}"' for x in lost)] if lost else [])]
            again = _ask(REPAIR.format(prompt=prompt, draft=got.model_dump_json(), problems="\n".join(f"- {e}" for e in problems)), backend, *see)
            cancel.check()
            if again and again.fits and again.sections:
                better, wrong = _build(again, topic)
                if getattr(got, "seen", None) and not again.seen:
                    again.seen = got.seen
                if len(wrong) <= len(errors) and len(left(again, better)) <= len(lost):
                    built, errors, lost = better, wrong, left(again, better)
        if sum(bool(s["film"]) for s in built["sections"]) < 2 or len(built["choices"]["wrong"]) < 2:
            raise LessonError("The animations did not work out this time.")
        if place:
            if lost:                                           # word by word from the slide: better plain than missing
                built["sections"].append({"index": len(built["sections"]), "title": "Also on the slides", "text": lost, "picture": None, "slide": None, "film": None, "steps": [], "code": [], "slides": []})
            built |= {**{k: place[k] for k in ("course", "course_title", "chapter", "chapter_title", "chapter_name")}, "place": place}
        by = providers.recorded()
        built |= {"asked": subject, "made": time.strftime("%Y-%m-%d"), "by": ", ".join(dict.fromkeys(str(x) for x in by)) if isinstance(by, (list, tuple)) else str(by or backend)}
        FOLDER.mkdir(parents=True, exist_ok=True)
        path = _file(topic)
        half = path.with_suffix(".tmp")                        # never half a file, also when the app is closed right now
        half.write_text(json.dumps(built, ensure_ascii=False, indent=1), encoding="utf-8")
        half.replace(path)
        for p in sorted((p for p in FOLDER.glob(PREFIX + "*.json") if not (page(p.stem) or {}).get("place")), key=lambda p: p.stat().st_mtime)[:-MOST]:
            forget(p.stem)
        try:
            speak(topic, say)
        except cancel.Cancelled:
            raise
        except Exception as e:                                 # it still plays, with captions at reading speed
            print(f"  (own lesson: no voice: {str(e)[:150]})", flush=True)
        return lesson_player.card(topic)


def _free(topic, place):
    """A name that no other lesson has. A lesson on request takes the place of an older one with its title, a lesson from slides never."""
    name, k = topic, 2
    while (old := page(name)) and (place or old.get("place")):
        name, k = f"{topic}_{k}", k + 1
    return name


def speak(topic, say=lambda text: None):
    """Record the voice of a lesson on this computer: the natural voice, or the online one."""
    import lesson_player
    import natural_voice

    def progress(k, n):
        cancel.check()
        say(f"Recording the voice: part {k} of {n}...")
    say("Recording the voice...")
    lesson_player.record(topic, folder=lesson_player.MADE, progress=progress, online=not natural_voice.available())


# ---------- what the chat asks ----------
_ASKING = re.compile(r"^(?:\W|(?:please|can|could|would|you|u|pls|i|want|need|wanna|to|see|watch|me|us|give|show|make|create|generate|produce|do|get|record|play|build|a|an|the|new|short|quick|detailed|long|full|nice|good|"
                     r"animated|video|videos|lesson|lessons|animation|clip|film|movie|about|on|of|for|that|which|explains?|explaining|explain|teach|teaches|teaching|how|what|is|are|does|do|works?|topic)\b)+", re.I)
_OTHER_WORK = re.compile(r"\b(?:slides?|chapter|homework|exercise|problem|question|page|figure|pdf|file|this|that|it|these|above|again|same|your|last|previous)\b|\d{3,}", re.I)


def subject(text):
    """What a request for a video or a lesson is about ("make a video about QUIC, please" -> "QUIC"), or "" when it
    points at something else (a slide, "this")."""
    rest = _ASKING.sub("", re.sub(r"\s+", " ", str(text or ""))).strip(" ?.!,:;\"'")
    rest = re.sub(r"(?:[,.]?\s*\b(?:please|pls|thanks?|thank you|in detail|for beginners|for me|in simple (?:words|terms)|video|lesson|works?))+\s*[?.!]*$", "", rest, flags=re.I).strip(" ?.!,:;\"'")
    return rest if 1 < len(rest) <= 90 and len(rest.split()) <= 10 and not _OTHER_WORK.search(rest) else ""
