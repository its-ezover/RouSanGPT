"""Added courses: the example is complete, the app shows it, and every mistake is named. No browser, no AI.

    python tests/test_add_course.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(tempfile.mkdtemp(prefix="rousan-course-"))
os.environ["ROUSANGPT_DATA_DIR"] = str(DATA)
os.environ.pop("ROUSANGPT_COURSE", None)
sys.path.insert(0, str(ROOT))
failed = []


def check(what, ok, got=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok or got == "" else f"\n        got: {str(got)[:900]}"), flush=True)
    if not ok:
        failed.append(what)


def run(*args):
    done = subprocess.run([sys.executable, str(ROOT / "add_course.py"), *args], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    return done.returncode, done.stdout + done.stderr


# ---------- the tool ----------
code, said = run("check", "_example")
check("the example is complete", code == 0 and "All 2 topics are complete" in said and "hint" not in said, said)
code, said = run("new", "Data Structures & Algorithms")
folder = DATA / "courses" / "data_structures_algorithms"
check("new makes a folder with four files", code == 0 and sorted(f.name for f in folder.iterdir()) == ["animations.txt", "course.txt", "questions.txt", "words.txt"], said)
code, said = run("check", "data_structures_algorithms")
check("check says what is still to fill in", code == 1 and "course.txt: " in said and "TODO" in said, said)
check("a second new changes nothing", run("new", "Data Structures & Algorithms")[0] != 0)
shutil.rmtree(folder)

# ---------- the plan (docs/add-a-course.md) says what the tool does ----------
import courses  # noqa: E402

doc, readme = (ROOT / "docs" / "add-a-course.md").read_text(encoding="utf-8"), (ROOT / "README.md").read_text(encoding="utf-8")
shown = DATA / "from_the_doc"
shown.mkdir()
(shown / "course.txt").write_text(next(b for b in re.findall(r"```text\n(.*?)```", doc, re.S) if b.startswith("# Wireless Networks")), encoding="utf-8")
course = courses.read(shown)
check("docs: its example can be read", course["code"] == "NES 999" and len(course["topics"][0]["scenes"]) == 3 and course["topics"][0]["scenes"][1]["steps"] and course["topics"][0]["question"], course)
words = courses._COURSE | courses._CHAPTER | courses._TOPIC
check("docs: every word of course.txt is explained", all(f"`{w}:`" in doc or w == "book" and "book:" in doc for w in words), [w for w in words if f"`{w}:`" not in doc])
links = re.findall(r"`((?:python )?[\w/]+\.(?:py|js|md))", doc + readme[readme.index("## Add a course"):readme.index("## How it works")])
check("docs: every file it names is there", all((ROOT / f.removeprefix("python ")).is_file() for f in links), [f for f in links if not (ROOT / f.removeprefix("python ")).is_file()])
check("README: the text for an agent names the plan", "docs/add-a-course.md in the project" in readme)

# ---------- every mistake has a name ----------
EXAMPLE = {f.name: f.read_text(encoding="utf-8") for f in (ROOT / "courses" / "_example").iterdir()}
BROKEN = [
    ("a chapter without a line in between", "course.txt", "## 1 | Sharing the Air", "## Sharing the Air", r"course.txt, line 11: a chapter is written"),
    ("a topic that is written wrong", "course.txt", "=== wn_hidden_terminal | 7.2 | The", "=== WN Hidden | The", r"line 15: a topic is written like this"),
    ("a word that isn't known", "course.txt", "about: Many", "abuot: Many", r"line 12: I don.t understand .abuot"),
    ("a short name that the app has already", "course.txt", "wn_csma_ca", "dns", r"dns: another topic has this short name"),
    ("no summary", "course.txt", "--- Summary: wait, send", "--- Wait, send", r"wn_csma_ca: a topic needs three sections"),
    ("no question at the end", "course.txt", "??? Ben moves", "Ben moves", r"wn_hidden_terminal: the question at the end is missing"),
    ("an action that isn't there", "animations.txt", "mark 3 2 good @1000", "mark 3 2 good @seven", r"'@seven' is not said"),
    ("an animation at a section that isn't there", "animations.txt", "# wn_hidden_terminal/1", "# wn_hidden_terminal/9", r"wn_hidden_terminal/9: this topic has the sections 0 to 3"),
    ("a line of an animation that isn't known", "animations.txt", "node a laptop", "nod a laptop", r"animations.txt, line 4: .*what is 'nod'"),
    ("a wrong answer without a reason", "questions.txt", "- a cable is faster | The speed doesn't matter here. The question is who hears whom.", "- a cable is faster", r"needs one line with \+ and two or more with -"),
    ("a section that nobody talks about", "words.txt", "3: Draw it", "// 3: Draw it", r"section 3 \(Draw it yourself\) has no animation"),
    ("a topic to read first that isn't there", "course.txt", "first: wn_hidden_terminal", "first: wn_radio", r"first: there is no topic 'wn_radio'"),
]
for what, file, old, new, want in BROKEN:
    here = Path(tempfile.mkdtemp(prefix="rousan-broken-")) / "broken"
    here.mkdir()
    for name, text in EXAMPLE.items():
        (here / name).write_text(text.replace(old, new) if name == file else text, encoding="utf-8")
    assert old in EXAMPLE[file], what
    code, said = run("check", str(here))
    check("names it: " + what, code == 1 and re.search(want, said), said)

# ---------- the app with an added course ----------
shutil.copytree(ROOT / "courses" / "_example", DATA / "courses" / "wireless_networks")
(DATA / "courses" / "broken_one").mkdir()
(DATA / "courses" / "broken_one" / "course.txt").write_text("# Broken\nnonsense\n", encoding="utf-8")
more = DATA / "courses" / "more_networks"
more.mkdir()
(more / "course.txt").write_text("adds to: networks\n\n## 3 | Transport Layer\n\n=== quic_basics | 3.9 | QUIC: a new transport | quic protocol\n"
                                 "--- One\n* a\nOne text.\n--- Two\n* b\nTwo.\n--- Three\n* c\nThree.\n--- Summary: quic\n* d\nFour.\n??? Why? | So.\n", encoding="utf-8")
import chapter_lessons  # noqa: E402
import course_guide  # noqa: E402
import course_map  # noqa: E402
import lesson_player  # noqa: E402
import practice  # noqa: E402
import topic_pack  # noqa: E402
import tutor_rules  # noqa: E402

# ---------- the slides against the course: nothing gets lost ----------
import detail_check  # noqa: E402

lines = ["Rail fence with depth 4", "The ports 67 and 68 belong to DHCP", "Example", "https://example.com/very/long", "A sender adds padding: one 1 bit and 353 zeros"]
check("coverage: only what is really missing", detail_check.missed(lines, "We write the letters on 4 rails, the depth of the rail fence.") == [lines[1], lines[4]], detail_check.missed(lines, "We write the letters on 4 rails, the depth of the rail fence."))
check("coverage: other forms of a word count", detail_check.missed(["Encrypting blocks repeatedly", "SubBytes transformation"], "Every block is encrypted. The step sub bytes transforms it, repeated ten times.") == [], detail_check.missed(["Encrypting blocks repeatedly", "SubBytes transformation"], "Every block is encrypted. The step sub bytes transforms it, repeated ten times."))
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

deck = DATA / "slides"
deck.mkdir()
with PdfPages(deck / "Wifi.pdf") as pdf:
    for n, text in enumerate((["CSMA/CA", "Stations wait a DIFS, then random backoff slots"], ["The 802.11 frame", "has four address fields and a duration field"], ["A photo"]), 1):
        fig = plt.figure(figsize=(8, 5))
        for k, line in enumerate(text):
            fig.text(.07, .85 - .12 * k, line, size=20)
        if n == 3:
            fig.add_axes([.1, .1, .8, .6]).imshow([[0, 1], [1, 0]])
        pdf.savefig(fig)
        plt.close(fig)
code, said = run("compare", "_example", str(deck))
check("compare: names the slide with something new, and the slide with a picture", code == 1 and "slide 2: " in said and "four address fields" in said and "slide 1:" not in said and re.search(r"pictures, look at them yourself: slides 3\b", said) and "2 slides are open" in said, said)
mine = DATA / "mine"
shutil.copytree(ROOT / "courses" / "_example", mine)
(mine / "looked_at.txt").write_text("// my notes\nWifi.pdf 2 | comes in another chapter\nWifi.pdf 3 | only a photo\n", encoding="utf-8")
code, said = run("compare", str(mine), str(deck / "Wifi.pdf"))
check("compare: a slide that somebody has looked at is settled", code == 0 and "Everything on the slides is in the course" in said, said)
code, said = run("compare", "crypto", str(deck))
check("compare: works for the courses of the app, too", code == 1 and "Wifi.pdf: 3 slides" in said, said)


guide = course_guide.overview()["courses"]
mine = next((c for c in guide if c["course"] == "wireless_networks"), None)
check("the guide shows it after the other courses", mine is guide[-1] and mine["code"] == "EX 101" and [t["id"] for t in mine["chapters"][0]["topics"]] == ["wn_hidden_terminal", "wn_csma_ca"], mine)
check("its chapter has a sentence", "one radio channel" in mine["chapters"][0]["about"])
check("a broken course is left out, and the app still works", "broken_one" not in course_map.COURSES and len(guide) == 5, list(course_map.COURSES))
page = course_guide.page("wn_hidden_terminal")
check("a page has text, steps, code and an animation", len(page["sections"]) >= 4 and page["sections"][1]["film"] and any(s.get("steps") for s in page["sections"]) and page["question"], page["sections"][-1])
check("read this first", [x["id"] for x in course_guide.page("wn_csma_ca")["first"]] == ["wn_hidden_terminal"] if "first" in page else True)
lesson = lesson_player.load("wn_csma_ca")
check("it has a spoken lesson with its own beginning and a question", lesson["scenes"][0]["beats"][0]["say"].startswith("On Wi-Fi, a sender") and not lesson_player.problems(lesson))
check("its chapter can be played as a whole", chapter_lessons.chapter("wireless_networks", 1) and chapter_lessons.opening("wireless_networks", 1))
check("its questions can be practised", len(course_guide.practice_round("wireless_networks-1", 5)["questions"]) == 5 and course_guide.practice_round("exam-wireless_networks", 6))
check("the chat finds its topics", topic_pack.candidates("explain the hidden terminal problem")[0][1]["id"] == "wn_hidden_terminal")
check("the chat knows its name, also in Arabic", course_map.named("a quiz about wireless networks")[:1] == ["wireless_networks"] and course_map.named("اشرح الشبكات اللاسلكية")[:1] == ["wireless_networks"])
check("a video of its chapter", chapter_lessons.asked("make a video of chapter 1 of the wireless networks course") == ("wireless_networks", 1)
      and chapter_lessons.asked("make a video about the whole chapter sharing the air") == ("wireless_networks", 1), chapter_lessons.asked("make a video of chapter 1 of the wireless networks course"))
check("the other courses answer as before", chapter_lessons.asked("make a video about chapter 4") == ("networks", 4) and course_map.named("network security") == [] and course_map.named("the information security lab")[0] == "infolab")
check("the tutor knows that it teaches it", "Wireless Networks" in tutor_rules.CORE)
third = [t for t in course_guide.topics() if t["course"] == "networks" and t["chapter"] == 3]
check("more topics for a course of the app stand at the end of their chapter", third[-1]["id"] == "quic_basics" and third[-1]["chapter_title"] == third[0]["chapter_title"], [t["id"] for t in third])
check("practice.topics has the new ones", {"wn_hidden_terminal", "wn_csma_ca"} <= practice.topics())

print("\n" + ("all good" if not failed else f"{len(failed)} FAILED: " + "; ".join(failed)))
sys.exit(bool(failed))
