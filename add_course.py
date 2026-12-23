"""Adds a course, without touching the code.

    python add_course.py new "Wireless Networks"      makes the folder courses/wireless_networks, ready to be filled
    python add_course.py check wireless_networks      says what is missing or wrong, with the file and the line
    python add_course.py check                        checks every added course
    python add_course.py compare wireless_networks ~/slides
                                                      what is on the slides, but not in the course? (a folder, or files)

docs/add-a-course.md is the plan, step by step. courses/_example is a small course that is complete.
"""
import contextlib
import io
import os
import re
import subprocess
import sys
from pathlib import Path

import courses

HERE = Path(__file__).resolve().parent
TODO = "TODO"
FILES = {
    "course.txt": """# {title}
code: TODO the number in your study plan, like NES 312
kind: course
names: TODO how students call it; also in Arabic
book: TODO the author and the title of the textbook

// Lines like this one are notes for you. The app doesn't read them.
// courses/_example/course.txt is a complete example. A lab has "kind: lab" and "Week 3" in place of "1.1".

## 1 | TODO The name of the first chapter
about: TODO One sentence for the course guide: what is this chapter about?
hello: TODO Two or three sentences that the voice says when the chapter begins.

=== {short}_first | 1.1 | TODO The title of the topic | TODO other names; how students ask for it
hello: TODO A question that makes the student curious, for the start of the lesson.

--- TODO The first section
* TODO two or three short lines
TODO The text. Simple words, short sentences, one example with real numbers. It is also read aloud.

--- TODO The second section
* TODO
TODO

--- TODO The third section
* TODO
TODO

--- Summary: TODO the topic in five words
* TODO what to remember, three or four lines
TODO
??? TODO A question about the topic? | TODO Its answer.
""",
    "animations.txt": """// Every topic needs at least one animation. docs/lessons.md shows all stages: network, timeline, packet, board, table, terminal.
// {short}_first/1 means: the topic {short}_first, its second section (the first one is 0).

# {short}_first/1 board | TODO What the picture shows
box one .15 .4 260 110 | TODO
box two .6 .4 260 110 | TODO
> TODO One sentence. The voice says it, and it stands below the picture.
light one
> TODO The next sentence, and what happens on the screen at that moment.
arrow one two "TODO"
""",
    "questions.txt": """// At least three questions for each topic. Every wrong answer is a mistake that students really make, and it says why it is wrong.

# {short}_first
? TODO The question?
+ TODO the right answer | TODO Why it is right.
- TODO a typical mistake | TODO Why it is wrong.
- TODO another one | TODO Why it is wrong.
! TODO A hint that doesn't give the answer away.
""",
    "words.txt": """// What the voice says about a section without an animation, when a whole chapter is played as one lesson. 0 is the first section.

# {short}_first
0: TODO
2: TODO
"""}


def new(title):
    name = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")
    if not re.fullmatch(r"[a-z][a-z0-9_]+", name):
        sys.exit("Please write the name of the course in English letters.")
    base = courses.FOLDERS[-1] if courses.FOLDERS[-1] != courses.FOLDERS[0] else courses.FOLDERS[0]
    folder = base / name
    if folder.exists():
        sys.exit(f"{folder} is there already. Nothing was changed.")
    folder.mkdir(parents=True)
    words = [w for w in name.split("_") if w not in ("and", "of", "the", "to", "for")]
    short = "".join(w[0] for w in words) if len(words) > 1 else words[0][:4]
    for file, text in FILES.items():
        (folder / file).write_text(text.replace("{title}", title.strip()).replace("{short}", short), encoding="utf-8")
    print(f"Made {folder} with four text files. Now:\n"
          f"  1. Fill in every {TODO}. docs/add-a-course.md is the plan, courses/_example is an example.\n"
          f"  2. python add_course.py check {name}")


# ---------- check ----------
def _long(text, most):
    return [s for s in re.split(r"(?<=[.?!])\s+", text) if len(s.split()) > most]


def _todo(folder):
    out = []
    for file in FILES:
        text = (folder / file).read_text(encoding="utf-8-sig") if (folder / file).is_file() else ""
        lines = [n for n, line in enumerate(text.splitlines(), 1) if TODO in line and not line.startswith("//")]
        if lines:
            out.append(f"{file}: {len(lines)} lines still say {TODO}, the first one is line {lines[0]}")
    return out


def look(folder):
    """(mistakes, hints, the topics) of a course folder. It must be the one in ROUSANGPT_COURSE."""
    wrong, hints = [], []
    missing = [f"{f} is missing" for f in FILES if not (folder / f).is_file()]
    if "course.txt is missing" in missing:
        return missing, [], []
    try:
        course = courses.read(folder)
    except (courses.Mistake, UnicodeDecodeError) as e:
        return [str(e)], [], []
    todo = _todo(folder)
    if todo:
        return todo, [], []
    wrong += missing
    with contextlib.redirect_stdout(io.StringIO()) as said:
        import chapter_lessons
        import course_guide
        import course_map
        import guide_films
        import lesson_player
        import needs
        import practice
        shipped = {t["id"] for t in __import__("json").loads(course_map.MAP_FILE.read_text(encoding="utf-8"))["topics"]}
        ids = [t["id"] for t in course["topics"]]
        others = shipped | {t["id"] for c in courses.added() if c["folder"] != folder for t in c["topics"]}
        if course["adds to"] and course["adds to"] not in course_map.COURSES:
            wrong.append(f"course.txt: adds to: there is no course {course['adds to']!r}. These are there: " + ", ".join(course_map.COURSES))
        if not re.fullmatch(r"[a-z][a-z0-9_]*", course["id"].lstrip("_")):
            wrong.append(f"the folder's name {course['id']!r} may only have small letters, numbers and _")
        if not course["adds to"] and not course["code"]:
            hints.append("course.txt: code: is empty (the number in the study plan)")
        for n, chapter in course["chapters"].items():
            if not any(t["chapter"] == n for t in course["topics"]):
                wrong.append(f"course.txt, line {chapter['line']}: chapter {n} has no topic")
            if (course["course"], n) not in course_guide.ABOUT:
                wrong.append(f"course.txt, line {chapter['line']}: chapter {n} needs a line  about: ...")
            if (course["course"], n) not in chapter_lessons.OPENINGS:
                wrong.append(f"course.txt, line {chapter['line']}: chapter {n} needs a line  hello: ...")
        # the text files that the app reads line by line
        films, bank, words = {}, practice.bank(), {}
        try:
            films = guide_films.parse((folder / "animations.txt").read_text(encoding="utf-8-sig")) if (folder / "animations.txt").is_file() else {}
        except ValueError as e:
            wrong.append(f"animations.txt, {e}")
        try:
            words = chapter_lessons.written()
        except ValueError as e:
            wrong.append(str(e))
        for topic in films:
            if topic not in ids:
                wrong.append(f"animations.txt: there is no topic {topic!r} in course.txt")
        for file in ("questions.txt", "words.txt"):
            for n, line in enumerate((folder / file).read_text(encoding="utf-8-sig").splitlines() if (folder / file).is_file() else [], 1):
                if (m := re.fullmatch(r"# (\S+)\s*", line)) and m[1] not in ids:
                    wrong.append(f"{file}, line {n}: there is no topic {m[1]!r} in course.txt")
        known = {t["id"] for t in course_map.topics()}
        for t in course["topics"]:
            at, sections = f"course.txt, line {t['line']}: {t['id']}: ", t["scenes"]
            if t["id"] in others:
                wrong.append(at + "another topic has this short name already. Take another one, for example with the first letters of your course in front")
                continue
            if ids.count(t["id"]) > 1:
                wrong.append(at + "this short name is there twice")
                continue
            if len(sections) < 4 or not sections[-1]["title"].lower().startswith("summary"):
                wrong.append(at + "a topic needs three sections or more, and then a last one that begins with  --- Summary: ...")
                continue
            if not t["question"]:
                wrong.append(at + "the question at the end is missing:  ??? The question? | The answer.")
            for k, s in enumerate(sections):
                here = f"course.txt, line {s['line']}: "
                if not s["text"] or not s["bullets"]:
                    wrong.append(here + "a section needs its text, and one to four short lines that start with *")
                hints += [here + f"a line with * is long ({len(b)} letters): {b[:50]}..." for b in s["bullets"] if len(b) > 75]
                hints += [here + f"a sentence with {len(x.split())} words is hard to follow: {x[:60]}..." for x in _long(" ".join(s["text"]), 32)]
                hints += [here + "more than 170 words in one section: make two" for _ in [0] if len(" ".join(s["text"]).split()) > 170]
            for k, film in films.get(t["id"], {}).items():
                if int(k) >= len(sections) - 1:
                    wrong.append(f"animations.txt: {t['id']}/{k}: this topic has the sections 0 to {len(sections) - 2} (the summary gets no animation)")
                for scene in film.get("scenes", []):
                    wrong += [f"animations.txt: {t['id']}/{k}: a caption has {len(b['say'].split())} words, 32 is the most: {b['say'][:50]}..." for b in scene["beats"] if len(b["say"].split()) > 32]
                    wrong += [f"animations.txt: {t['id']}/{k}: the scene {scene['title']!r} has no sentence that starts with >" for _ in [0] if not scene["beats"]]
            if films and t["id"] not in films:
                wrong.append(at + "it has no animation in animations.txt")
            for k, s in enumerate(sections[:-1]):
                if str(k) not in films.get(t["id"], {}) and k not in words.get(t["id"], {}):
                    wrong.append(f"words.txt: {t['id']}: section {k} ({s['title']}) has no animation, so it needs a line  {k}: ...")
            asked = bank.get(t["id"], [])
            if len(asked) < 3:
                wrong.append(f"questions.txt: {t['id']} has {len(asked)} questions, it needs three or more")
            for q in asked:
                options = [q["right"], *q["wrong"]]
                if not q["right"] or len(q["wrong"]) < 2 or any(len(o) != 2 or not o[1] for o in options if o):
                    wrong.append(f"questions.txt: {t['id']}: {q['q'][:50]!r} needs one line with + and two or more with -, each with a reason:  - the answer | Why.")
                elif len({o[0].lower() for o in options}) < len(options):
                    wrong.append(f"questions.txt: {t['id']}: {q['q'][:50]!r} has the same answer twice")
                elif not q["hint"]:
                    hints.append(f"questions.txt: {t['id']}: {q['q'][:50]!r} has no hint (a line with !)")
            for need in needs.first(t["id"]):
                if need not in known:
                    wrong.append(at + f"first: there is no topic {need!r}")
                elif t["id"] in needs.first(need):
                    wrong.append(at + f"first: {need} and {t['id']} wait for each other")
        if not wrong:                                                      # and now the way the app sees it
            for t in course["topics"]:
                lesson = lesson_player.load(t["id"]) if course_guide.page(t["id"]) else None
                wrong += [f"{t['id']}: {p}" for p in lesson_player.problems(lesson)] if lesson else [f"{t['id']}: the app can't read this topic"]
                for name in _names(t):
                    other = next((o for o in course_map.topics() if o["id"] != t["id"] and name.lower() in [a.lower() for a in _names(o)]), None)
                    if other:
                        hints.append(f"course.txt, line {t['line']}: the name {name!r} also belongs to {other['title']!r} ({course_map.COURSES[other['course']]})")
    wrong += [line.strip(" ()") for line in said.getvalue().splitlines() if "left out" in line or "not used" in line]
    return list(dict.fromkeys(wrong)), list(dict.fromkeys(hints)), ids


def _names(topic):
    return [topic["title"], *topic["aliases"]]


def check(folder):
    wrong, hints, ids = look(folder)
    print(f"{folder.name}:")
    for line in wrong:
        print("  WRONG  " + line)
    for line in hints[:20]:
        print("  hint   " + line)
    if wrong:
        print(f"  {len(wrong)} to repair. Then check again.")
        return 1
    print(f"  All {len(ids)} topics are complete. Two steps are left:\n"
          f"  1. Look at every drawing in a browser:   python tests/check_pictures.py {' '.join(ids[:3])}{' ...' if len(ids) > 3 else ''}\n"
          f"  2. Record the voice (it can take a while): python lesson_player.py record\n"
          f"  Then start the app again. The course is in the Course guide.\n"
          f"  Do you have the slides?  python add_course.py compare {folder.name} <the folder with the slides>  finds what is missing.")
    return 0


# ---------- compare with the slides ----------
SETTLED = "looked_at.txt"


def _settled(folder):
    """{(file, slide)} that somebody has looked at: lines like  Chapter_1.pdf 12 | only the calendar"""
    out, path = set(), folder / SETTLED
    for line in path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []:
        m = re.match(r"(.+\.\w+)\s+([\d,\s-]+)\|\s*\S", line)
        for a, b in re.findall(r"(\d+)(?:\s*-\s*(\d+))?", m[2]) if m and not line.startswith("//") else []:
            out |= {(m[1].strip(), n) for n in range(int(a), int(b or a) + 1)}
    return out


def compare(name, places):
    """Every slide against everything that the course says. 0 when nothing is open."""
    import detail_check
    import course_map
    import ingest_lib
    folder = _folder(name)
    course = courses.read(folder) if folder else None
    topics = [t["id"] for t in course["topics"]] if course else [t["id"] for t in course_map.topics() if t["course"] == name]
    if not topics:
        sys.exit(f"There is no course {name!r}.")
    files = [f for p in map(Path, places) for f in (sorted(p.iterdir()) if p.is_dir() else [p]) if f.suffix.lower() in ingest_lib.SUPPORTED[:3]]
    if not files:
        sys.exit("There are no slides (.pdf, .pptx, .ppt) in that place.")
    out = 0
    for found in detail_check.compare(topics, files, _settled(folder) if folder else ()):
        print(f"\n{found['file']}: {found['slides']} slides" + ("" if found["slides"] else ". It has no text that can be read slide by slide: look at all of it yourself."))
        for n, title in sorted(found["new"].items()):
            print(f"  slide {n}: NEW, no topic explains this one: {title}")
        for n, title in sorted(found["changed"].items()):
            print(f"  slide {n}: CHANGED since the lessons were made, look at what is different: {title}")
        for n, lines in sorted(found["missed"].items()):
            print(f"  slide {n}: " + "\n           ".join(line[:150] for line in lines[:8]))
        if found["pictures"]:
            print("  pictures, look at them yourself: slides " + ", ".join(map(str, found["pictures"])))
        out += len(set(found["missed"]) | set(found["pictures"]) | set(found["new"]) | set(found["changed"])) + (not found["slides"])
    if not out:
        print("\nEverything on the slides is in the course.")
        return 0
    print(f"\n{out} slides are open. For each one: put what is missing into the course. If the course says it in other words already, or if it\n"
          f"isn't needed, write it down in {(folder.name if folder else name)}/{SETTLED}, with a reason:   Chapter_1.pdf 12 | says it in other words in wn_first/2")
    return 1


def _folder(name):
    return next((f for f in (Path(name), *(base / name for base in courses.FOLDERS)) if (f / "course.txt").is_file()), None)


def _use(folder):
    """A course that the app doesn't show, like the example: this program shall see it, too."""
    if os.environ.get("ROUSANGPT_COURSE") != str(folder.resolve()) and folder.resolve() not in [f.resolve() for f in courses.places()]:
        os.environ["ROUSANGPT_COURSE"] = str(folder.resolve())
        courses.added.cache_clear()


def main(args):
    what, rest = (args[0] if args else ""), args[1:]
    if what == "new" and rest:
        return new(" ".join(rest))
    if what == "compare" and len(rest) > 1:
        if _folder(rest[0]):
            _use(_folder(rest[0]))
        return compare(rest[0], rest[1:])
    if what != "check":
        return print(__doc__)
    if not rest:
        found = courses.places()
        if not found:
            print('There is no added course yet. Make one:  python add_course.py new "Its name"')
        return max([subprocess.run([sys.executable, __file__, "check", str(f)]).returncode for f in found], default=0)
    folder = next((f for f in (Path(rest[0]), *(base / rest[0] for base in courses.FOLDERS)) if f.is_dir()), None)
    if folder is None:
        sys.exit(f"There is no folder {rest[0]!r} in " + " or ".join(str(b) for b in dict.fromkeys(courses.FOLDERS)))
    _use(folder)
    return check(folder.resolve())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) or 0)
