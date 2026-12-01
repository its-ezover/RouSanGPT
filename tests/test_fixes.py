"""100 checks of slide lookup, slide pictures, follow-ups and chat memory.

    python tests/test_fixes.py

No Gemini, no LibreOffice and no browser; runs on an empty, temporary data folder.
The expected results are what a student means, not what the code happens to do.
Exit code 0 means every check passed.
"""
import atexit
import io
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-fixes-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import agent  # noqa: E402
import followups  # noqa: E402
import history_store  # noqa: E402
import ingest_lib  # noqa: E402
import knowledge  # noqa: E402
import quiz  # noqa: E402
import slide_images as si  # noqa: E402
from PIL import Image  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.util import Inches  # noqa: E402

total, problems = 0, []


def check(what, got, want=True):
    global total
    total += 1
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'}  {total:3} {what}" + ("" if ok else f"\n          got {got!r}, want {want!r}"),
          flush=True)
    if not ok:
        problems.append(what)


# ---- 1-30: reading a slide number from a message ----
for text, want in [
    ("animate chapter 5 slide 14", (5, [14])),
    ("ANIMATE CHAPTER 5 SLIDE 14", (5, [14])),
    ("slide 14 of chapter 5", (5, [14])),
    ("slide 14 in ch 5 please", (5, [14])),
    ("ch5 slide14", (5, [14])),
    ("ch.5, slide 14", (5, [14])),
    ("chapter05 slide 014", (5, [14])),
    ("chapter #5 slide #14", (5, [14])),
    ("chapter 5 slide number 14", (5, [14])),
    ("chapter number 5 slide 14", (5, [14])),
    ("chapter five slide 14", (5, [14])),
    ("slide 5-14", (5, [14])),
    ("slide 5–14", (5, [14])),
    ("chapter 5 slide 5-14", (5, [14])),
    ("chapter 3 slides 5-7", (3, [5, 6, 7])),
    ("chapter 3 slides 5 to 7", (3, [5, 6, 7])),
    ("chapter 3 slides 5 and 9", (3, [5, 9])),
    ("chapter 3 slides 5, 7 and 9", (3, [5, 7, 9])),
    ("chapter 3 slides 1-60", (3, [1, 2, 3, 4, 5])),
    ("explain slide 14", (None, [14])),
    ("the 14th slide of chapter 5", (5, [14])),
    ("اشرح شابتر 5 سلايد 14", (5, [14])),
    ("اشرح شابتر ٥ سلايد ١٤", (5, [14])),
    ("سلايد رقم 14 من الفصل 5", (5, [14])),
    ("explain chapter 5", None),
    ("how does a sliding window of 14 work?", None),
    ("what is a slide?", None),
    ("subnet 192.168.5.14/24", None),
    ("tech 5 and 14", None),
    ("landslide 14", None),
]:
    check(f"slide number: {text!r}", knowledge.slide_reference(text), want)


# ---- 31-65: what a message is about ----
def about(*messages):
    t = followups.read(messages[:-1], messages[-1])
    return t.slides or t.topic


S14 = "animate ch5 slide 14"
for chat, want in [
    ((S14, "explain the process"), (5, [14])),
    ((S14, "why?"), (5, [14])),
    ((S14, "explain more"), (5, [14])),
    ((S14, "explain it step by step"), (5, [14])),
    ((S14, "i dont understand"), (5, [14])),
    ((S14, "I don't get it"), (5, [14])),
    ((S14, "can you make it simpler?"), (5, [14])),
    ((S14, "what does the table mean?"), (5, [14])),
    ((S14, "what are the red arrows?"), (5, [14])),
    ((S14, "why did we choose w first?"), (5, [14])),
    ((S14, "how does it find the shortest path?"), (5, [14])),
    ((S14, "draw it"), (5, [14])),
    ((S14, "again"), (5, [14])),
    ((S14, "thanks", "now explain the steps"), (5, [14])),
    ((S14, "explain step 3"), (5, [14])),
    ((S14, "what happens in step 2"), (5, [14])),
    ((S14, "start from z instead"), (5, [14])),
    ((S14, "اشرح اكتر"), (5, [14])),
    ((S14, "مش فاهم"), (5, [14])),
    ((S14, "ليش؟"), (5, [14])),
    ((S14, "next slide"), (5, [15])),
    ((S14, "next"), (5, [15])),
    ((S14, "next slide", "next slide"), (5, [16])),
    ((S14, "previous slide"), (5, [13])),
    ((S14, "go back one slide"), (5, [13])),
    ((S14, "السلايد التالي"), (5, [15])),
    (("ch5 slide 1", "previous slide"), (5, [1])),
    (("chapter 5", "slide 14"), (5, [14])),
    (("chapter 5", "slide 14", "animate"), (5, [14])),
    (("what is chapter 5 about?", "show me slide 3"), (5, [3])),
    ((S14, "slide 20"), (5, [20])),
    ((S14, "what is UDP?"), "what is UDP?"),
    ((S14, "what is UDP?", "give me an example"), "what is UDP?"),
    ((S14, "what is UDP?", "back to slide 14"), (5, [14])),
    (("quiz me on DHCP", "next question"), "quiz me on DHCP"),
]:
    check("about: " + " > ".join(chat), about(*chat), want)

# ---- 66-70: what is searched for ----
hw = "Host A sends 3 segments of 500 bytes over TCP, find the total delay"
check("search: a vague follow-up to a problem searches the problem",
      agent.plan_search("just give me the answer", [hw])[2], hw)
check("search: a new question is searched as it is", agent.plan_search("what is ARP?", [S14])[2], "what is ARP?")
check("search: a first message is searched as it is", agent.plan_search("explain the process")[2], "explain the process")
check("search: a short linked question also has its topic",
      "Go-Back-N" in agent.plan_search("is it better than TCP?", ["explain Go-Back-N"])[2])
check("search: a slide's topic skips figure labels and footers",
      followups.slide_topic(["w\n3\n7,u\nDijkstra's algorithm: example\n5-14"]), "Dijkstra's algorithm: example")


# ---- 71-80: reading and finding the slides ----
def deck(name, pages, hidden=()):
    d = Presentation()
    for n, text in enumerate(pages, 1):
        s = d.slides.add_slide(d.slide_layouts[6])
        if text:
            group = s.shapes.add_group_shape().shapes.add_group_shape()
            group.shapes.add_textbox(0, 0, Inches(1), Inches(1)).text_frame.text = text
        if n in hidden:
            s._element.set("show", "0")
    path = si.MATERIALS / name
    path.parent.mkdir(exist_ok=True)
    d.save(path)
    ingest_lib.add_file(path)
    knowledge.refresh_sources()
    return path


c5 = deck("Chapter_5_V7.pptx", ["routing intro", "alpha " + "y" * 2000 + " omega", "", "last slide"])
c15 = deck("Chapter_15.pptx", ["wrong chapter", "wrong chapter too"])
deck("Chapter_5_solutions.pptx", ["SECRET solution", "SECRET solution two"])
slides = knowledge.SOURCES["slides"]
got = knowledge.find_slides("chapter 5 slide 2", slides)
check("text inside nested groups is imported", "alpha" in got[0][0] and "omega" in got[-1][0])
check("a long slide comes whole and in order", len(got) > 2 and got[0][0].startswith("alpha"))
check("only the right file and slide are found", {(m["source"], m["location"]) for _, m in got},
      {("Chapter_5_V7.pptx", "slide 2")})
check("chapter 1 does not match chapter 15", knowledge.find_slides("chapter 1 slide 1", slides), [])
check("answer keys are never opened by slide number",
      "SECRET" not in str(agent.find_material("chapter 5 slide 1")))
check("an empty slide is explained", "no text is stored" in knowledge.find_slides("chapter 5 slide 3", slides)[0][0])
check("a slide past the end is explained", "fewer slides" in knowledge.find_slides("chapter 5 slide 99", slides)[0][0])
check("no chapter and several files: no guess", knowledge.find_slides("slide 2", slides), [])
check("the tutor's search tool opens a slide",
      agent.search_course_materials("chapter 5 slide 4")["excerpts"][0]["text"], "last slide")
check("a requested slide is not repeated by the search",
      sum(m["location"] == "slide 4" and m["source"] == c5.name
          for _, _, m in agent.find_material("chapter 5 slide 4")), 1)

# ---- 81-90: slide pictures ----
colours = [Image.new("RGB", (400, 300), c) for c in ("red", "lime", "blue", "white")]
pdf = si.MATERIALS / "Ch07-Colours.pdf"
colours[0].save(pdf, save_all=True, append_images=colours[1:])


def pixel(png):
    return Image.open(io.BytesIO(png)).convert("RGB").getpixel((700, 500)) if png else None


done = []


def fake_convert(path, target, background=False):
    done.append(path.name)
    si.CACHE.mkdir(exist_ok=True)
    shutil.copy(pdf, target)


def settle():
    until = time.time() + 5
    while si._worker["running"] and time.time() < until:
        time.sleep(0.02)


real = si._convert, si._one_slide, si._soffice
si._convert, si._one_slide, si._soffice = fake_convert, (lambda p, n: b"quick"), (lambda: "soffice")
check("picture: the right PDF page", pixel(si.slide_png(pdf.name, 3))[2] > 200)
check("picture: none outside the materials folder", si.slide_png("../../etc/passwd.pdf", 1), None)
check("picture: none for slide 0 or past the end", (si.slide_png(pdf.name, 0), si.slide_png(pdf.name, 5)), (None, None))
with si._full_lock:
    quick = si.slide_png(c5.name, 2)
settle()
check("picture: a question does not wait for the background", (quick, done), (b"quick", [c5.name]))
check("picture: after that the whole file is ready", pixel(si.slide_png(c5.name, 2))[1] > 200)
si.prepare([c5.name, c5.name])
settle()
check("picture: a ready file is not converted again", done, [c5.name])
os.utime(c5, (1, 1))
si.prepare([c5.name])
settle()
check("picture: a changed file is converted again, the old PDF is deleted",
      (len(done), len(list(si.CACHE.glob("*.pdf")))), (2, 1))
si.forget(c5.name)
check("picture: a removed file's PDF is deleted", list(si.CACHE.glob("*.pdf")), [])
si._convert, si._one_slide, si._soffice = real
hidden = deck("Chapter_8_hidden.pptx", ["one", "two"], hidden=[1])
check("picture: hidden slides never use the one-slide way", si._one_slide(hidden, 2), None)
si._soffice = lambda: None
check("picture: without LibreOffice the text still works (no picture, no crash)", si.slide_png(hidden.name, 2), None)
si._soffice = real[2]

# ---- 91-100: a chat's memory ----
links = {"edges": ["u-w:3"], "source": "u"}
s = agent.Session()
s._remember([("animate_dijkstra", dict(links, name=str(i))) for i in range(9)])
s._remember([("animate_dijkstra", dict(links, name=str(i))) for i in range(9, agent.MAX_MADE + 3)])
check("memory: the newest tool calls are kept, newest last",
      [json.loads(m["inputs"])["name"] for m in s.made], [str(i) for i in range(3, agent.MAX_MADE + 3)])
s._remember([("search_course_materials", {"query": "x"}), ("check_quiz_answer", {"question_number": 1})])
check("memory: searches and quiz checks are not kept", "search_course" not in s._chat_facts()
      and "check_quiz" not in s._chat_facts())
s.quiz.update(questions=[{"type": "multiple_choice", "question": f"Q{n}?", "packet_capture": "",
                          "options": ["A1", "B1"], "correct_answer": "B1", "explanation": "HIDDEN"}
                         for n in (1, 2)], answered={1: True})
facts = s._chat_facts()
check("memory: the next quiz question is known, its answer is not",
      "question 2" in facts and "HIDDEN" not in facts and "correct_answer" not in facts)
chat = history_store.create_chat() if not history_store.init() else None
history_store.add_exchange(chat, S14, {"reply": "done"})
history_store.save_state(chat, s.state())
again = agent.Session(history_store.history_for_model(chat), history_store.load_state(chat))
check("memory: everything is back after a restart", again.state(), s.state())
quiz.use_state(again.quiz)
check("memory: a quiz goes on with its score after a restart",
      quiz.check_quiz_answer(2, "B")["score_so_far"].startswith("2 correct out of 2"))
check("memory: the page does not get the saved state", "HIDDEN" not in str(history_store.get_messages(chat)))
check("memory: another chat knows nothing", agent.Session()._chat_facts(), "")
sent = []
again._ask_gemini = lambda prompt, slides=(): sent.append((prompt, slides)) or ("ok", [], [], "test")
again.ask("explain the process", backend="gemini")
check("memory: a follow-up after a restart asks for the slide, its picture and the saved inputs",
      ("5" in str(sent[0][1]) and "slide 14" in str(sent[0][1]), "u-w:3" in sent[0][0],
       agent.FOLLOW_UP_NOTE in sent[0][0]), (True, True, True))
history_store.delete_chat(chat)
history_store.save_state(chat, s.state())
check("memory: a deleted chat stays deleted", history_store.load_state(chat), {})
page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
check("page: one sidebar button, and nothing uses the removed one",
      (len(re.findall(r'title="[^"]*sidebar"', page)), "hideSide" in page), (1, False))

print(f"\n{total} checks, {len(problems)} failed")
sys.exit(1 if problems or total != 100 else 0)
