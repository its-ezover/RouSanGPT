"""Checks of how the app teaches: the quick check that ends a chat explanation, pauses that
fall where a student needs them, a comparison before a hard new term, and no wrong number in
a video.

    python tests/test_teaching.py

No Gemini and no internet: the AI answers are fakes. Exit code 0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-teaching-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import agent  # noqa: E402
import lesson_plans  # noqa: E402
import plan_router  # noqa: E402
import teaching_style  # noqa: E402
import video_beats  # noqa: E402
import video_rules  # noqa: E402
import video_tools  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name)
    failed += 0 if ok else 1


# ---- pauses ----
pause = video_beats.thinking_pause
for sentence in ("DNS queries and replies travel over UDP, to port 53.", "The network has 2 routers and a switch.",
                 "This means the packet is dropped.", "udt send is called by rdt to push a packet across.",
                 "The router forwards the message.", "A subnet is like a street with its own name."):
    check(f"no pause: {sentence}", pause(sentence) == 0.0)
for sentence in ("HTTP is the protocol that moves pages between browsers and servers.",
                 "A subnet is a set of device interfaces with the same subnet part in their IP addresses.",
                 "An interface is the connection between a host or router and a physical link.",
                 "TTL stands for time to live."):
    check(f"a definition pauses: {sentence}", pause(sentence) == video_rules.PAUSE_TERM)
check("a question pauses", pause("Why does TCP need a third segment?") == video_rules.PAUSE_THINK)
check("maths still pauses", pause("2 to the power 9, minus 2, leaves 510.") == video_rules.PAUSE_MATH)
check("the operation AND still pauses", pause("1 AND 0 gives a 0 bit.") == video_rules.PAUSE_MATH)

# ---- the quick check: chat only, not while a quiz is open, not for a video ----
prompts = []


def ask(question, quiz=None):
    session = agent.Session(state={"quiz": quiz} if quiz else None)
    session._answer = lambda prompt, backend, slides=(): (prompts.append(prompt), ("Fine.", [], [], "local: fake"))[1]
    prompts.clear()
    session.ask(question, backend="local")
    return bool(prompts) and agent.QUICK_CHECK_NOTE in prompts[0]      # (no prompt: no AI was needed)


QUIZ = {"questions": [{"type": "multiple_choice", "question": "Which layer?", "packet_capture": "",
                       "options": ["A1", "B1", "C1", "D1"], "correct_answer": "A1", "explanation": "x"}], "answered": {}}
check("an explanation gets a quick check", ask("explain subnetting"))
check("a comparison question gets one too", ask("what is the difference between TCP and UDP?"))
check("not while a quiz question is open", not ask("explain subnetting", QUIZ))
check("not for a video request", not ask("make a video that explains subnetting"))
check("not for thanks", not ask("thanks a lot"))
check("the video prompts never have it", "check question" not in teaching_style.BEGINNER.lower())

# ---- a comparison before the hard term, all the way to the spoken sentences ----
asked = []
video_tools._ask_json = lambda prompt, schema, what, **k: asked.append(what)     # (must never be needed)
COMPARISONS = {"dns": "contacts on your phone", "ip_subnetting": "like a street", "rsa": "open padlock",
               "tcp_3_way_handshake": "like a phone call", "web_caching": "shop near your home"}
for name, words in COMPARISONS.items():
    plan = plan_router.concrete(lesson_plans.load(lesson_plans.PLANS_DIR / f"{name}.json"))
    board = lesson_plans.write_board(plan, plan.topic, "", "normal")
    board = board.model_copy(update={"lesson_plan": lesson_plans.remember(plan)})
    board = video_tools.add_beats(plan.topic, video_tools.built_step_by_step(board))
    said = [b.sentence for s in board.scenes for b in s.beats]
    check(f"{name}: its comparison is spoken once", sum(words in x for x in said) == 1)
    found = video_rules.check_video(board, plan, "", plan.topic)
    check(f"{name}: the video check accepts it", not [f for f in found if "analog" in f[1] or f[1] == "plan"])
    same, left = video_tools.without_wrong_numbers(board, plan, "", plan.topic)
    check(f"{name}: reviewed words are never changed", same.scenes == board.scenes and not left)
    if plan.scenes[0].points or plan.scenes[1].points:
        beat = next(b for s in board.scenes for b in s.beats if words in b.sentence)
        check(f"{name}: nothing is pointed at during the comparison", not beat.point_at)

check("a scripted video never asks an AI", not asked)

# ---- what a sentence points at, found without an AI ----
LINES = ["IP address: 32-bit identifier for host, router interface", "interface: connection",
         "IP addresses associated with each interface", "223.1.1.1",
         "223.1.1.1 = 11011111 00000001 00000001 00000001"]
real_lines = video_beats.slide_text_lines
video_beats.slide_text_lines = lambda s: [{"text": t, "box": [0, 0, 1, 1]} for t in LINES]
slide = video_tools.Scene.model_validate({**video_tools._BLANK_SCENE, "title": "IP", "diagram_type": "course_slide",
                                          "slide_file": "a.pdf", "slide_number": 1, "narration":
    "An IP address is a 32-bit identifier for a host or router interface. An interface is the connection between a "
    "host or router and a physical link. "
    "223.1.1.1 is 11011111 00000001 00000001 00000001 in binary."})
check("each sentence points at its own line", [b.point_at for b in video_tools._fixed_beats(slide, "normal")] ==
      ["line 1", "line 2", "line 5"])
video_beats.slide_text_lines = real_lines

# ---- the picture follows the voice: a step starts once, with its first sentence ----
for name in ("rsa", "tcp_3_way_handshake", "dns"):
    plan = plan_router.concrete(lesson_plans.load(lesson_plans.PLANS_DIR / f"{name}.json"))
    board = video_tools.built_step_by_step(lesson_plans.write_board(plan, plan.topic, "", "normal"))
    moving = [(s, video_tools._fixed_beats(s, "normal"), video_beats.scene_steps(s, "normal")["frames"])
              for s in board.scenes if s.diagram_type.startswith("anim_")]
    check(f"{name}: every animation is timed to its sentences", moving and all(video_beats.step_anchors(
        beats, [(b.sentence, 5.0 * i, 5.0 * i + 4) for i, b in enumerate(beats)],
        [0.6 + 1.6 * i for i in range(max(frames) + 1)], frames) for _, beats, frames in moving))
    first = video_tools._fixed_beats(board.scenes[0], "normal")
    check(f"{name}: the first bullet comes with the first sentence", [b.step for b in first].count(0) == 1
          and first[0].step == 0)

# ---- a step comes with the sentence about it, whatever the topic ----
def told(name, title):
    plan = plan_router.concrete(lesson_plans.load(lesson_plans.PLANS_DIR / f"{name}.json"))
    board = video_tools.built_step_by_step(lesson_plans.write_board(plan, plan.topic, "", "normal"))
    found = next(s for s in board.scenes if s.title == title)
    return found, {b.step: b.sentence for b in video_tools._fixed_beats(found, "normal") if b.step >= 0}


_, dns = told("dns", "What DNS does")
check("a bullet comes with its own sentence", "port 53" in dns[1] and "load distribution" in dns[2])
_, records = told("dns", "DNS records")
check("a list comes when it is said, not after it", "A, NS, CNAME and MX" in records[1])
steps = ["SYN is sent", "SYNACK is sent", "the ACK is sent"]
check("steps are never told backwards, and start with the first sentence", video_beats.steps_told(
    ["The ACK matters.", "The SYNACK comes.", "The SYN is first."], steps, [0, 1, 2])[0] == 0 and all(
    a <= b for p in [video_beats.steps_told(["The ACK matters.", "The SYNACK comes.", "The SYN is first."], steps, [0, 1, 2])]
    for a, b in zip(p, p[1:])))
check("words that say nothing: the steps are spread evenly", video_beats.steps_told(["Yes."] * 4, ["a b", "c d"],
                                                                                   [0, 0, 1, 1]) == [0, 0, 1, 1])
check("more steps than sentences still works", video_beats.steps_told(["One."], ["x", "y", "z"], [0]) == [0])
late = video_tools.Scene.model_validate({**video_tools._BLANK_SCENE, "title": "T", "diagram_type": "none",
    "bullets": ["One", "Two", "Three"], "narration": "First. Last.", "beats": [
        {"sentence": x, "step": s, "mood": "calm", "point_at": "", "on_word": "", "effect": ""}
        for x, s in (("First.", 0), ("Last.", 1))]})
drawn, _, _ = video_tools._slide_base(late, 1, 5, None, [("First.", 0.0, 4.0), ("Last.", 5.0, 9.0)], 9.0, True, None)
alone = video_tools.draw_slide("T", late.bullets, 1, 5, None, None, shown={0})[0]
check("a bullet no sentence starts waits for the one before it", drawn(3.0)[0].tobytes() == alone.tobytes()
      and drawn(8.0)[0].tobytes() != alone.tobytes())

# ---- the levels figure, and a message exchange whose labels never touch ----
import animation_tools  # noqa: E402
import visual_kit  # noqa: E402

tree, by_step = told("dns", "The DNS hierarchy")
check("the DNS levels are drawn as they are told", tree.explainer_kind == "hierarchy" and "root servers" in by_step[1]
      and "TLD server" in by_step[2] and "authoritative" in by_step[3].lower() and by_step[4].startswith("Besides the hierarchy"))
other = visual_kit.build("hierarchy", ["Tier 1: AT&T | NTT", "Regional: A < NTT | B < AT&T", "Access: you < B"])
check("it draws any levels", other["steps"] == 3 and "Regional" in other["result"] and "NTT" in other["step_texts"][0])
for wrong in (["Root"], ["A: x"], ["A: x", "B: y < z"], [f"L{k}: x" for k in range(9)]):
    try:
        visual_kit.build("hierarchy", wrong)
        check(f"levels that make no sense are refused: {wrong}", False)
    except ValueError as e:
        check(f"levels that make no sense are refused: {str(e)[:50]}", True)


def label_boxes(parties, messages, bare):
    """[(top of the label, its arrow's y)] of an exchange, from its own anchors when all is drawn."""
    kept = animation_tools._CAPTURE = []
    try:
        animation_tools.animate_message_exchange("t", parties, messages)
    finally:
        animation_tools._CAPTURE = None
    visual_kit._BARE[0] = bare
    try:
        return [(kept[0][3][f"message {k + 1}"](99)[1] + 2, kept[0][3][f"message {k + 1}"](99)[3] - 12)
                for k in range(len(messages))]
    finally:
        visual_kit._BARE[0] = False


for name, (_, _, parties, messages, _) in video_tools.SEQUENCES.items():
    for bare in (True, False):
        boxes = label_boxes(parties, messages, bare)
        check(f"{name}: no label touches the arrow above it ({'video' if bare else 'chat'})",
              all(top >= arrow - 1 for (_, arrow), (top, _) in zip(boxes, boxes[1:])) and boxes[-1][1] <= 690)

# ---- LM Studio runs on this computer: its answers are not sent out, and a retry keeps the question ----
sent = []


def studio(replies, question, **state):
    session, online = agent.Session(**state), []
    session._rewrite = lambda instruction: online.append(instruction)
    replies = iter(replies)

    def answer(prompt, backend, slides=()):
        sent.append(prompt)
        return next(replies), [], [], "LM Studio: fake"
    session._answer = answer
    sent.clear()
    session.ask(question, backend="lmstudio")
    return online


HARD = ("Notwithstanding aforementioned considerations, interconnection establishment necessitates synchronization of "
        "heterogeneous infrastructural participants throughout internetworking environments, consequently guaranteeing "
        "comprehensive acknowledgement characteristics. ") * 3
online = studio([HARD, HARD], "Animate the TCP three-way handshake")
check("a retry sends LM Studio the question again", len(sent) == 2 and "Animate the TCP" in sent[1])
check("an LM Studio answer is never sent to Gemini or Groq", not online)
check("nor a homework attempt", not studio(["Try the first step."], "this is my homework: how long does it take to send "
                                           "8000 bits at 1000 bps? i got 8 seconds"))

# ---- a scripted video needs no chat model at all ----
for text, wanted in (("make a video about DNS", ("DNS", "")), ("Make a video explaining how DNS works", ("DNS", "")),
                     ("can you make me a quick video about web caching please?", ("web caching", "quick")),
                     ("create a detailed video on RSA with p=7, q=13, e=5", ("RSA with p=7, q=13, e=5", "detailed")),
                     ("make a video about networks chapter 4", ("networks chapter 4", ""))):
    check(f"understood without an AI: {text}", agent.video_request(text) == wanted)
for text in ("make a video about DNS for pirates", "make a video about this", "make a video about DNS and then quiz me",
             "explain DNS", "don't make a video about DNS",
             "make a video about 5G phones", "why is the video about DNS so long?"):
    check(f"left to the AI: {text}", agent.video_request(text) is None)
video_tools.PREPARE_EARLY = False
session = agent.Session()
session._answer = lambda *a, **k: (_ for _ in ()).throw(AssertionError("the chat model was asked"))
asked = session.ask("make a video about web caching", backend="lmstudio")
check("a video about a course topic is a lesson that plays at once", asked["lesson"]["topic"] == "web_caching" and "Play the lesson" in asked["reply"])
made = session.ask("make a detailed video about web caching", backend="lmstudio")
check("its plan card is shown", [p["video_title"] for p in made["plans"]] == ["Web caching"] and "Make video" in made["reply"])
check("and the plan can be made", video_tools.load_draft(made["plans"][0]["draft_id"]) is not None)
check("the chat remembers it", session.transcript[-1]["text"] == made["reply"] and session.made[-1]["tool"] == "video_plan")
bad = agent.Session()
bad._answer = session._answer
check("numbers that cannot work are explained, with no plan", (r := bad.ask("make a video about RSA with p=4, q=13, e=5",
      backend="lmstudio")) and not r["plans"] and "numbers" in r["reply"])

# ---- a wrong number never reaches a video ----
BLANK = dict(video_tools._BLANK_SCENE)


def beat(sentence, step=-1):
    return video_tools.Beat(sentence=sentence, step=step, mood="calm", point_at="", on_word="", effect="")


def scene(title, bullets, beats):
    return video_tools.Scene.model_validate({**BLANK, "title": title, "bullets": bullets, "diagram_type": "none",
                                             "narration": " ".join(b.sentence for b in beats),
                                             "beats": [b.model_dump() for b in beats]})


REQUEST = "the page takes 3208 milliseconds"
good = beat("The page takes 3208 milliseconds.")
board = video_tools.Storyboard(video_title="Download time", scenes=[scene("Times", [], [good]), scene(
    "Summary", ["Serial downloads add up"], [beat("Serial downloads take 3000 milliseconds.", 0), good,
                                              beat("That is 3000 milliseconds in all.")])],
    predict_question="How long does it take?", predict_answer="It takes 3000 milliseconds.", predict_before=2)
fixed, left = video_tools.without_wrong_numbers(board, None, REQUEST, "download time")
said = " ".join(b.sentence for s in fixed.scenes for b in s.beats)
check("the wrong number is gone", "3000" not in said and "3000" not in fixed.scenes[1].narration and not left)
check("the right number stays", said.count("3208") == 2)
check("the step keeps a sentence", [b.step for b in fixed.scenes[1].beats][0] == 0)
check("a Predict card with a wrong number is left out", fixed.predict_question == "" and fixed.predict_before == 0)
check("the voice text matches the sentences", all(s.narration == " ".join(b.sentence for b in s.beats)
                                                  for s in fixed.scenes))
sums = video_tools.Storyboard(video_title="Hosts", scenes=[scene("Hosts", [], [
    beat("With 9 host bits there are 2 to the power 9, which is 512 addresses."), beat("Minus 2, that leaves 510 hosts."),
    beat("That makes 777 hosts.")])])
kept = " ".join(b.sentence for b in video_tools.without_wrong_numbers(sums, None, "", "hosts")[0].scenes[0].beats)
check("arithmetic that works out is kept", "512" in kept and "510" in kept)
check("arithmetic that does not is left out", "777" not in kept)
only = video_tools.Storyboard(video_title="Download time", scenes=[scene("Times", [], [beat("It takes 3000 ms.")])])
check("a scene that cannot be repaired is reported", video_tools.without_wrong_numbers(only, None, REQUEST)[1] == ["3000"])
rendered = []
video_tools._render = lambda *a, **k: rendered.append(1) or {}
result = video_tools._make_from_board("download time", only, prepared=only)
check("and no video is made of it", "3000" in result.get("error", "") and not rendered)

# ---- the course's own exercises: ideas and hints, never a video that solves them ----
import json  # noqa: E402
import threading  # noqa: E402

import course_map  # noqa: E402
import diagram_tools  # noqa: E402
import recipes  # noqa: E402
import slide_lines  # noqa: E402

asked_ai = []
real_material, plan_router.material = plan_router.material, lambda *a, **k: asked_ai.append(1) or ("", [])
exercises = [t for t in course_map.topics() if plan_router.exercise(t)]
check("the course has exercises with an answer key", len(exercises) >= 8)
for t in exercises:
    answer = plan_router.route(t["title"], "make a video about " + t["title"])
    check(f"no video solves: {t['title']}", "own exercises" in answer.get("message", "") and "plan" not in answer)
check("and none is drafted", plan_router.auto_plan(exercises[0], exercises[0]["title"]) is None and not asked_ai)
plan_router.material = real_material
direct = agent.Session()
direct._answer = session._answer
said = direct.ask("make a video about the web page download time problem", backend="lmstudio")
check("the chat says so without an AI", "own exercises" in said["reply"] and not said["plans"])
check("a normal topic still has its video", "plan" in plan_router.route("DNS", "make a video about DNS"))
check("a whole chapter still has its video", "plan" in plan_router.route("networks chapter 4"))
check("drafted plans are kept with the data, not the program", lesson_plans.AUTO_DIR.parent.resolve() == Path(DATA).resolve())

# ---- every picture its own file, every answer its own files ----
draw = recipes.remember(diagram_tools.draw_sequence_diagram)            # (as the chat calls it)
first = draw("one", ["A", "B"], ["A -> B: hi"], "same_name")["saved_to"]
before = Path(first).read_bytes()
second = draw("two", ["A", "B"], ["B -> A: no"], "same_name")["saved_to"]
check("a second picture does not replace the first", first != second and Path(first).read_bytes() == before)
kept = json.loads(recipes.recipe_path(second).read_text(encoding="utf-8"))["args"]["name"]
check("its recipe redraws it under its own name", kept == Path(second).stem)
with recipes.redrawing():
    check("a redraw keeps the name", recipes.file_name("diagrams", "same_name", ".png") == "same_name")
names, meet = [], threading.Barrier(6)
threads = [threading.Thread(target=lambda: (names.append(recipes.file_name("diagrams", "at_once", ".png")), meet.wait()))
           for _ in range(6)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
check("chats drawing at the same time get different names", len(set(names)) == 6)
with recipes.working() as mine:
    check("an answer made alone takes its new files", mine.alone)
    with recipes.working() as other:
        check("two at once each take only their own", not mine.alone and not other.alone)
with recipes.working() as later:
    check("the next one is alone again", later.alone)


# ---- a wrapped bullet is one line, a list is not ----
def row(text, left, top, size=20.0, tall=20, wide=10):
    return [(c, (left + i * wide, top, left + (i + 1) * wide - 1, top + tall), size) for i, c in enumerate(text)]


def read(*rows):
    return [t for t, _, _ in slide_lines._rows([c for r in rows for c in r])]


check("a last row without tall letters stays in its bullet", read(
    row("Goal: don't send object if", 10, 10), row("cache has up-to-date", 10, 34), row("cached version", 10, 58, tall=15))
    == ["Goal: don't send object if cache has up-to-date cached version"])
check("a row that had room for the next word ends its line", len(read(
    row("Boot Reply", 10, 10), row("Hardware address length: 6", 10, 34))) == 2)
check("numbered items stay apart", len(read(row("1. address of first-hop router", 10, 10),
                                            row("2. name and address of server", 10, 34))) == 2)
check("stacked labels stay apart", read(row("application", 10, 10), row("transport", 10, 34), row("network", 10, 58))
      == ["application", "transport", "network"])
check("text of another size stays apart", len(read(row("a title that is long", 10, 10, 20.0),
                                                   row("small text under it", 10, 34, 14.0))) == 2)

with recipes.working():
    twice = [draw("three", ["A", "B"], ["A -> B: once"], "asked_again")["saved_to"] for _ in range(2)]
    other = draw("three", ["A", "B"], ["B -> A: other"], "asked_again")["saved_to"]
check("the same drawing asked for twice in one answer is one picture", twice[0] == twice[1])
check("another drawing in the same answer is its own", other != twice[0] and Path(other).exists())

# ---- RSA with big numbers: right, and never thousands of digits read aloud ----
for e in (3533, 5003, 65537):
    p, q = (101, 113) if e == 3533 else (1009, 1013) if e == 5003 else (10007, 10009)
    big = plan_router.route("RSA", f"make a video about RSA with p={p}, q={q}, e={e}")
    said = " ".join(s.narration for s in big["plan"].scenes) if "plan" in big else ""
    check(f"RSA with e = {e} is explained", f"remainder of {pow(9, e, p * q)}" in said)
    check(f"and no endless number is said (e = {e})", said and max(map(len, __import__("re").findall(r"\d+", said))) <= 20)
check("a small power is still said", "is 729." in " ".join(s.narration for s in plan_router.route("RSA")["plan"].scenes))

# ---- a video teaches what was asked, and works its steps out ----
import notebook  # noqa: E402
asked = plan_router.route("Extended Euclidean algorithm and modular inverses, Finite fields of the form GF(2^n) and AES "
                          "SubBytes and the S-box", "make a video explainnig how SubBytes (Mathematical) works")
check("a video is about what the student asked, not what the AI added", asked["plan"].topic == "AES SubBytes and the S-box")
check("and the message needs no AI", agent.video_request("make a video explainnig how SubBytes (Mathematical) works")
      is not None)
check("topics asked for together still come together",
      len(plan_router.route("DHCP and NAT", "make a video about DHCP and NAT")["series"].get("topics", [])) == 2)
together = next(r for pair in ("UDP and DNS", "cookies and web caching", "Caesar cipher and Vigenere cipher",
                               "DHCP and NAT") if not (r := plan_router.route(pair, "make a video about " + pair))
                ["series"].get("parts"))
check("a video of topics asked together starts by saying its parts",
      together["plan"].scenes[0].title == "What this video covers"
      and together["plan"].scenes[0].narration.startswith("This video has 2 parts"))
check("the notebook writes no false line", not notebook.lines_of("So the inverse of 550 modulo 1759 is 355 mod 1759.")
      and notebook.is_true("550 × 355 = 195250") and not notebook.is_true("550 mod 1759 = 355"))
check("the notebook writes no formula as a calculation", notebook.calculations([beat("x^4 + x^3 + x + 1 is 00011011.")]) == [])
check("the notebook raises powers", "9³" in "".join(t for _, t in notebook._rows(["9^3 = 729"])))
sub = plan_router.concrete(lesson_plans.load(lesson_plans.DRAFTS_DIR / "aes_subbytes.json")
                           if hasattr(lesson_plans, "load") else plan_router.plan_of(course_map.by_id("aes_subbytes"))[0])
inverse_scene = next(s for s in video_tools.built_step_by_step(lesson_plans.write_board(sub, sub.topic, "", "detailed")).scenes
                     if s.explainer_kind == "gf2n_inverse")
told = video_tools._fixed_beats(inverse_scene, "detailed")
check("Detailed: every row of a working is said, with the figure's numbers",
      sum(b.sentence.startswith("Divide") for b in told) >= 3 and told[-1].sentence.endswith("8A."))
check("Normal: the plan's own words only", len(video_tools._fixed_beats(inverse_scene, "normal")) < len(told))
check("captions show powers raised", video_tools.clean_caption("x^7 + x^4") == "x⁷ + x⁴")
check("a long title ends with ...", video_tools.title_lines("Extended Euclidean algorithm and modular inverses, "
                                                              "Finite fields and AES SubBytes", 30)[-1].endswith("..."))

sys.exit(1 if failed else 0)
