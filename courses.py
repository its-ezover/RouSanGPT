"""Courses that students add. Every course is one folder with four text files. Nobody has to touch the code.

    courses/<name>/course.txt        the course: its chapters, its topics and their text
    courses/<name>/animations.txt    the animations (the format of lesson_plans/films, see docs/lessons.md)
    courses/<name>/questions.txt     the practice questions
    courses/<name>/words.txt         what the voice says about a section without an animation

The app looks for these folders in two places: next to its code, and in its data folder (for the installed app).
A folder whose name starts with "_" is left out: courses/_example is the one to copy.

    python add_course.py new "Wireless Networks"        makes a folder with an example inside
    python add_course.py check wireless_networks        says what is missing or wrong, with the line

docs/add-a-course.md is the plan, step by step. An AI agent can follow it, too.
"""
import json
import os
import re
from functools import lru_cache
from pathlib import Path

import app_paths

FOLDERS = (app_paths.CODE_DIR / "courses", app_paths.DATA_DIR / "courses")
KINDS = ("course", "lab")
_COURSE = {"code", "kind", "names", "adds to", "book"}                    # the lines at the top of course.txt
_CHAPTER = {"about", "hello"}                                             # under a chapter
_TOPIC = {"slides", "first", "hello"}                                     # under a topic
_KEY = re.compile(r"^([a-z][a-z ]{2,8}):\s*(.*)$")


class Mistake(ValueError):
    """A line of a course file that can't be understood."""


def _parts(text, sign=";"):
    return [p.strip() for p in text.split(sign) if p.strip()]


def _keys(line, allowed, into, where):
    m = _KEY.match(line)
    if not m or m[1] not in allowed:
        raise Mistake(f"{where}: I don't understand {line[:60]!r} here. These words can stand here: " + ", ".join(sorted(allowed)))
    into[m[1]] = m[2].strip()


def read(folder):
    """course.txt as {"id", "title", "code", "kind", "names", "adds to", "chapters": {number: {...}}, "topics": [...]}.
    A Mistake names the line."""
    path = folder / "course.txt"
    course = {"id": folder.name, "title": "", "code": "", "kind": "course", "names": "", "adds to": "", "book": "", "chapters": {}, "topics": [], "folder": folder}
    chapter = topic = scene = None
    for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        where, line = f"{path.name}, line {n}", line.rstrip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("## "):
            number, sign, title = line[3:].partition("|")
            if not sign or not number.strip().isdigit() or not title.strip():
                raise Mistake(f"{where}: a chapter is written like this:  ## 1 | Its name")
            chapter = {"number": int(number), "title": title.strip(), "about": "", "hello": "", "line": n}
            if chapter["number"] in course["chapters"]:
                raise Mistake(f"{where}: chapter {chapter['number']} is there already")
            course["chapters"][chapter["number"]], topic, scene = chapter, None, None
        elif line.startswith("# "):
            course["title"] = line[2:].strip()
        elif line.startswith("=== "):
            parts = [p.strip() for p in line[4:].split("|")]
            if chapter is None:
                raise Mistake(f"{where}: a topic needs a chapter above it:  ## 1 | Its name")
            if len(parts) != 4 or not re.fullmatch(r"[a-z][a-z0-9_]{2,47}", parts[0]) or not parts[2]:
                raise Mistake(f"{where}: a topic is written like this:  === short_name | 1.2 | Its title | other names; how students call it")
            topic = {"id": parts[0], "section": parts[1], "title": parts[2], "aliases": _parts(parts[3]), "chapter": chapter["number"], "slides": "", "first": "", "hello": "",
                     "scenes": [], "question": None, "line": n}
            course["topics"].append(topic)
            scene = None
        elif line.startswith("--- "):
            if topic is None:
                raise Mistake(f"{where}: a section needs a topic above it")
            title, _, at = line[4:].partition(" @")
            if at and not re.fullmatch(r"[\d, ]+", at):
                raise Mistake(f"{where}: after the @ only the numbers of the slides can stand:  --- The title @12, 13")
            scene = {"title": title.strip(), "at": [int(x) for x in _parts(at, ",")], "bullets": [], "text": [], "steps": [], "code": [], "line": n}
            topic["scenes"].append(scene)
        elif topic is not None and line.startswith("??? "):
            question, sign, answer = line[4:].partition(" | ")
            if not sign:
                raise Mistake(f"{where}: the question of a topic is written like this:  ??? The question? | The answer.")
            topic["question"] = {"question": question.strip(), "answer": answer.strip()}
        elif scene is not None and line.startswith("* "):
            scene["bullets"].append(line[2:].strip())
        elif scene is not None and re.match(r"^\d+\) ", line):
            scene["steps"].append(line.split(") ", 1)[1].strip())
        elif scene is not None and re.match(r"^[$>|]( |$)", line):
            scene["code"].append(line)
        elif scene is not None:
            scene["text"].append(line.strip())
        elif topic is not None:
            _keys(line, _TOPIC, topic, where)
        elif chapter is not None:
            _keys(line, _CHAPTER, chapter, where)
        else:
            _keys(line, _COURSE, course, where)
    if not course["title"] and not course["adds to"]:
        raise Mistake(f"{path.name}: the first line must be the name of the course:  # Wireless Networks")
    if course["kind"] not in KINDS:
        raise Mistake(f"{path.name}: kind is {course['kind']!r}, but it must be one of " + ", ".join(KINDS))
    course["course"] = course["adds to"] or course["id"]
    return course


def places():
    """The folders of all added courses. (ROUSANGPT_COURSE: one more, for a test: add_course.py check.)"""
    more = [Path(p)] if (p := os.environ.get("ROUSANGPT_COURSE", "").strip()) else []
    return more + [f for base in dict.fromkeys(FOLDERS) if base.is_dir() for f in sorted(base.iterdir())
            if re.fullmatch(r"[a-z][a-z0-9_-]*", f.name) and (f / "course.txt").is_file()]


@lru_cache(maxsize=1)
def added():
    """Every added course that can be read. A course with a mistake is left out, and the app still starts."""
    out = []
    for folder in places():
        try:
            out.append(read(folder))
        except (Mistake, OSError, UnicodeDecodeError) as e:
            print(f"  (the course {folder.name} is left out: {e})", flush=True)
    return out


def files(name):
    """The files with this name in the folders of the courses that are used."""
    return [path for c in added() if (path := c["folder"] / name).is_file()]


# ---------- what the other parts of the app ask for ----------
def _ranges(numbers):
    out = []
    for n in sorted(set(numbers)):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def entry(course, topic):
    """A topic the way course_map.json has it."""
    pages = [n for s in topic["scenes"] for n in s["at"]]
    source = [{"file": topic["slides"], "pages" if topic["slides"].lower().endswith(".pdf") else "slides": _ranges(pages)}] if topic["slides"] and pages else []
    return {"id": topic["id"], "title": topic["title"], "course": course["course"], "chapter": topic["chapter"], "chapter_title": course["chapters"][topic["chapter"]]["title"],
            "section": topic["section"], "sources": source, "aliases": topic["aliases"], "tools": [], "order": 0, "status": "draft"}


def plan(course, topic, title=""):
    """A topic the way lesson_plans/drafts has it."""
    scenes = [{"title": s["title"], "slides": [f"{topic['slides']}#{n}" for n in s["at"]] if topic["slides"] else [], "picture": "none", "bullets": s["bullets"],
               "narration": " ".join(s["text"]), "steps": s["steps"], "code": s["code"]} for s in topic["scenes"]]
    return {"topic": topic["title"], "video_title": topic["title"], "aliases": topic["aliases"], "chapter": topic["chapter"], "course": title or course["title"],
            "map_id": topic["id"], "scenes": scenes, "pause_question": topic["question"]}


def entries(taken):
    """The topics of all added courses. taken: the short names that the app itself uses."""
    out, seen = [], set(taken)
    for c in added():
        for t in c["topics"]:
            if t["id"] in seen:
                continue                                 # (add_course.py check tells the author)
            seen.add(t["id"])
            out.append(entry(c, t))
    return out


def plans():
    """[(file, plan as JSON)] for lesson_plans.all_plans."""
    return [(c["folder"] / f"{t['id']}.json", json.dumps(plan(c, t))) for c in added() for t in c["topics"] if t["scenes"]]


def chapter_words(what):
    """{(course, chapter): text}. what: "about" (a line in the guide) or "hello" (how its lesson begins)."""
    return {(c["course"], n): ch[what] for c in added() for n, ch in c["chapters"].items() if ch[what]}


def topic_words(what):
    return {t["id"]: t[what] for c in added() for t in c["topics"] if t[what]}


def first():
    """What to read first: {topic: [topics]}."""
    return {topic: _parts(names) for topic, names in topic_words("first").items()}


def _pattern(names):
    ways = "|".join(re.sub(r"\\?[ -]+", r"[- ]?", re.escape(n)) for n in sorted(names, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{ways})(?!\w)", re.I)


def new():
    """The courses that are really new (not only more topics for a course of the app)."""
    return [c for c in added() if not c["adds to"]]


def named():
    """[(course, pattern)]: how a student calls it."""
    return [(c["id"], _pattern([n for n in (c["title"], c["code"], *_parts(c["names"])) if n])) for c in new()]


def subjects():
    """", Wireless Networks and Cloud Security" for the sentences that tell the AI what it teaches, or ""."""
    names = [c["title"] for c in new()]
    return "" if not names else ", " + (", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0])
