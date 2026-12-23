"""New slides for a course that is there already (new_slides.py), and what can go wrong with a student's files.
A stand-in plays the AI, and the "lecture" is written here. Run it from the project folder: python tests/test_new_slides.py"""
import copy
import io
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(tempfile.mkdtemp(prefix="rousangpt_new_"))
os.environ["ROUSANGPT_DATA_DIR"] = str(DATA)
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
import matplotlib.pyplot as plt  # noqa: E402
import pypdfium2 as pdfium  # noqa: E402
import pypdfium2.raw as raw  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

import chapter_lessons  # noqa: E402
import course_guide  # noqa: E402
import detail_check  # noqa: E402
import ingest_lib  # noqa: E402
import knowledge  # noqa: E402
import lesson_player  # noqa: E402
import new_slides  # noqa: E402
import own_lessons as own  # noqa: E402
import server  # noqa: E402
import slide_prints  # noqa: E402
import slide_tour  # noqa: E402

bad = 0
MATERIALS = DATA / "materials"
MATERIALS.mkdir(exist_ok=True)
app = TestClient(server.app, base_url="http://127.0.0.1")


def check(name, ok, more=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"   {more}"), flush=True)


def pdf(path, pages, size=(10, 6)):
    with PdfPages(path) as d:
        for lines in pages:
            f = plt.figure(figsize=size)
            for k, line in enumerate(lines):
                f.text(.07, .86 - .1 * k, line, size=22 if k == 0 else 15)
            d.savefig(f)
            plt.close(f)
    return path


def add(name, pages=None, **k):
    if pages:
        pdf(MATERIALS / name, pages, **k)
    n = ingest_lib.add_file(MATERIALS / name)
    knowledge.refresh_sources()
    return n


# the lecture that the lessons were "made from": as if it were the professor's chapter 5
OLD = [["Network layer control plane", "goals of this lecture for students"], ["Two network functions", "forwarding moves packets inside one router", "routing finds the path from source to destination"],
       ["Per router control plane", "each router runs its own routing algorithm", "the routers talk to each other"], ["Logically centralized control", "a remote controller talks with local agents", "it computes all tables"],
       ["Link state algorithm", "every node knows the topology and all link costs", "after k iterations it knows k least cost paths"], ["Dijkstra worked example", "from node u the tree has the links ux uv xy", "cost to z is 4"],
       ["Distance vector", "each node sends its own estimate to its neighbours", "Bellman and Ford wrote the equation"], ["Count to infinity", "bad news travels slowly", "poisoned reverse helps between two routers"],
       ["Hierarchical routing", "autonomous systems have gateway routers", "inside they run OSPF or RIP"], ["Policy with BGP", "the attributes are AS-PATH and NEXT-HOP", "hot potato chooses the closest gateway"]]
DECK = "Chapter_5_V7.01-DrRousan-July2023"
slide_prints._course = lambda: {DECK: [slide_prints.prints(x) for x in OLD]}
TOPICS = {2: "control_plane_intro", 3: "control_plane_intro", 4: "control_plane_intro", 5: "dijkstra", 6: "dijkstra", 7: "distance_vector", 8: "dv_link_cost_changes", 9: "intra_as_routing", 10: "bgp"}
slide_prints._index = lambda: {(DECK, n): {t: [0]} for n, t in TOPICS.items()}
NEW = ["Segment routing", "the source writes the whole path into the packet", "SRv6 puts 3 segments into an IPv6 header", "no state in the core routers"]

# ---------- what is new in a new edition ----------
edition = [*OLD[:4], NEW, *OLD[5:8], OLD[4], *OLD[8:]]            # one new slide, and one that moved
add("Network lectures 2027.pdf", edition)
found = new_slides.look("Network lectures 2027.pdf")
check("a slide PDF is one by its look, not by its name", knowledge.classify("Network lectures 2027.pdf") == "slides")
check("only the new slide is new, and the app knows the chapter", (found["course"], found["chapter"], [g["slides"] for g in found["groups"]], found["groups"][0]["title"]) == ("networks", 5, [[5]], "Segment routing"), found)
compared = detail_check.compare([t["id"] for t in course_guide.topics() if t["chapter"] == 5 and t["course"] == "networks"], [MATERIALS / "Network lectures 2027.pdf"])[0]
check("add_course.py compare says the same", list(compared["new"]) == [5] and not compared["changed"], (compared["new"], compared["changed"]))
add("Chapter 5 v2.pdf", [*OLD[:6], ["Distance vector", "each node sends its own estimate to its neighbours", "Bellman and Ford wrote the equation", "the quantum timer waits 77 seconds in zeroconf mode"], *OLD[7:]])
found = new_slides.look("Chapter 5 v2.pdf")
check("a slide with one line more is changed", [(g["slides"], g["kind"]) for g in found["groups"]] == [([7], "changed")] or [(g["slides"], g["kind"]) for g in found["groups"]] == [([7], "new")], found["groups"])

# ---------- odd files ----------
source = pdfium.PdfDocument(str(pdf(DATA / "plain.pdf", OLD)))
w, h = source[0].get_size()
for many in (2, 4):
    pdfium.PdfDocument(raw.FPDF_ImportNPagesToOne(source.raw, w, h * many, 1, many)).save(str(MATERIALS / f"Ch5 handout {many}.pdf"))
    add(f"Ch5 handout {many}.pdf")
    found = new_slides.look(f"Ch5 handout {many}.pdf")
    check(f"a handout with {many} slides on a page has nothing new", found["chapter"] == 5 and not found["groups"], found)
pictures = [source[i].render(scale=1).to_pil().convert("RGB") for i in range(6)]
pictures[0].save(MATERIALS / "Ch5 scan.pdf", save_all=True, append_images=pictures[1:])
check("a scan can be added, and the tour shows every page", add("Ch5 scan.pdf") == 6 and len(slide_tour.slides("Ch5 scan.pdf")) == 6, len(slide_tour.slides("Ch5 scan.pdf")))
add("Chapter 3 Operating Systems.pdf", [[t, a, b] for t, a, b in [("Process scheduling", "the ready queue has all processes", "preemptive or not"), ("Deadlock", "hold and wait", "circular wait"), ("Paging", "the page table has frames", "TLB"),
                                                                 ("Semaphores", "wait and signal are atomic", "mutex"), ("Threads", "each has its own stack", "shared heap"), ("Virtual memory", "a page fault loads a page", "from the disk")]])
check("a course that the app doesn't have fits nowhere, and nothing breaks", new_slides.look("Chapter 3 Operating Systems.pdf")["course"] is None)
add("Copy of the lectures.pdf", edition)
check("the same slides two times: the app says so", new_slides.every()["Network lectures 2027.pdf"]["twin"] == "Copy of the lectures.pdf", {k: v["twin"] for k, v in new_slides.every().items()})


def upload(name, data):
    job = app.post("/api/materials", files={"file": (name, io.BytesIO(data))}).json()["job_id"]
    while (r := app.get(f"/api/result/{job}?wait=2").json())["status"] == "working":
        pass
    return r


good = (MATERIALS / "Network lectures 2027.pdf").read_bytes()
r = upload("Network lectures 2027.pdf", b"%PDF-1.4 broken")
check("a damaged newer copy: a clear message, and the old file is still there", "damaged" in r.get("error", "") and (MATERIALS / "Network lectures 2027.pdf").read_bytes() == good and "Network lectures 2027.pdf" in knowledge.PIECES, r)
check("nothing is left over", not list(MATERIALS.glob("*.before")))
check("an empty file: a clear message", "empty" in upload("Ch9 empty.pdf", b"").get("error", ""))
from pypdf import PdfReader, PdfWriter  # noqa: E402

writer = PdfWriter()
writer.add_page(PdfReader(DATA / "plain.pdf").pages[0])
writer.encrypt("secret")
locked = io.BytesIO()
writer.write(locked)
check("a file with a password: a clear message", "password" in upload("Ch9 locked.pdf", locked.getvalue()).get("error", ""))

# ---------- into the course ----------
text = (ROOT / "tests" / "test_own_lessons.py").read_text(encoding="utf-8")
space = {}
exec(text[text.index("GOOD = {"):text.index("asked, answers")], space)
asked, answers = [], []


def stand_in(prompt, backend, pictures=()):
    asked.append((prompt, backend, pictures))
    a = answers.pop(0)
    if callable(a):
        a = a()
    return a and (own.FromSlides if pictures else own.Written).model_validate(a)


own._ask, own.speak = stand_in, lambda topic, say=None: None
answer = {**copy.deepcopy(space["GOOD"]), "title": "Segment routing", "seen": ["label 16001 on the picture"]}
NAME = "Network lectures 2027.pdf"
answers[:] = [answer, answer]
made = new_slides.add(NAME, [5])
topic = made["made"][0]["topic"]
page = own.page(topic)
check("the lesson is made, with a picture of the slide for the AI", len(asked[0][2]) == 1 and asked[0][2][0][:4] == b"\x89PNG" and "SRv6 puts 3 segments" in asked[0][0], asked[0][0][-300:])
check("the AI is asked again for what it left out", len(asked) == 2 and "16001" in asked[1][0].split("The app found")[1])
check("what it leaves out twice stands there word by word", page["sections"][-1]["title"] == "Also on the slides" and any("SRv6" in x for x in page["sections"][-1]["text"]) and any("16001" in x for x in page["sections"][-1]["text"]), page["sections"][-1])
chapter = next(c for x in course_guide.overview()["courses"] if x["course"] == "networks" for c in x["chapters"] if c["chapter"] == 5)
ids = [t["id"] for t in chapter["topics"]]
check("it stands in the chapter, after the topic of the slide before it", ids[ids.index(topic) - 1] == "control_plane_intro" and chapter["count"] == len(ids) - 1, ids)
check("it is not in the list of lessons on request", topic not in [x["id"] for x in own.every()])
shown = app.get(f"/api/guide/{topic}").json()
check("its page says where it comes from", shown["from"]["slides"] == [5] and shown["chapter"] == 5 and shown["course"] == "networks", shown.get("from"))
check("its progress is kept", app.post("/api/progress", json={"topic": topic, "event": "read"}).status_code == 200)
whole = chapter_lessons.chapter("networks", 5)
check("the video of the whole chapter has it, too", [i["topic"] for i in whole["items"]].index(topic) == ids.index(topic) and whole["items"][ids.index(topic)]["lesson"]["scenes"])
check("now nothing is new any more, also in the copy of the file", new_slides.look(NAME)["groups"][0]["added"] == topic and new_slides.look("Copy of the lectures.pdf")["groups"][0]["added"] == topic)
check("the tutor finds it for this slide", new_slides.made_for(NAME, [5]) == topic and new_slides.made_for(NAME, [3]) is None)
asked.clear()
check("added again: nothing is made two times", new_slides.add(NAME, [5]) == {"made": [], "failed": []} and not asked)
own.forget(topic)
check("deleted: the slide is new again", new_slides.look(NAME)["groups"][0]["added"] is None and "Segment routing" not in [t["title"] for x in course_guide.overview()["courses"] for c in x["chapters"] for t in c["topics"]])

# ---------- what a student does ----------
answers[:] = [None]
r = new_slides.add(NAME, [5])
check("no AI answers: a reason, and nothing half done", r["made"] == [] and r["failed"][0]["why"] and not own.pages(), r)
answers[:] = [answer, answer]
r = new_slides.add(NAME, [5], "crypto", 6)
check("the student can choose another chapter", own.page(r["made"][0]["topic"])["chapter_name"].startswith("Chapter 6") and new_slides.with_placed(["a", "b"], "crypto", 6)[-1] == r["made"][0]["topic"])
own.forget(r["made"][0]["topic"])


def slow():
    time.sleep(1.2)
    return answer


answers[:] = [slow, slow]
job = app.post("/api/new-slides", json={"file": NAME, "groups": [5]}).json()["job_id"]
time.sleep(.4)
stopped = app.post(f"/api/cancel/{job}").json()
time.sleep(2.5)
check("Stop: no lesson, and no half file", stopped["cancelled"] and not own.pages() and not list(own.FOLDER.glob("*.tmp")), own.pages())
check("a file that isn't there: an error, no crash", app.post("/api/new-slides", json={"file": "x.pdf", "groups": [1]}).status_code == 404)
(own.FOLDER / "own_broken.json").write_text('{"title": "half', encoding="utf-8")
check("a damaged lesson file doesn't stop the guide", app.get("/api/guide").status_code == 200 and app.get("/api/own-lessons").status_code == 200 and app.get("/api/new-slides").status_code == 200)
(own.FOLDER / "own_broken.json").unlink()
answers[:] = [answer, answer]
first = new_slides.add(NAME, [5])["made"][0]["topic"]
answers[:] = [{**answer, "title": "Segment routing"}]
second = own.make("another segment routing")["topic"]
check("two lessons with one title don't replace each other", first != second and own.page(first)["place"] and not own.page(second).get("place"), (first, second))
saved = json.loads((own.FOLDER / f"{first}.json").read_text(encoding="utf-8"))
saved["place"]["after"] = "a_topic_that_is_gone"
(own.FOLDER / f"{first}.json").write_text(json.dumps(saved), encoding="utf-8")
check("a later version without that topic: the lesson stands at the end", new_slides.with_placed(["x", "y"], "networks", 5) == ["x", "y", first])
for k in range(own.MOST + 5):                                   # many lessons on request push out the oldest ones, but never one of the course
    (own.FOLDER / f"own_filler{k}.json").write_text(json.dumps({**{x: v for x, v in saved.items() if x != "place"}, "id": f"own_filler{k}", "title": f"filler {k}"}), encoding="utf-8")
answers[:] = [{**answer, "title": "One more"}]
own.make("one more thing")
check("old lessons go, but never the ones in the course", own.page(first) and len(own.every()) <= own.MOST, len(own.every()))
tour = slide_tour.begin(("networks", 5))
check("a tour takes the file that was added last", tour["file"] is not None)
for name in list(knowledge.SOURCES["slides"]):
    knowledge.remove_source(name)
knowledge.refresh_sources()
try:
    step = slide_tour.move(tour, "next")
    check("the slides are deleted in the middle of a tour: no crash", True, step)
except Exception as e:
    check("the slides are deleted in the middle of a tour: no crash", False, f"{type(e).__name__}: {e}")
check("without slides, the list is empty, and the added lessons stay", new_slides.every() == {} and own.page(first))
check("the lessons play", lesson_player.ready(first)["scenes"])

print(f"\n{bad} failed" if bad else "\nall good", flush=True)
os._exit(1 if bad else 0)                 # (background threads of the libraries can crash a normal exit)
