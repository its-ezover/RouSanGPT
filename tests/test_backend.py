"""Checks of the app's inner parts, without a browser and without Gemini.

    python tests/test_backend.py

Runs on an empty, temporary data folder (your own data is never touched).
Exit code 0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-test-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ingest_lib  # noqa: E402
import knowledge  # noqa: E402
import quiz  # noqa: E402
import server  # noqa: E402

problems = []


def check(what, ok):
    print(("PASS  " if ok else "FAIL  ") + what, flush=True)
    if not ok:
        problems.append(what)


# ---- every chat has its own quiz ----
def play(state, answer, results):
    quiz.use_state(state)            # what agent.Session.ask does before each answer
    results.append(quiz.check_quiz_answer(1, answer))


chat_a, chat_b = quiz.new_state(), quiz.new_state()
chat_a["questions"] = [{"type": "multiple_choice", "question": "Layer of TCP?", "packet_capture": "",
                        "options": ["Transport", "Network"], "correct_answer": "Transport", "explanation": ""}]
chat_b["questions"] = [{"type": "fill_in_the_blank", "question": "Port of DNS?", "packet_capture": "",
                        "options": [], "correct_answer": "53", "explanation": ""}]
results_a, results_b = [], []
threads = [threading.Thread(target=play, args=(chat_a, "A", results_a)),
           threading.Thread(target=play, args=(chat_b, "53", results_b))]
for t in threads:
    t.start()
for t in threads:
    t.join()
check("chat A checks its own quiz", results_a[0].get("correct") is True)
check("chat B checks its own quiz", results_b[0].get("correct") is True)
check("each chat keeps its own score", chat_a["answered"] == {1: True} and chat_b["answered"] == {1: True})
outside = quiz.check_quiz_answer(1, "A")
check("outside a chat there is no quiz from a chat", "error" in outside)

# ---- the counter of files being added is safe with many threads ----
counter = server.Counter()


def bump():
    for _ in range(20000):
        counter.add(1)
        counter.add(-1)


workers = [threading.Thread(target=bump) for _ in range(8)]
for w in workers:
    w.start()
for w in workers:
    w.join()
check("the counter is back at 0 after 320000 changes from 8 threads", counter.value == 0 and not counter)

# ---- course search: one embedding for all groups gives the same pieces ----
notes = Path(DATA) / "notes.txt"
notes.write_text("\n".join([
    "TCP opens a connection with a three-way handshake: SYN, SYN-ACK, ACK.",
    "UDP sends datagrams without a connection.", "", "",
    "DNS translates host names into IP addresses.",
    "A resolver asks root, TLD and authoritative servers.", "", "",
    "Dijkstra's algorithm finds the shortest paths from one router.",
    "OSPF uses it to build forwarding tables.", "", ""]), encoding="utf-8")
notes_files = [n for n in knowledge.PIECES if n.endswith("(RouSanGPT study notes).md")]
check(f"the study notes that ship with the app are loaded ({len(notes_files)} files)", len(notes_files) == 11)
check("unchanged study notes are not loaded twice", knowledge._import_notes() == 0)
check("study notes are BOOK/OTHER material", all(knowledge.classify(n) == "other" for n in notes_files))
base = knowledge.count()
pieces = ingest_lib.add_file(notes)
knowledge.refresh_sources()
check(f"a text file is split into pieces ({pieces})", pieces == 3)
check("the materials list knows the file",
      [m for m in knowledge.materials() if m["name"] == "notes.txt"] == [
          {"name": "notes.txt", "group": "other", "pieces": 3}])
in_chroma = lambda name: len(knowledge._collection().get(where={"source": name}, include=[])["ids"])  # noqa: E731
check("the pieces are in the materials file and the meaning index",
      knowledge.count() == base + 3 and in_chroma("notes.txt") == 3)
other = [("BOOK/OTHER", ["notes.txt"], 2)]
found = knowledge.search("How does name resolution work?", other)
check("meaning search: other words for DNS find the DNS piece first", "DNS" in found[0][1])
check("keyword search: an exact term finds its piece first",
      "Dijkstra" in knowledge.search("Dijkstra", other)[0][1])
check("the keyword part works alone", "Dijkstra" in knowledge._keyword("Dijkstra OSPF", ["notes.txt"], 2)[0][3])
check("words like AND / NEAR( are not search commands",
      isinstance(knowledge.search('TCP AND "NEAR(', other), list))
check("groups without files are skipped", knowledge.search("x", [("SLIDES", [], 3)]) == [])
check("an all-Arabic message needs an English search", knowledge.needs_english("شو هو تشفير قيصر")
      and not knowledge.needs_english("شو يعني TCP handshake؟"))
check("contents pages and outline slides are skipped", knowledge.is_toc("Chapter 3 outline 3.1 services")
      and not knowledge.is_toc("TCP opens a connection with a three-way handshake"))
import agent  # noqa: E402
tool = agent.search_course_materials("Feistel cipher decryption subkeys reverse order")
check("the search tool returns excerpts with file and place (here from the study notes)",
      any("Crypto Ch4" in e["file"] for e in tool["excerpts"]) and "where" in tool["excerpts"][0])
check("old excerpts are cut, the question stays",
      agent._without_excerpts("Course material excerpts:\n[x]\nabc\n\nStudent message: hi\n\n(n)")
      == "Student message: hi\n\n(n)")


# ---- a tool crash becomes an error result, never a model failure (O5) ----
def _crashing_tool(topic: str = "") -> dict:
    raise ValueError("the tool broke inside")


wrapped = agent.safe(_crashing_tool)
try:
    result = wrapped("anything")
    crashed = isinstance(result, dict) and "error" in result and "_crashing_tool" in result["error"]
except Exception as e:
    crashed = False
    result = str(e)
check("a tool that crashes returns its error instead of escaping into the model-failure path", crashed)
check("... and keeps its name and signature for the tool schema",
      wrapped.__name__ == "_crashing_tool" and "topic" in __import__("inspect").signature(wrapped).parameters)

# ---- a slide named by its number ("chapter 5 slide 14") ----
ref = knowledge.slide_reference
check("slide numbers are read from the message",
      ref("animate chapter 5 slide 14") == (5, [14]) and ref("Slide #14 of Ch.05") == (5, [14])
      and ref("ch5 slide no. 14") == (5, [14]) and ref("explain slide 14") == (None, [14]))
check("'slide 5-14' is the printed number, 'slides 5-7' is a range",
      ref("animate slide 5-14") == (5, [14]) and ref("chapter 3 slides 5-7") == (3, [5, 6, 7])
      and ref("chapter 3 slides 5 and 9") == (3, [5, 9])
      and len(ref("chapter 3 slides 1 to 60")[1]) == knowledge.MAX_SLIDES)
check("Arabic words and digits work too", ref("اشرح شابتر 5 سلايد 14") == (5, [14])
      and ref("اشرح شابتر ٥ سلايد ١٤") == (5, [14]))
check("other messages name no slide", ref("how does a sliding window of 14 work?") is None
      and ref("explain chapter 5") is None)
from pptx import Presentation  # noqa: E402
from pptx.util import Inches  # noqa: E402
for chapter in (5, 6):
    deck = Presentation()
    for n in range(1, 4):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        if n == 3:
            continue                             # a slide without text
        inner = slide.shapes.add_group_shape().shapes.add_group_shape()
        inner.shapes.add_textbox(0, 0, Inches(1), Inches(1)).text_frame.text = f"grouped {chapter}-{n} " + "x" * 900
    deck.save(Path(DATA) / f"Chapter_{chapter}_V7.pptx")
    ingest_lib.add_file(Path(DATA) / f"Chapter_{chapter}_V7.pptx")
knowledge.refresh_sources()
got = agent.find_material("animate chapter 5 slide 2")
asked = [f for f in got if f[0] == "REQUESTED SLIDE"]
check("the named slide comes first, whole, with the text inside groups",
      got[:2] == asked and len(asked) == 2 and "grouped 5-2" in asked[0][1]
      and all(m == {"source": "Chapter_5_V7.pptx", "location": "slide 2"} for _, _, m in asked))
check("the named slide is not repeated by the search",
      sum(m["source"] == "Chapter_5_V7.pptx" and m["location"] == "slide 2" for _, _, m in got) == 2)
check("the search tool opens a slide by its number",
      agent.search_course_materials("chapter 6 slide 1")["excerpts"][0]["file"] == "Chapter_6_V7.pptx")
check("a slide without text is explained",
      "no text is stored" in knowledge.find_slides("chapter 5 slide 3", knowledge.SOURCES["slides"])[0][0])
check("no chapter and several slide files: no guess",
      knowledge.find_slides("explain slide 2", knowledge.SOURCES["slides"]) == []
      and knowledge.find_slides("chapter 9 slide 2", knowledge.SOURCES["slides"]) == [])
check("a follow-up without a chapter uses the chat's chapter",
      agent.find_material("now slide 2", ["chapter 6"])[0][2] == {"source": "Chapter_6_V7.pptx", "location": "slide 2"})

# ---- follow-ups are read together with the chat ----
import followups  # noqa: E402


def turn(*messages):
    t = followups.read(messages[:-1], messages[-1])
    return t.kind, t.slides, t.topic


check("'explain the process' after a slide is about that slide",
      turn("animate ch5 slide 14", "explain the process") == ("vague", (5, [14]), ""))
check("'chapter 5', 'slide 14', 'animate' in three messages",
      turn("chapter 5", "slide 14") == ("slide", (5, [14]), "")
      and turn("chapter 5", "slide 14", "animate") == ("vague", (5, [14]), ""))
check("next and previous slide", turn("ch5 slide 14", "next slide") == ("slide", (5, [15]), "")
      and turn("ch5 slide 14", "next slide", "why?", "and the next one")[1] == (5, [16])
      and turn("ch5 slide 14", "go to the previous slide")[1] == (5, [13])
      and turn("quiz me on UDP", "next one")[1] is None and turn("next slide")[1] is None)
check("a new topic leaves the slide", turn("ch5 slide 14", "what is UDP?") == ("new", None, "what is UDP?")
      and turn("ch5 slide 14", "what is UDP?", "give me an example") == ("vague", None, "what is UDP?"))
check("a message that points back keeps the topic",
      turn("ch5 slide 14", "how does it find the shortest path?")[:2] == ("linked", (5, [14]))
      and turn("ch5 slide 14", "why did we choose w first?")[1] == (5, [14]))
check("quiz answers and Arabic follow-ups keep the topic",
      turn("quiz me on DHCP", "B") == ("vague", None, "quiz me on DHCP")
      and turn("quiz me on DHCP", "53")[0] == "vague"
      and turn("ch5 slide 14", "اشرح العملية اكتر")[:2] == ("vague", (5, [14])))
check("the first message is never a follow-up", turn("explain the process")[0] == "new"
      and turn("what is a process?")[0] == "new")
_, _, query = agent.plan_search("just give me the answer", ["Host A sends 3 segments over TCP, find the RTT"])
check("a follow-up to a problem searches that problem again (hint mode still sees it)",
      query == "Host A sends 3 segments over TCP, find the RTT")
check("a slide's topic skips the labels of its figure",
      followups.slide_topic(["w\n3\n4\nDijkstra's algorithm: example\nD(v)\n5-14"]) == "Dijkstra's algorithm: example")

from google.genai import types as gtypes  # noqa: E402

# ---- a chat keeps its quiz and its tools' inputs after a restart ----
import history_store  # noqa: E402
history_store.init()
links = {"edges": ["u-w:3", "w-v:3"], "source": "u"}
fake_reply = type("Reply", (), {"automatic_function_calling_history": [
    gtypes.Content(role="user", parts=[gtypes.Part(text="animate")]),
    gtypes.Content(role="model", parts=[
        gtypes.Part(function_call=gtypes.FunctionCall(name="animate_dijkstra", args={"edges": ["bad"]})),
        gtypes.Part(function_call=gtypes.FunctionCall(name="animate_dijkstra", args=links))]),
    gtypes.Content(role="user", parts=[
        gtypes.Part(function_response=gtypes.FunctionResponse(name="animate_dijkstra", response={"error": "bad link"})),
        gtypes.Part(function_response=gtypes.FunctionResponse(name="animate_dijkstra", response={"saved_to": "a.mp4"}))]),
]})()
check("only the tool calls that worked are remembered", agent.calls_made(fake_reply) == [("animate_dijkstra", links)])
first = agent.Session()
first._remember(agent.calls_made(fake_reply) + [("search_course_materials", {"query": "x"}),
                                                ("calculator", {"expression": "1" * 5000})])
first.quiz.update(questions=[
    {"type": "fill_in_the_blank", "question": f"Question {n}?", "packet_capture": "", "options": [],
     "correct_answer": f"SECRET{n}", "explanation": f"WHY{n}"} for n in (1, 2)], answered={1: True})
kept_chat = history_store.create_chat()
history_store.add_exchange(kept_chat, "animate", {"reply": "done"})
history_store.save_state(kept_chat, first.state())
again = agent.Session(history_store.history_for_model(kept_chat), history_store.load_state(kept_chat))
check("after a restart the chat still has the tool's inputs and its quiz",
      again.state() == first.state() and again.quiz["answered"] == {1: True} and len(again.made) == 1)
facts = again._chat_facts()
check("the tutor sees the inputs and the next question, but no quiz answers",
      "w-v:3" in facts and "Question 2?" in facts and "SECRET" not in facts and "WHY" not in facts)
check("the page never gets the quiz answers", "SECRET" not in str(history_store.get_messages(kept_chat)))
check("these facts are cut from older messages, like the excerpts",
      agent._without_excerpts(f"Course material excerpts:\nx{facts}\n\nStudent message: hi") == "Student message: hi")
history_store.delete_chat(kept_chat)
history_store.save_state(kept_chat, first.state())
check("a deleted chat keeps nothing", history_store.load_state(kept_chat) == {})
check("a new chat knows nothing about other chats", agent.Session()._chat_facts() == "")

# ---- pictures of the slides, for Gemini ----
import io  # noqa: E402
import slide_images  # noqa: E402
from PIL import Image  # noqa: E402
slide_images.MATERIALS.mkdir(exist_ok=True)
pages = [Image.new("RGB", (400, 300), c) for c in ("red", "lime", "blue")]
pdf_deck = slide_images.MATERIALS / "Ch07-Colours.pdf"
pages[0].save(pdf_deck, save_all=True, append_images=pages[1:])


def colour(png):
    r, g, b = Image.open(io.BytesIO(png)).convert("RGB").getpixel((700, 500))
    return "red" if r > 200 else "lime" if g > 200 else "blue" if b > 200 else "?"


check("a slide picture is the right page",
      [colour(slide_images.slide_png(pdf_deck.name, n)) for n in (1, 2, 3)] == ["red", "lime", "blue"])
check("no picture: a page that does not exist, a missing file, a path outside the materials",
      slide_images.slide_png(pdf_deck.name, 4) is None and slide_images.slide_png(pdf_deck.name, 0) is None
      and slide_images.slide_png("nothing.pptx", 1) is None
      and slide_images.slide_png("../chats.db", 1) is None)

pptx_deck = slide_images.MATERIALS / "Chapter_5_V7.pptx"
shutil.copy(Path(DATA) / "Chapter_5_V7.pptx", pptx_deck)
real_convert, conversions, told = slide_images._convert, [], []
real_one, real_soffice = slide_images._one_slide, slide_images._soffice
slide_images._one_slide = lambda path, number: None     # first: the whole-file way
slide_images._soffice = lambda: "soffice"


def fake_convert(path, target, background=False):
    conversions.append(path.name)
    slide_images.CACHE.mkdir(exist_ok=True)
    shutil.copy(pdf_deck, target)


slide_images._convert = fake_convert
pictures = [slide_images.slide_png(pptx_deck.name, n, lambda: told.append(1)) for n in (1, 2)]
check("a PowerPoint file is converted once, and the student is told",
      [colour(p) for p in pictures] == ["red", "lime"] and len(conversions) == len(told) == 1)
os.utime(pptx_deck, (1, 1))
slide_images.slide_png(pptx_deck.name, 1)
check("a changed file is converted again, and its old PDF is deleted",
      len(conversions) == 2 and len(list(slide_images.CACHE.glob("*.pdf"))) == 1)

session = agent.Session()
wanted = [{"source": pptx_deck.name, "location": "slide 2"}] * 2
message = session._with_pictures("Course material excerpts:\nx\n\nStudent message: hi", wanted)
check("Gemini gets the prompt, the slide's name and one picture of it",
      len(message) == 3 and message[0].text.endswith("hi")
      and message[1].text == "[Picture of: Chapter_5_V7.pptx - slide 2]"
      and message[2].inline_data.mime_type == "image/png" and colour(message[2].inline_data.data) == "lime")
kept = []


class PictureChat:
    def get_history(self):
        return [gtypes.Content(role="user", parts=list(message)),
                gtypes.Content(role="model", parts=[gtypes.Part(text="answer")]),
                gtypes.Content(role="user", parts=list(message))]


real_make = agent.make_chat
agent.make_chat = lambda model, history=None: kept.extend(history)
session.chat = PictureChat()
session._drop_old_excerpts()
agent.make_chat = real_make
check("old pictures leave Gemini's memory, the latest one stays",
      [p.text for p in kept[0].parts] == ["Student message: hi"] and len(kept[2].parts) == 3)

slide_images.forget(pptx_deck.name)
check("removing a file deletes its saved PDF", not list(slide_images.CACHE.glob("*.pdf")))


def broken_convert(path, target, background=False):
    conversions.append(path.name)
    raise RuntimeError("no LibreOffice (test)")


slide_images._convert, conversions = broken_convert, []
check("without a picture the prompt is sent as before, and a failed file is not tried again",
      session._with_pictures("prompt", wanted) == "prompt"
      and session._with_pictures("prompt", wanted) == "prompt" and len(conversions) == 1)
slide_images._failed.clear()


def wait_for_worker():
    for _ in range(100):
        if not slide_images._worker["running"]:
            return
        time.sleep(0.05)


slide_images._convert, conversions = fake_convert, []
slide_images._one_slide = lambda path, number: b"one slide"
with slide_images._full_lock:                    # a background conversion is busy
    quick = slide_images.slide_png(pptx_deck.name, 2)
wait_for_worker()
check("a question does not wait for the background: it gets its one slide, then the file is prepared",
      quick == b"one slide" and conversions == [pptx_deck.name]
      and colour(slide_images.slide_png(pptx_deck.name, 2)) == "lime")
slide_images.prepare([pptx_deck.name, pdf_deck.name, "nothing.pptx"])
wait_for_worker()
check("files that are ready are not prepared again", conversions == [pptx_deck.name])
slide_images._convert, slide_images._one_slide, slide_images._soffice = real_convert, real_one, real_soffice
hidden = Presentation()
for n in range(2):
    hidden.slides.add_slide(hidden.slide_layouts[6])
hidden.slides[0]._element.set("show", "0")
hidden.save(slide_images.MATERIALS / "hidden.pptx")
check("a file with hidden slides never uses the one-slide way",
      slide_images._one_slide(slide_images.MATERIALS / "hidden.pptx", 2) is None)
(slide_images.MATERIALS / "hidden.pptx").unlink()
sent = []
session._ask_gemini = lambda prompt, slides=(): sent.append(slides) or ("ok", [], [], "test")
session.ask("explain chapter 5 slide 2", backend="gemini")
session.ask("now slide 1", backend="gemini")
session.ask("what is UDP?", backend="gemini")
check("only the slides the student asks for are sent as pictures (also in a follow-up)",
      [{m["location"] for m in s} for s in sent] == [{"slide 2"}, {"slide 1"}, set()])
prompts = []
session = agent.Session([{"role": "user", "text": "animate chapter 5 slide 2"}, {"role": "model", "text": "done"}])
session._ask_gemini = lambda prompt, slides=(): prompts.append((prompt, slides)) or ("ok", [], [], "test")
session.ask("explain the process", backend="gemini")
check("a follow-up gets the slide again, with its picture and the follow-up note",
      "[REQUESTED SLIDE: Chapter_5_V7.pptx - slide 2]" in prompts[0][0]
      and agent.FOLLOW_UP_NOTE in prompts[0][0] and prompts[0][1][0]["location"] == "slide 2")
for f in (pdf_deck, pptx_deck):
    f.unlink()

for chapter in (5, 6):
    ingest_lib.remove_source(f"Chapter_{chapter}_V7.pptx")
knowledge.refresh_sources()

ingest_lib.remove_source("notes.txt")
knowledge.refresh_sources()
check("removing a file removes it from both parts",
      knowledge.count() == base and in_chroma("notes.txt") == 0
      and not [m for m in knowledge.materials() if m["name"] == "notes.txt"])
ingest_lib.add_file(notes)                       # (later tests use it)
knowledge.refresh_sources()

# ---- the key test: "Google is busy" is not "the key is wrong" ----
import gemini_client  # noqa: E402
from google.genai import errors  # noqa: E402

BUSY = errors.ServerError(503, {"error": {"code": 503, "status": "UNAVAILABLE",
                                          "message": "This model is currently experiencing high demand."}})
BAD = errors.ClientError(400, {"error": {"code": 400, "status": "INVALID_ARGUMENT",
                                         "message": "API key not valid. Please pass a valid API key."}})
DENIED = errors.ClientError(403, {"error": {"code": 403, "status": "PERMISSION_DENIED", "message": "no"}})
GONE = errors.ClientError(404, {"error": {"code": 404, "status": "NOT_FOUND", "message": "model retired"}})
QUOTA = errors.ClientError(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "slow down"}})


class FakeModels:
    def __init__(self, answers):
        self.answers, self.calls, self.models = list(answers), 0, []

    def generate_content(self, **kwargs):
        self.calls += 1
        self.models.append(kwargs["model"])
        answer = self.answers.pop(0) if self.answers else "OK"
        if isinstance(answer, Exception):
            raise answer
        return answer


waits, TESTED = [], gemini_client.TEST_MODELS


def try_key(answers):
    """Test a key while Google answers with `answers` (errors or "OK"), without waiting."""
    fake = FakeModels(answers)
    real_make, real_sleep = gemini_client._make, gemini_client.time.sleep
    gemini_client._make = lambda key, timeout: type("C", (), {"models": fake})()
    gemini_client.time.sleep = waits.append
    try:
        return gemini_client.test_key("AIza" + "x" * 35), fake.calls
    finally:
        gemini_client._make, gemini_client.time.sleep = real_make, real_sleep


(outcome, _), calls = try_key(["OK"])
check("a working key is OK", outcome == gemini_client.KEY_OK and calls == 1)
waits.clear()
(outcome, message), calls = try_key([BUSY, BUSY, "OK"])
check("a busy model: the next model is tried at once, without waiting",
      outcome == gemini_client.KEY_OK and calls == 3 and waits == [] and TESTED[2] in message)
waits.clear()
(outcome, _), calls = try_key([BUSY] * len(TESTED) + ["OK"])
check("every model busy: wait 2 s, then go around again",
      outcome == gemini_client.KEY_OK and waits == [2] and calls == len(TESTED) + 1)
waits.clear()
(outcome, message), calls = try_key([BUSY] * 100)
check("still busy after 3 rounds: 'busy' (the key gets saved)",
      outcome == gemini_client.KEY_BUSY and calls == 4 * len(TESTED) and waits == [2, 4, 8]
      and "saved" in message)
check("the user never sees the raw error", "{" not in message and "503" not in message)
(outcome, _), _ = try_key([QUOTA] * 100)
check("429 too many requests counts as busy", outcome == gemini_client.KEY_BUSY)
(outcome, message), calls = try_key([BAD])
check("an invalid key is 'bad' at once, without retries",
      outcome == gemini_client.KEY_BAD and calls == 1 and message.startswith("This API key isn't valid"))
(outcome, _), _ = try_key([DENIED])
check("403 permission denied is 'bad'", outcome == gemini_client.KEY_BAD)
(outcome, _), _ = try_key([BUSY, BAD])
check("busy, then invalid: 'bad'", outcome == gemini_client.KEY_BAD)
(outcome, _), _ = try_key([GONE, "OK"])
check("a retired model (404) is skipped", outcome == gemini_client.KEY_OK)
waits.clear()
(outcome, _), _ = try_key([GONE] * 100)
check("every model gone (404): an error, without waiting",
      outcome == gemini_client.KEY_ERROR and waits == [])
check("the key test starts with the light model",
      TESTED[0] == "gemini-3.5-flash-lite" and len(set(TESTED)) == len(TESTED))
check("the app knows 5 different models by itself",
      len(gemini_client.MODELS) == 5 and len(set(gemini_client.MODELS)) == 5)

# the /api/settings/key endpoint saves a key when Google was only busy
import settings  # noqa: E402
real_test = gemini_client.test_key
for outcome, saved in [(gemini_client.KEY_BUSY, True), (gemini_client.KEY_BAD, False)]:
    settings.save({"gemini_api_key": ""})
    gemini_client.test_key = lambda key, o=outcome: (o, "message")
    try:
        server.set_key(server.KeyRequest(key="AIza" + "y" * 35))
    except server.HTTPException:
        pass
    check(f"the key is {'saved' if saved else 'not saved'} when the test says '{outcome}'",
          (settings.get("gemini_api_key") == "AIza" + "y" * 35) == saved)
gemini_client.test_key = real_test
settings.save({"gemini_api_key": ""})


# ---- a chat switches model, then waits and retries, when Gemini is busy ----
class FakeChat:
    def __init__(self, model, answers):
        self.model, self.answers = model, answers

    def send_message(self, prompt):
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return (self.model, answer)

    def get_history(self):
        return []


agent = server.agent


def chat_with(answers):
    """Ask a chat while Gemini answers with `answers`. Returns (reply or error, notes, waits)."""
    session, shown, slept = agent.Session(), [], []
    agent.gemini_models.forget_failures()        # (each case starts with all models working)
    session.model = agent.MODELS[0]
    session.chat = FakeChat(agent.MODELS[0], answers)
    session.on_status = shown.append
    real_make, real_sleep = agent.make_chat, gemini_client.time.sleep
    agent.make_chat = lambda model, history=None: FakeChat(model, answers)
    gemini_client.time.sleep = slept.append
    try:
        return session.send("hi"), shown, slept, session
    except RuntimeError as e:
        return str(e), shown, slept, session
    finally:
        agent.make_chat, gemini_client.time.sleep = real_make, real_sleep


reply, shown, slept, session = chat_with([BUSY, BUSY, "the answer"])
check("a busy chat switches to the next models and stays there",
      reply == (agent.MODELS[2], "the answer") and session.model == agent.MODELS[2] and slept == [])
check("the page is told 'Gemini is busy, trying another model', then the note is cleared",
      shown[0].startswith("Gemini is busy, trying another model") and shown[-1] == "")
reply, shown, slept, _ = chat_with([BUSY] * len(agent.MODELS) + ["the answer"])
check("every model busy: the chat waits 2 s and retries",
      reply[1] == "the answer" and slept == [2] and any("retrying (1 of 3)" in m for m in shown))
reply, shown, slept, _ = chat_with([BUSY] * 100)
check("busy for too long: a friendly message, not the raw error",
      reply.startswith("Gemini is busy") and "{" not in reply and slept == [2, 4, 8])
reply, _, _, _ = chat_with([BAD])
check("a wrong key in a chat says so", "API key is not valid" in reply)

# ---- cryptography tools: the worked examples from the course slides ----
import cipher_tools as ct  # noqa: E402
import finite_field_tools as ff  # noqa: E402
import number_theory_tools as nt  # noqa: E402

r = nt.extended_euclid(1759, 550)
check("extended Euclid: 1759x + 550y = 1 gives x = -111, y = 355",
      (r["gcd"], r["x"], r["y"]) == (1, -111, 355))
check("the inverse of 11 in Z26 is 19", nt.modular_inverse(11, 26)["inverse"] == 19)
check("6 has no inverse mod 26", nt.modular_inverse(6, 26)["has_inverse"] is False)
check("20^62 mod 77 = 15 and 8^-1 mod 17 = 15",
      nt.modular_power(20, 62, 77)["result"] == 15 and nt.modular_power(8, -1, 17)["result"] == 15)
r = nt.miller_rabin_test(1729, [671])
check("Miller-Rabin: 1729 with a = 671 is composite (k = 6, q = 27)",
      (r["k"], r["q"]) == (6, 27) and r["conclusion"].startswith("composite"))
check("phi(21) = 12", nt.euler_totient(21)["phi"] == 12)
check("CRT: x = 2 mod 3, 3 mod 5, 2 mod 7 gives 23", nt.chinese_remainder([2, 3, 2], [3, 5, 7])["x"] == 23)
check("big numbers given as text stay exact: gcd = 67",
      nt.gcd_euclid("521262320887169", "15068555596066421")["gcd"] == 67)
r = nt.extended_euclid("521262320887169", "15068555596066421")
check("big results go back as text, and a*x + b*y = 67",
      isinstance(r["y"], (int, str)) and 521262320887169 * int(r["x"]) + 15068555596066421 * int(r["y"]) == 67
      and all(not isinstance(v, int) or abs(v) < 2 ** 53 for row in r["table"] for v in row.values()))
check("bad input gives an error message, not a crash", "error" in nt.modular_power("abc", 2, 5))
r = ff.polynomial_arithmetic("x^3 + x^2 + 2", "x^2 - x + 1", "divide", 0)
check("polynomial division: quotient x + 2, remainder x", (r["quotient"], r["remainder"]) == ("x + 2", "x"))
check("x^3 + x + 1 is irreducible over GF(2)", ff.polynomial_arithmetic("x^3+x+1", "", "factor")["irreducible"])
r = ff.gf2n_arithmetic("x^5 + x^2 + x", "x^7 + x^4 + x^3 + x^2 + x", "multiply")
check("GF(2^8) product is x^5 + x^3 + x^2 + x + 1", r["result"]["polynomial"] == "x^5 + x^3 + x^2 + x + 1")
check("in GF(2^8) the inverse of x^5 is x^5 + x^4 + x^3 + x",
      ff.gf2n_arithmetic("x5", "", "inverse")["inverse"]["polynomial"] == "x^5 + x^4 + x^3 + x")
check("Caesar: meet me after the toga party", ct.caesar_cipher("meet me after the toga party", 3)["result"]
      == "PHHW PH DIWHU WKH WRJD SDUWB")
check("Vigenere with key deceptive", ct.vigenere_cipher("we are discovered save yourself", "deceptive")["result"]
      == "ZICVTWQNGRZGVTWAVZHCQYGLMGJ")
check("Playfair with key monarchy", ct.playfair_cipher("move forward", "monarchy")["result"] == "ON UF PH NZ RM BZ")
check("Hill cipher: paymoremoney", ct.hill_cipher("paymoremoney", "17 17 5 21 18 21 2 2 19")["result"]
      == "RRLMWBKASPDH")
check("Hill decryption gives the plaintext back",
      ct.hill_cipher("RRLMWBKASPDH", "17 17 5 21 18 21 2 2 19", "decrypt")["result"] == "paymoremoney")
check("rail fence of depth 2", ct.rail_fence_cipher("meet me after the toga party", 2)["result"]
      == "MEMATRHTGPRYETEFETEOAAT")
check("row transposition with key 4312567",
      ct.row_transposition_cipher("attack postponed until two am", "4312567", padding="xyz")["result"]
      == "TTNAAPTMTSUOAODWCOIXKNLYPETZ")
check("Caesar brute force finds key 3",
      ct.caesar_cipher("PHHW PH DIWHU WKH WRJD SDUWB", mode="brute_force")["most_likely"][0]["key"] == 3)
check("crypto lecture PDFs count as slides, homework PDFs do not",
      knowledge.classify("Ch02-Number Theory.pdf") == "slides" and knowledge.classify("Ch3 HW.pdf") == "homework"
      and knowledge.classify("Ch1_suggested_solution.pdf") == "answers")

# ---- fixes from the code review of the first version ----
import extra_tools  # noqa: E402
import more_tools  # noqa: E402
import tools  # noqa: E402

check("an answer key saved as slides stays hidden (Ch3_solutions.pptx, HW2_answers.ppt)",
      knowledge.classify("Ch3_solutions.pptx") == "answers" and knowledge.classify("HW2_answers.ppt") == "answers"
      and knowledge.classify("Lecture5.pptx") == "slides")
check("'resolution' is not 'solution': DNS_name_resolution.pdf is a book, HW2.pdf is homework",
      knowledge.classify("DNS_name_resolution.pdf") == "other"
      and knowledge.classify("ARP_address_resolution.pdf") == "other" and knowledge.classify("HW2.pdf") == "homework")
check("checksum: '1010' is binary, hex needs digits other than 0/1 or 0x",
      extra_tools._to_int("1010", 16) == 0b1010 and extra_tools._to_int("0x1010", 16) == 0x1010)
r = extra_tools.internet_checksum_calculate(["01011100", "01100101"])
check("checksum: the textbook's 8-bit example works", (r["word_size_bits"], r["checksum"]) == (8, "00111110"))
r = extra_tools.internet_checksum_calculate(["0110011001100000", "0101010101010101", "1000111100001100"])
check("checksum: Kurose's 16-bit example still works", r["checksum"] == "1011010100111101")
r = tools.split_into_subnets("10.0.0.0/24", 128)
check("128 subnets: 64 listed, and the reply says it is cut short",
      r["truncated"] and r["total_subnets"] == 128 and len(r["subnets"]) == 64)
check("2^24 subnets do not fill the memory", tools.split_into_subnets("10.0.0.0/8", 2 ** 24)["truncated"])
check("a link rate of 0 is an error message, not a crash", "error" in tools.delay_calculation(1000, 0, 10))
check("Dijkstra keeps the cheaper of two equal links",
      more_tools.dijkstra_shortest_paths(["A-B:1", "A-B:5"], "A")["shortest_distances"]["B"] == 1)
check("Dijkstra accepts names with hyphens",
      more_tools.dijkstra_shortest_paths(["R-1->R-2:3"], "R-1")["shortest_distances"]["R-2"] == 3)
check("the calculator refuses answers with millions of digits",
      "error" in extra_tools.calculator("((10**999)**1000)**1000") and "error" in extra_tools.calculator("(9**999)**999"))

# ---- every tool can be given to the AI (one broken tool breaks every chat) ----
import collections  # noqa: E402

import formula_tools  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from google import genai  # noqa: E402
from google.genai import types as genai_types  # noqa: E402
from ollama._utils import convert_function_to_tool  # noqa: E402


def as_ai_tools(tools):
    """Build the Gemini and the Ollama description of every tool; list what fails."""
    fake = genai.Client(api_key="test-key-not-used")
    broken = []
    for f in tools:
        try:
            genai_types.FunctionDeclaration.from_callable(client=fake, callable=f)
            convert_function_to_tool(f)
        except Exception as e:
            broken.append(f"{f.__name__}: {e}")
    return broken


# a formula tool made by a student, and one saved before a built-in tool took its name
FORMULA = {"description": "Queuing delay from the queue length and the link rate.",
           "params": [{"name": "packets", "description": "packets in the queue", "example": 3},
                      {"name": "L", "description": "bits per packet", "example": 8000},
                      {"name": "R", "description": "link rate in bits per second", "example": 1e6}],
           "formula": "packets * L / R", "unit": "s"}
formula_tools.add_spec({**FORMULA, "name": "queue_delay"}, set())
formula_tools.add_spec({**FORMULA, "name": "caesar_cipher"}, set())   # as if saved before today
tools_now = agent.all_tools()
names = [f.__name__ for f in tools_now]
check("every tool has a description for the AI",
      all(f.__doc__ and f.__doc__.strip() for f in tools_now))
check("no two tools share a name, even with an old formula tool called caesar_cipher",
      not [n for n, c in collections.Counter(names).items() if c > 1])
check("the built-in caesar_cipher wins, and the student's other formula tool still works",
      dict(zip(names, tools_now))["caesar_cipher"].__module__ == "cipher_tools")
check("the student's formula tool is offered to the AI", "queue_delay" in names)
broken = as_ai_tools(tools_now)
check(f"every tool converts for Gemini and for Ollama {broken}", not broken)
listing = server.list_tools()
check("the Tools panel marks the clashing formula tool as turned off",
      [t["clash"] for t in listing["custom"] if t["name"] == "caesar_cipher"] == [True]
      and [t["clash"] for t in listing["custom"] if t["name"] == "queue_delay"] == [False])
check("the Tools panel still lists the built-in caesar_cipher",
      any(t["name"] == "caesar_cipher" for t in listing["builtin"]))
try:
    server.add_tool(server.FormulaToolRequest(**FORMULA, name="caesar_cipher", replace=True))
    saved_over_builtin = True
except HTTPException:
    saved_over_builtin = False
check("a formula tool cannot be saved under a built-in tool's name, even when editing",
      not saved_over_builtin)
formula_tools.delete_spec("caesar_cipher")
formula_tools.delete_spec("queue_delay")
agent.reload_tools()

# ---- course pictures (explainers): every kind draws, with the slides' numbers ----
import explainers  # noqa: E402,F401
import video_tools  # noqa: E402
import visual_kit  # noqa: E402

broken = []
for kind_name in visual_kit.KINDS:
    try:
        visual = visual_kit.build(kind_name, [])
        for step in [None] + list(range(-1, visual["steps"])):     # the picture and every animation step
            img, d = visual_kit.canvas(visual["title"], visual_kit.DARK if step is not None else visual_kit.LIGHT)
            visual["draw"](d, visual_kit.DARK if step is not None else visual_kit.LIGHT, step)
    except Exception as e:
        broken.append(f"{kind_name}: {e}")
check(f"all {len(visual_kit.KINDS)} explainer kinds draw, as a picture and step by step {broken}", not broken)


def shown(kind_name, inputs=()):
    return visual_kit.build(kind_name, list(inputs))["result"]


check("explainer: Go-Back-N resends 2, 3, 4, 5 and Selective Repeat only 2 (the slides' example)",
      "4 retransmissions" in shown("go_back_n") and "1 retransmissions" in shown("selective_repeat"))
check("explainer: stop-and-wait U = 0.000267 with L = 8000, R = 1 Gbps, RTT = 30 ms",
      "U = 0.000267" in shown("stop_and_wait"))
check("explainer: RTT estimation follows the solutions manual (106.72 ms, DevRTT 14.57)",
      "106.72 + 4 x 14.57" in shown("tcp_rtt"))
check("explainer: TCP Reno goes to 9 after 3 dup ACKs at cwnd 12, Tahoe to 1 then 2, 4, 6",
      "reno: 1, 2, 4, 8, 9, 10, 11, 12, 9" in shown("tcp_congestion")
      and "tahoe: 1, 2, 4, 8, 9, 10, 11, 12, 1, 2, 4, 6" in shown("tcp_congestion"))
check("explainer: packet vs circuit switching gives 10 users and 0.0004",
      "supports 10 users" in shown("packet_vs_circuit") and "0.000424" in shown("packet_vs_circuit"))
check("explainer: Dijkstra least costs from u: v 2, w 3, x 1, y 2, z 4",
      shown("dijkstra_table").endswith("v 2, w 3, x 1, y 2, z 4"))
check("explainer: 200.23.24.170 goes to link 1 (the /24 beats the /21)", "link 1" in shown("longest_prefix_match"))
check("explainer: CRC of 101110 with G = 1001 is 011", shown("crc").startswith("R = 011"))
check("explainer: ciphers and number theory give the slides' answers",
      shown("playfair") == "ON UF PH NZ RM BZ" and shown("vigenere") == "ZICVTWQNGRZGVTWAVZHCQYGLMGJ"
      and "x = -111,  y = 355" in shown("extended_euclid") and "= 19" in shown("modular_inverse"))
check("explainer: the student's own numbers are used", "17^-1 mod 43 = 38" in shown("modular_inverse", ["17", "43"]))
check("explainer: a wrong kind is an error message, not a crash",
      "error" in explainers.draw_explainer("no_such_kind", []))
scene = video_tools.Scene.model_validate({**video_tools._BLANK_SCENE, "title": "t", "narration": "n",
                                          "diagram_type": "anim_explainer", "explainer_kind": "go_back_n"})
check("videos can use the explainers, built step by step", video_tools.make_scene_animation(scene) is not None)

# ---- the storyboard is checked before a video is made (plan step A2) ----
import video_rules  # noqa: E402

TALK = " ".join(["word"] * 40) + "."


SUBJECT = {"anim_dijkstra": "Dijkstra", "go_back_n": "Go-Back-N", "crc": "CRC", "anim_sliding_window": "Sliding window"}


def vscene(**fields):
    title = SUBJECT.get(fields.get("explainer_kind")) or SUBJECT.get(fields.get("diagram_type")) or "t"
    return scene.model_copy(update={"title": title, "bullets": ["b"], "narration": TALK,
                                    "diagram_type": "none", "explainer_kind": "", **fields})


def vproblems(*scenes):     # the Quick limits (35 to 60 words): TALK has 40
    return video_rules.check_storyboard(video_tools.Storyboard(video_title="v", scenes=list(scenes), detail="quick"))


good = [vscene(),
        vscene(diagram_type="sequence", sequence_participants=["Client", "Server"],
               sequence_messages=["Client -> Server: SYN", "Server -> Client: SYN-ACK"]),
        vscene(diagram_type="packet_header", header_fields=[
            "Source port:16", "Destination port:16", "Sequence number:32", "Hdr len:4", "Unused:6",
            "Flags:6", "Receive window:16", "Data:64"],
               narration="Source port and destination port name the two programs. Sequence number counts the "
                         "bytes sent so far. Hdr len gives the header size in words. Unused bits stay zero. "
                         "Flags mark SYN and ACK. Receive window says how much room is left. Data carries the "
                         "application bytes."),
        vscene(diagram_type="anim_dijkstra", graph_edges=["u-v:2", "v-w:3"], graph_source="u"),
        vscene(diagram_type="explainer", explainer_kind="go_back_n"),
        vscene(diagram_type="anim_explainer", explainer_kind="crc"),
        vscene(diagram_type="anim_sliding_window", window_total=8, window_size=3),
        vscene()]                     # a video ends with its short summary (bullets)
check(f"storyboard check: a good script has no problems {vproblems(*good)}", vproblems(*good) == [])
broken = {
    "a message name that is not a participant": vscene(
        diagram_type="anim_message_exchange", sequence_participants=["Client", "Server"],
        sequence_messages=["Client -> DNS server: query"]),
    "a message without '->'": vscene(diagram_type="sequence", sequence_participants=["A", "B"],
                                     sequence_messages=["A to B: hello"]),
    "a Dijkstra start node that is not in the graph": vscene(
        diagram_type="anim_dijkstra", graph_edges=["u-v:2", "v-w:3"], graph_source="x"),
    "a header field that crosses a 32-bit row": vscene(
        diagram_type="packet_header", header_fields=["Source port:16", "Sequence number:32"]),
    "a header that does not end on a full row": vscene(
        diagram_type="packet_header", header_fields=["Source port:16", "Checksum:8"]),
    "an unknown explainer": vscene(diagram_type="explainer", explainer_kind="no_such_kind"),
    "a sliding window that is too big": vscene(diagram_type="anim_sliding_window", window_total=40, window_size=3),
    "a too short narration": vscene(narration="Too short."),
    "a known course mistake": vscene(narration=TALK + " A Go-Back-N receiver buffers out-of-order packets."),
}
missed = [name for name, s in broken.items() if not vproblems(s)]
check(f"storyboard check: every broken scene is caught {missed}", not missed)
twice = vproblems(vscene(diagram_type="explainer", explainer_kind="crc"),
                  vscene(diagram_type="explainer", explainer_kind="crc"),
                  vscene(diagram_type="explainer", explainer_kind="go_back_n"), vscene())
check(f"storyboard check: the same picture twice is caught, in the second scene only {twice}",
      [(i, kind) for i, kind, _ in twice] == [(2, video_rules.PICTURE)])
board = video_tools.Storyboard(video_title="v", scenes=[broken["a Dijkstra start node that is not in the graph"],
                                                        broken["a known course mistake"]], detail="quick")
safe = video_rules.make_safe(board, video_rules.check_storyboard(board))
check("storyboard check: a picture that cannot be drawn becomes bullets",
      safe.scenes[0].diagram_type == "none" and safe.scenes[0].graph_edges == []
      and board.scenes[0].diagram_type == "anim_dijkstra")
check("storyboard check: a sentence with a known mistake is left out",
      "Go-Back-N" not in safe.scenes[1].narration and safe.scenes[1].narration.startswith("word"))
check("storyboard check: a safe script has no picture or mistake problems",
      all(kind == video_rules.WORDS for _, kind, _ in video_rules.check_storyboard(safe)))

# ---- device icons ----
import device_icons  # noqa: E402
import diagram_tools  # noqa: E402

blank = [k for k in device_icons.ICONS for t in ("light", "dark")
         if device_icons.icon_image(k, 64, t).getbbox() is None]
check(f"all {len(device_icons.ICONS)} icons draw in both themes {blank}", not blank)
expected = {"PC1": "pc", "Client": "pc", "Router 1": "router", "R2": "router", "Switch": "switch",
            "DNS server": "dns_server", "local DNS": "dns_server", "Web server": "web_server",
            "Proxy": "server", "Internet": "cloud", "Alice": "person", "Trudy": "attacker",
            "AP": "access_point", "Laptop": "laptop", "KDC": "ca", "Firewall": "firewall"}
wrong = {n: device_icons.icon_kind(n) for n, k in expected.items() if device_icons.icon_kind(n) != k}
check(f"device names get the right icons {wrong}", not wrong)
routing = diagram_tools._with_icons('graph { u -- v [label="2"]; v -- x [label="1"]; }')
check("topology: a link's cost label stays on the link (nodes keep their names u, v, x)",
      routing.count("IMG") == 3 and ">v<" in routing and ">x<" in routing and ">2<" not in routing)
check("topology: a flowchart keeps its boxes",
      "IMG" not in diagram_tools._with_icons('digraph { node [shape=box]; A [label="Encrypt message"]; A -> B; }'))
check("read-aloud skips emojis but keeps Arabic",
      server.spoken.plain("💡 Tip ✅ شو ⚠️") == "Tip  شو.")

# ---- Settings > Look: Classic (flat) or Frutiger Aero ----
import animation_tools  # noqa: E402

check("the look starts as Minimal (the default)", server.get_settings()["look"] == "minimal"
      and settings.look() == "minimal" and not settings.aero())
try:
    server.change_settings(server.SettingsRequest(look="shiny"))
    refused = False
except HTTPException:
    refused = True
check("an unknown look is refused", refused)
import binaries  # noqa: E402

check("video quality starts as Normal", server.get_settings()["video_quality"] == "normal"
      and not settings.light_videos())
try:
    server.change_settings(server.SettingsRequest(video_quality="ultra"))
    refused = False
except HTTPException:
    refused = True
check("an unknown video quality is refused", refused and settings.video_quality() == "normal")
server.change_settings(server.SettingsRequest(video_quality="light"))
check("Light video quality can be chosen", settings.light_videos()
      and server.get_settings()["video_quality"] == "light")
server.change_settings(server.SettingsRequest(video_quality="normal"))
check("captions in videos start on", server.get_settings()["captions"] is True and settings.captions())
server.change_settings(server.SettingsRequest(captions=False))
check("captions can be turned off", server.get_settings()["captions"] is False and not settings.captions())
server.change_settings(server.SettingsRequest(captions=True))
check("the mascot in videos starts on", server.get_settings()["mascot"] is True and settings.mascot())
server.change_settings(server.SettingsRequest(mascot=False))
check("the mascot can be turned off", server.get_settings()["mascot"] is False and not settings.mascot())
server.change_settings(server.SettingsRequest(mascot=True))
check("videos ask before they are made, by default", server.get_settings()["ask_before_video"] is True)
server.change_settings(server.SettingsRequest(ask_before_video=False))
check("asking before a video can be turned off", server.get_settings()["ask_before_video"] is False
      and not settings.ask_before_video())
server.change_settings(server.SettingsRequest(ask_before_video=True))
check("every video is encoded with -preset veryfast; Light keeps fewer details",
      all(a[a.index("-preset") + 1] == "veryfast" for a in (binaries.x264_args(), binaries.x264_args(True)))
      and int(binaries.x264_args(True)[binaries.x264_args(True).index("-crf") + 1])
      > int(binaries.x264_args()[binaries.x264_args().index("-crf") + 1]))
server.change_settings(server.SettingsRequest(look="classic"))
check("Classic can be chosen", settings.look() == "classic" and not settings.aero())
flat_icon = device_icons.icon_image("router", 64, "light")
flat_frame = animation_tools.new_frame("t")[0].getpixel((640, 360))
server.change_settings(server.SettingsRequest(look="aero"))
check("choosing Frutiger Aero takes effect at once", settings.aero() and server.get_settings()["look"] == "aero")
check("Aero icons differ from the flat ones", device_icons.icon_image("router", 64, "light").tobytes() != flat_icon.tobytes())
check("Aero animation frames have the sky, not the flat background",
      animation_tools.new_frame("t")[0].getpixel((640, 360)) != flat_frame)
broken = []
for kind_name in visual_kit.KINDS:
    try:
        visual = visual_kit.build(kind_name, [])
        img, d = visual_kit.canvas(visual["title"], visual_kit.LIGHT)
        visual["draw"](d, visual_kit.LIGHT, None)
    except Exception as e:
        broken.append(f"{kind_name}: {e}")
check(f"every explainer kind also draws in the Aero look {broken}", not broken)
slide = Path(DATA) / "slide.png"
video_tools.draw_slide("Title", ["one", "two"], 1, 2, slide)
aero_slide = slide.read_bytes()
server.change_settings(server.SettingsRequest(look="classic"))
video_tools.draw_slide("Title", ["one", "two"], 1, 2, slide)
check("video slides follow the look", slide.read_bytes() != aero_slide and not settings.aero())

# ---- Cybercore and Y2K: every part follows the look ----
import diagram_tools as dt2  # noqa: E402
import looks  # noqa: E402

drawn = {}
for look_name in ("minimal", "cybercore", "y2k"):
    server.change_settings(server.SettingsRequest(look=look_name))
    broken = []
    for kind_name in visual_kit.KINDS:
        try:
            visual = visual_kit.build(kind_name, [])
            th = visual_kit.DARK if looks.still_theme() == "dark" else visual_kit.LIGHT
            img, d = visual_kit.canvas(visual["title"], th)
            visual["draw"](d, th, None)
            for step in range(-1, min(visual["steps"], 4)):
                img, d = visual_kit.canvas(visual["title"], visual_kit.DARK)
                visual["draw"](d, visual_kit.DARK, step)
        except Exception as e:
            broken.append(f"{kind_name}: {e}")
    check(f"every explainer kind draws in the {look_name} look {broken}", not broken)
    video_tools.draw_slide("n - 1 = 2^k * q", ["a^(q*2^j) mod n"], 1, 2, slide)
    drawn[look_name] = (slide.read_bytes(), device_icons.icon_image("switch", 64, "dark").tobytes(),
                        animation_tools.new_frame("t")[0].getpixel((640, 600)), dt2.draw_sequence_diagram(
                            "t", ["Alice", "Bob"], ["Alice -> Bob: hi"], "seq_" + look_name).get("saved_to"))
check("Cybercore and Y2K slides, icons and frames differ",
      drawn["cybercore"][0] != drawn["y2k"][0] and drawn["cybercore"][1] != drawn["y2k"][1]
      and drawn["cybercore"][2] != drawn["y2k"][2])
check("Minimal frames have its warm flat background (not Classic's navy)",
      drawn["minimal"][2][:3] == (0x1f, 0x1e, 0x1c) and drawn["minimal"][0] != drawn["cybercore"][0])
check("the sequence diagrams are drawn in both looks", all(v[3] for v in drawn.values()))
check("the Graphviz colours follow the look", "-Gbgcolor=#05010d" in looks.graphviz_args("cybercore")
      and looks.graphviz_args("classic") == [])
server.change_settings(server.SettingsRequest(look="classic"))
check("back to Classic", not settings.aero() and settings.look() == "classic")

# ---- math shown as math ----
import rich_text  # noqa: E402

check("pictures: 2^6 * 27 becomes 2, a raised 6, then · 27",
      rich_text.parts("2^6 * 27") == [("2", 0), ("6", 1), (" · 27", 0)])
check("pictures: a nested power a^(q*2^j) and indices x_(i-2)",
      rich_text.parts("a^(q*2^j)") == [("a", 0), ("q·2ʲ", 1)]
      and rich_text.parts("x_(i-2)") == [("x", 0), ("i-2", -1)])
check("pictures: file names, *italics* and the *** of an address range stay as they are",
      rich_text.parts("Ch1_suggested_solution.pdf") == [("Ch1_suggested_solution.pdf", 0)]
      and rich_text.parts("00010*** ****") == [("00010*** ****", 0)]
      and rich_text.parts("use *this* now") == [("use *this* now", 0)])
check("titles: 2^k * q becomes 2ᵏ · q", rich_text.unicode("n - 1 = 2^k * q") == "n - 1 = 2ᵏ · q")
check("read-aloud says the math", server.spoken.speech("2^k * q") == "two to the power of k times q")

# ---- titles show math as math; redrawing in another look ----
import json  # noqa: E402

import recipes  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

canvas_img = Image.new("RGB", (900, 120), "black")
d_title = ImageDraw.Draw(canvas_img)
looks.title_text(d_title, (10, 10), "a^(q*2^j) mod n", 42, "cybercore", False, animation_tools.mono_font)
check("a title with a power that has no Unicode form (q) is still drawn (raised)",
      canvas_img.getbbox() is not None and rich_text.needs("a^(q*2^j)"))
check("Cybercore titles keep the case of the math (n stays n)",
      "upper()" not in Path(looks.__file__).read_text(encoding="utf-8").split("def title(")[1].split("def box(")[0])
server.change_settings(server.SettingsRequest(look="classic"))
made = agent.TOOL_MAP["draw_explainer"]("playfair", [], "")
recipe_file = recipes.recipe_path(made["saved_to"])
check("a picture the tutor draws keeps its recipe", recipe_file.exists()
      and json.loads(recipe_file.read_text())["tool"] == "draw_explainer")
old_picture = Path(made["saved_to"]).read_bytes()
server.change_settings(server.SettingsRequest(look="y2k"))
recipes.start()
for _ in range(120):
    if not recipes.state["running"]:
        break
    time.sleep(0.5)
check("redraw: the picture is drawn again in the new look (same file)",
      recipes.state["redrawn"] >= 1 and Path(made["saved_to"]).read_bytes() != old_picture)
check("the redraw status can be read by the page", server.redraw_status()["running"] is False)
server.change_settings(server.SettingsRequest(look="classic"))

# ---- background jobs: locked, and a zombie "working" job is forgotten ----
_now = time.time()
with server.jobs_lock:
    server.jobs["zombie"] = {"status": "working", "started": _now - server.STALE_WORKING - 60,
                             "message": "", "event": threading.Event()}
    server.jobs["recent"] = {"status": "working", "started": _now, "message": "", "event": threading.Event()}
server.new_job("cleanup check")
with server.jobs_lock:
    _ids = set(server.jobs)
check("a 'working' job older than STALE_WORKING is forgotten (its thread died), a recent one stays",
      "zombie" not in _ids and "recent" in _ids)
_jid = server.new_job()
server.finish_job(_jid, "done", result={"ok": True})
check("finish_job marks the job done with its result",
      server.jobs[_jid]["status"] == "done" and server.jobs[_jid]["result"] == {"ok": True})

print("\nproblems:", problems if problems else "none")
sys.exit(1 if problems else 0)
