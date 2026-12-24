"""Checks of reading graphs from slides, false claims, and choosing tools.

    python tests/test_graphs_and_tools.py

No internet; the slides are made here, on an empty, temporary data folder.
"""
import atexit
import inspect
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-graphs-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent  # noqa: E402
import graph_check as gc  # noqa: E402
import ingest_lib  # noqa: E402
import knowledge  # noqa: E402
import reply_check as rc  # noqa: E402
import slide_graph  # noqa: E402
import slide_images  # noqa: E402
import tool_choice as tc  # noqa: E402
from google.genai import types  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.enum.shapes import MSO_CONNECTOR  # noqa: E402
from pptx.util import Emu  # noqa: E402

problems = []


def check(what, got, want=True):
    print(("PASS  " if got == want else "FAIL  ") + what + ("" if got == want else f"\n      got {got!r}, want {want!r}"))
    if got != want:
        problems.append(what)


U = 10000                                        # one step of the drawings below
PLACES = {"u": (0, 100), "v": (100, 0), "w": (200, 0), "x": (100, 200), "y": (200, 200), "z": (300, 100)}
LINKS = {"u-v": 7, "u-x": 1, "v-w": 3, "v-x": 2, "w-y": 4, "w-z": 5, "x-y": 6, "y-z": 9}


def text(shapes, word, x, y):
    shapes.add_textbox(Emu(int((x - 10) * U)), Emu(int((y - 10) * U)), Emu(20 * U), Emu(20 * U)).text_frame.text = word


def draw(slide, places=PLACES, links=LINKS, costs=None, curve=None, icons=True, nested=True):
    """A figure like those of the lectures: icons with small lines, links that stop
    before the nodes, and costs beside the middle of the links."""
    group = slide.shapes.add_group_shape()
    for name, (x, y) in places.items():
        target = group.shapes.add_group_shape().shapes if nested else group.shapes
        text(target, name, x, y)
        if icons:
            for dx in (-12, 12):
                target.add_connector(MSO_CONNECTOR.STRAIGHT, *(Emu(int(v * U)) for v in (x + dx, y - 3, x + dx, y + 3)))
    for link, cost in links.items():
        (ax, ay), (bx, by) = (places[n] for n in link.split("-"))
        p, q = (ax + (bx - ax) * .15, ay + (by - ay) * .15), (ax + (bx - ax) * .85, ay + (by - ay) * .85)
        size = ((bx - ax) ** 2 + (by - ay) ** 2) ** .5
        nx, ny = -(by - ay) / size, (bx - ax) / size
        bend = 60 if link == curve else 0
        if bend:
            path = group.shapes.build_freeform(int(p[0] * U), int(p[1] * U))
            path.add_line_segments([(int(((p[0] + q[0]) / 2 + nx * bend) * U), int(((p[1] + q[1]) / 2 + ny * bend) * U)),
                                    (int(q[0] * U), int(q[1] * U))], close=False)
            path.convert_to_shape()
        else:
            group.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, *(Emu(int(v * U)) for v in (*p, *q)))
        for k, c in enumerate(cost if isinstance(cost, tuple) else (cost,)):
            away = bend + 11 + 18 * k
            text(group.shapes, str(c), (ax + bx) / 2 + nx * away, (ay + by) / 2 + ny * away)
    return group


def blank():
    d = Presentation()
    return d, d.slides.add_slide(d.slide_layouts[6])


def want(links=LINKS):
    return sorted(f"{'-'.join(sorted(k.split('-')))}:{v}" for k, v in links.items())


def read(**how):
    return slide_graph.read_group(draw(blank()[1], **how))


# ---- 1. reading the graph ----
check("graph: straight lines, icons and nested groups", read()[0], want())
check("graph: also without groups and icons", read(icons=False, nested=False)[0], want())
check("graph: a bent line", read(curve="v-w")[0], want())
check("graph: a line drawn from right to left (flipped)",
      read(links={("-".join(reversed(k.split("-")))): v for k, v in LINKS.items()})[0], want())
group = draw(blank()[1])
group.left, group.top, group.width, group.height = Emu(999), Emu(5555), group.width * 2, group.height * 2
check("graph: a moved and stretched group", slide_graph.read_group(group)[0], want())
xfrm = group._element.grpSpPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}xfrm")
xfrm.set("rot", "5400000")
xfrm.set("flipH", "1")
check("graph: a turned and flipped group", slide_graph.read_group(group)[0], want())
random.seed(5)
read_right = read_wrong = 0
for _ in range(60):
    places = {n: (x + random.uniform(-18, 18), y + random.uniform(-18, 18)) for n, (x, y) in PLACES.items()}
    links = {k: random.randint(1, 60) for k in LINKS}
    found = read(places=places, links=links)[0]
    read_right += found == want(links)
    read_wrong += found is not None and found != want(links)
check("graph: 60 random graphs: never a wrong one", read_wrong, 0)
check(f"graph: and most of them are read ({read_right} of 60)", read_right >= 45)

# ---- when it must not answer ----
for what, how in [
    ("two costs on one link (an old and a new one)", {"links": {**LINKS, "u-v": (7, 1)}}),
    ("a node without links", {"places": {**PLACES, "q": (500, 100)}}),
    ("two nodes are not enough", {"places": {"a": (0, 0), "b": (100, 0)}, "links": {"a-b": 1}}),
]:
    check(f"no answer: {what}", read(**how)[0], None)
group = draw(blank()[1])
group.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Emu(150 * U), Emu(60 * U), Emu(260 * U), Emu(150 * U))
check("no answer: a line that ends between nodes", slide_graph.read_group(group)[0], None)
group = draw(blank()[1])
text(group.shapes, "u", 400, 100)
check("no answer: two nodes with one name", slide_graph.read_group(group)[0], None)
SQUARE = {"a": (0, 0), "b": (100, 0), "c": (0, 40), "d": (100, 40)}
check("graph: costs near two lines, but only one way fits",
      slide_graph.read_group(draw(blank()[1], places=SQUARE, links={"a-b": 1, "c-d": 2, "a-c": 3, "b-d": 4}))[0],
      ["a-b:1", "a-c:3", "b-d:4", "c-d:2"])
group = draw(blank()[1], places=SQUARE, links={"a-b": (), "c-d": (), "a-c": 3, "b-d": 4})
text(group.shapes, "1", 40, 20)
text(group.shapes, "2", 60, 20)
check("no answer: two costs in the middle between two lines", slide_graph.read_group(group)[0], None)

# ---- 2. using it ----
d, slide = blank()
draw(slide)
draw(d.slides.add_slide(d.slide_layouts[6]), links={**LINKS, "u-v": (7, 1)})
third = d.slides.add_slide(d.slide_layouts[6])
draw(third)
draw(third)
fourth = d.slides.add_slide(d.slide_layouts[6])
draw(fourth)
for k, entry in enumerate(("7,u", "1,u", "99,x", "50,w", "60,v")):
    text(fourth.shapes, entry, 400, 20 * k)
slide_images.MATERIALS.mkdir(exist_ok=True)
DECK = "Chapter_5_g.pptx"
for name in (DECK, "Chapter_6_g.pptx"):
    d.save(slide_images.MATERIALS / name)
    ingest_lib.add_file(slide_images.MATERIALS / name)
knowledge.refresh_sources()
check("slide: a clear graph is read", gc.read_links(DECK, 1), want())
check("slide: unclear, two graphs, or not like the slide's table: none",
      [gc.read_links(DECK, n) for n in (2, 3, 4, 99)], [None] * 4)
check("slide: no file, no graph", gc.read_links("nothing.pptx", 1), None)
made = []


def animate_dijkstra(edges: list[str], source: str, name: str = "x") -> dict:
    made.append((sorted(edges), source))
    return {"saved_to": "animations/x.mp4"}


def draw_explainer(kind: str, inputs: list[str], name: str = "") -> dict:
    made.append((sorted(inputs[1:]), inputs[0]))
    return {"saved_to": "diagrams/x.png"}


tool, table = gc.checked(animate_dijkstra), gc.checked(draw_explainer)
gc.expect([(DECK, 1)])
swapped = [e.replace("u-v:7", "u-v:1").replace("u-x:1", "u-x:7") for e in want()]
for what, call in [
    ("a missing link", lambda: tool(want()[:-1], "u")), ("swapped costs without a table", lambda: tool(swapped, "u")),
    ("links that cannot be read", lambda: tool(["oops"], "u")), ("the right links", lambda: tool(want(), "u")),
    ("a source that is not there", lambda: tool(want()[:-1], "q")),
    ("[] (another example)", lambda: table("dijkstra_table", [])),
]:
    made.clear()
    result = call()
    check(f"tools: {what}: the exact graph is drawn", (made, "error" in result), ([(want(), "u")], False))
made.clear()
tool(want()[:-1], "Z")
check("tools: another source is kept", made, [(want(), "z")])
made.clear()
tool(["A-B:1", "B-C:2"], "A")
check("tools: the student's own graph is not touched", made, [(["A-B:1", "B-C:2"], "A")])
gc.expect([])


def session_with(answers, calls=()):
    """A chat whose AI gives these answers in turn. calls: what it does before each."""
    chat = agent.Session()
    chat.prompts, chat.subjects = [], []

    def ask(prompt, slides=()):
        k = len(chat.prompts)
        chat.prompts.append(prompt)
        chat.subjects.append(chat.subject)
        if k < len(calls) and calls[k]:
            calls[k]()
        return answers[min(k, len(answers) - 1)], [], [], "gemini-test"
    chat._ask_gemini, chat._rewrite = ask, lambda instruction: None
    return chat


chat = session_with(["ok"])
chat.ask("explain chapter 5 slide 1", backend="gemini")
check("prompt: the AI gets the exact links", "These links are exact: use them, not the picture: " + ", ".join(want())
      in chat.prompts[0])
chat.ask("change the u-v link to 10 and show the costs", backend="gemini")
check("prompt: also when the student changes the graph", ", ".join(want()) in chat.prompts[1])
check("prompt: a whole slide is explained", agent.SLIDE_NOTE in chat.prompts[0])
made.clear()
chat = session_with(["ok"], [lambda: tool([e.replace("u-v:7", "u-v:10") for e in want()], "u")])
chat.transcript = [{"role": "user", "text": "explain chapter 5 slide 1"}, {"role": "model", "text": "done"}]
chat.ask("change the u-v link to 10 and show the costs", backend="gemini")
check("tools: a graph that the student changed stays changed", "u-v:10" in made[0][0])

# ---- 3. claims ----
LIVE = ("🎬 📡 Here is the animation for Dijkstra's algorithm based on Chapter 5 Slide 13!\n\n"
        "In this animation, you will see each step. Dijkstra picks the nearest node first.\n\n"
        "| Step | N' |\n|---|---|\n| 0 | u |\n\n- Watch the video below to see the tree.\n"
        "Would you like an animation of another graph?")
new = rc.without_claims(LIVE, "english")
check("claims: the live mistake: the sentence is gone, and the note is first",
      ("Here is the animation" in new, "In this animation" in new, "Watch the video" in new,
       new.startswith(rc.NOTHING_MADE["english"])), (False, False, False, True))
check("claims: the explanation, the table and the offer stay",
      all(t in new for t in ("Dijkstra picks the nearest node first.", "| 0 | u |", "Would you like an animation")))
for sentence, claim in [
    ("The animation for slide 13 is ready!", True), ("Your video has been created.", True),
    ("I've made a diagram of the network.", True), ("الفيديو صار جاهز قدامك!", True), ("عملتلك أنيميشن للشبكة", True),
    ("I could not make the animation.", False), ("The animation could not be created.", False),
    ("I can create an animation for you.", False), ("The animation I made earlier shows this.", False),
    ("The diagram on slide 3 shows two hosts.", False), ("Here is the video link: https://example.com/v", False),
    ("بدك أعملك أنيميشن؟", False), ("I have created a table of the steps.", False),
]:
    check(f"claims: {claim}: {sentence!r}", rc.false_claim(sentence), claim)
check("claims: only a claim leaves only the note", rc.without_claims("Here is the animation!", "english"),
      rc.NOTHING_MADE["english"])
check("claims: code is not changed", "Here is the video" in rc.without_claims("```\nHere is the video\n```", "english"))
chat = session_with(["Here is the animation of a switch! A switch learns addresses."])
check("claims: the chat's memory does not have the claim either",
      ("Here is the animation" in chat.ask("how does a switch learn?", backend="gemini")["reply"],
       "Here is the animation" in str(chat.transcript)), (False, False))

FAKE = ("شرح الخطوات.\n\nشوف الرسمة اللي رح تطلع قدامك\n```json\n{\"name\": \"tcp\", \"participants\": [\"A\", \"B\"],\n"
        "\"messages\": [\"A -> B: SYN\"]}\n```\nنهاية الشرح.")
cleaned = rc.without_claims(FAKE, "arabic")
check("fake call: the live mistake is noticed, and its code and claim are removed",
      (rc.false_claim(FAKE), "participants" in cleaned, "شوف الرسمة" in cleaned,
       "شرح الخطوات." in cleaned and "نهاية الشرح." in cleaned), (True, False, False, True))
for code in ("```json\n{\"src\": \"10.0.0.1\"}\n```", "```\nClient -> Server: SYN\n```", "```python\nprint(edges)\n```"):
    check(f"fake call: other code stays: {code[:26]!r}", (rc.fake_call(code), rc._FAKE_CALL.sub("", code)), (False, code))
chat = session_with([FAKE, "هاي الرسمة موجودة هسا."])
chat.ask("شو يعني TCP handshake؟", backend="gemini")
check("fake call: the AI is asked once more to really call the tool",
      (len(chat.prompts), "draw_sequence_diagram" in chat.prompts[1]), (2, True))
chat = session_with([FAKE, FAKE])
real_new_media, agent.new_media_files = agent.new_media_files, lambda since: ["diagrams/tcp.png"]
reply = chat.ask("شو يعني TCP handshake؟", backend="gemini")["reply"]
agent.new_media_files = real_new_media
check("fake call: with a real drawing the code is removed too, and the rest stays",
      ("participants" in reply, "شوف الرسمة" in reply, rc.NOTHING_MADE["arabic"] in reply), (False, True, False))
chat = session_with([FAKE, FAKE])
reply = chat.ask("شو يعني TCP handshake؟", backend="gemini")["reply"]
check("fake call: without a drawing the note is first and the code is gone",
      (reply.startswith(rc.NOTHING_MADE["arabic"]), "participants" in reply), (True, False))
check("letters: the live mistake, a Japanese word", rc.stray_letters("ابعت رسالة للـサーバー") != [])
check("letters: a Persian letter", rc.stray_letters("هاد الگوريزم"), ["گ"])
for fine in ("هاي الرسالة اسمها SYN 📡 → ✅ ∞ α β", "The cost is 5 → 4 • x² ≤ 3", "أهلاً! إذا بدّك، هاي آخر خطوة؟ ١٢٣"):
    check(f"letters: nothing strange in {fine[:20]!r}", rc.stray_letters(fine), [])
check("letters: what the student wrote is fine", rc.stray_letters("サ means sa", "what is サ?"), [])
chat = session_with(["ابعت رسالة SYN رقمها 5 للـサーバー عشان يبدأ الاتصال"])
chat._rewrite = lambda instruction: "ابعت رسالة SYN رقمها 5 للـ server عشان يبدأ الاتصال"
check("letters: the answer is corrected",
      "サ" in chat.ask("شو يعني TCP handshake؟", backend="gemini")["reply"], False)

# ---- 4. tools ----
for texts, subject in [
    (["what is the difference between TCP and UDP?"], "networks"), (["animate chapter 5 slide 13"], "networks"),
    (["split 10.0.0.0/24 into 4 subnets"], "networks"), (["what is 7^100 mod 13?"], "crypto"),
    (["encrypt NETWORK with caesar shift 3"], "crypto"), (["شفرلي NETWORK بمفتاح قيصر 3"], "crypto"),
    (["find the inverse of 17 in Z43"], "crypto"), (["multiply x^3+1 and x+1 in GF(2^8)"], "crypto"),
    (["why?", "encrypt HELLO with the hill cipher"], "crypto"), (["why?", "what is ARP?"], "networks"),
    (["how does TLS encrypt TCP segments?"], "both"), (["help"], "both"), (["sqrt of 16 plus 4"], "both"),
]:
    check(f"subject: {texts} is {subject}", tc.subject(texts), subject)
names = {s: {f.__name__ for f in c.tools} for s, c in agent.SUBJECT_CONFIGS.items()}
everything = {f.__name__ for f in agent.CONFIG.tools}
check("tools: together the two subjects have every tool", names["networks"] | names["crypto"],
      everything | {"more_tools_needed"})
check("tools: both always have search, calculator, quizzes, drawing and a way to ask for more",
      all({"search_course_materials", "calculator", "create_quiz", "draw_explainer", "animate_explainer",
           "draw_topology", "more_tools_needed"} <= n for n in names.values()))


def size(tools):
    return sum(len(types.FunctionDeclaration.from_callable_with_api_option(
        callable=f, api_option="GEMINI_API").model_dump_json(exclude_none=True)) for f in tools)


sizes = {"all": size(agent.CONFIG.tools), **{s: size(c.tools) for s, c in agent.SUBJECT_CONFIGS.items()}}
print("      sizes in characters:", sizes)
check("tools: each subject sends far fewer characters", all(sizes[s] < 0.75 * sizes["all"] for s in names))
for subject, other in (("networks", "'caesar'"), ("crypto", "'dijkstra_table'")):
    f = next(f for f in agent.SUBJECT_CONFIGS[subject].tools if f.__name__ == "draw_explainer")
    check(f"tools: draw_explainer for {subject} has its own kinds only, and the same inputs",
          (other in f.__doc__, list(inspect.signature(f).parameters)), (False, ["kind", "inputs", "name"]))

# a wrong choice of tools
chat = session_with(["", "The result is 9."], [lambda: tc.more_tools_needed("modular power")])
answer = chat.ask("what is the subnet mask of 10.0.0.0/8?", backend="gemini")
check("tools: when one is missing, the question is asked again with all of them",
      (answer["reply"].split("\n")[0], chat.subjects), ("The result is 9.", ["networks", "both"]))
check("tools: under a question about a subnet, the app shows the exact steps", "The mask is 255.0.0.0" in answer["reply"])
chat = session_with(["ok"])
chat.ask("what is the subnet mask of 10.0.0.0/8?", backend="gemini")
check("tools: normally it is asked once", len(chat.prompts), 1)

# ---- 5. a tool that must be called ----
for question, before, tool_name in [
    ("animate chapter 5 slide 13", "", "animate_dijkstra"), ("now animate it from z", "", "animate_dijkstra"),
    ("draw the TCP handshake", "", "draw_sequence_diagram"), ("ارسملي شبكة", "", "draw_topology"),
    ("encrypt NETWORK with caesar shift 3", "", "caesar_cipher"), ("شفرلي NETWORK بمفتاح قيصر 3", "", "caesar_cipher"),
    ("شفرلي NETWORK بمفتاح 3", "شو هو تشفير قيصر", "caesar_cipher"),
    ("طيب و 5؟", "شو هو تشفير قيصر شفرلي NETWORK بمفتاح 3", "caesar_cipher"),
    ("now with shift 5", "encrypt NETWORK with caesar shift 3", "caesar_cipher"),
    ("calculate the CRC for data 101110 with generator 1001", "", "crc_calculate"),
]:
    check(f"needed: {question!r} needs {tool_name}", tool_name in tc.needed(question, before))
for question, before in [
    ("what is the caesar cipher?", ""), ("شو هو تشفير قيصر", ""), ("why?", "encrypt NETWORK with caesar shift 3"),
    ("how do I draw a good topology?", ""), ("what does the animation show?", "animate chapter 5 slide 13"),
    ("explain CRC", ""), ("what is 5?", "what is TCP"), ("5", "quiz me on DHCP"), ("is caesar with 26 keys safe?", ""),
]:
    check(f"needed: {question!r} needs none", tc.needed(question, before), set())
caesar = {f.__name__: f for f in agent.BASE_TOOLS}["caesar_cipher"]
first_input = list(inspect.signature(caesar).parameters)
calls = [None, lambda: caesar(**dict(zip(first_input, ["NETWORK", 3, "encrypt"])))]
chat = session_with(["Let us use the tool.", "QHWZRUN"], calls)
answer = chat.ask("شفرلي NETWORK بمفتاح قيصر 3", language="english", backend="gemini")
check("needed: the live mistake: no tool, so it is asked once more",
      (answer["reply"], len(chat.prompts), "caesar_cipher" in chat.prompts[1], "caesar_cipher" in answer["tools"]),
      ("QHWZRUN", 2, True, True))
chat = session_with(["Cats are nice animals.", "Cats are nice animals."])
chat.ask("draw a cat", backend="gemini")
check("needed: only once, also when there is still no tool", len(chat.prompts), 2)
chat = session_with(["ok"])
chat._answer = lambda prompt, backend, slides=(): chat.prompts.append(prompt) or ("ok", [], [], "local: test")
chat.ask("draw the TCP handshake", backend="local")
check("needed: the local model gets the question again too", "Student message: draw the TCP handshake" in chat.prompts[1])

for answer, asks in [
    ("This slide is blank, so there is nothing to animate.", 1), ("Which graph do you mean?", 1),
    ("Please give me the links of your graph.", 1), ("هاد السلايد فاضي، ما في إشي أعمله", 1),
    ("I cannot animate this: the slide has no diagram.", 1), ("Dijkstra picks the nearest node.", 2),
    ("Here is the animation! The graph is not empty.", 2),
]:
    chat = session_with([answer])
    chat.ask("animate my idea", backend="gemini")
    check(f"needed: {answer!r} is asked {asks} time(s)", len(chat.prompts), asks)

# ---- blank slides ----
d = Presentation()
for layout in (6, 6, 6, 6, 5, 6):
    d.slides.add_slide(d.slide_layouts[layout])
text(d.slides[0].shapes, "words", 10, 10)
text(d.slides[2].shapes, " ", 10, 10)
d.slides[3].shapes.add_shape(1, 0, 0, 999999, 999999)
d.slides[5].notes_slide.notes_text_frame.text = "what the teacher says"
for name in ("Chapter_8_b.pptx", "Chapter_9_b.pptx"):
    d.save(slide_images.MATERIALS / name)
    ingest_lib.add_file(slide_images.MATERIALS / name)
knowledge.refresh_sources()
check("blank: nothing, or an empty box (not words, a shape or the teacher's notes)",
      [slide_images.is_blank("Chapter_8_b.pptx", n) for n in range(1, 8)], [False, True, True, False, True, False, False])
check("blank: a file that is not there", slide_images.is_blank("nothing.pptx", 1), False)
chat = session_with(["never used"])
answer = chat.ask("animate chapter 8 slide 2", backend="gemini")
check("blank: the live mistake: the app says so, nothing is made, and the AI is not asked",
      ("is blank" in answer["reply"], answer["media"], chat.prompts), (True, [], []))
check("blank: 'next slide' after it still works",
      agent.followups.link(["animate chapter 8 slide 2"], "ok the next one")[-1].slides, (8, [3]))

check("latex: the retest mistake, without $", rc.clean("the inverse of 7 \\pmod{26}, x with (7 * x) \\equiv 1 \\pmod{26}"),
      "the inverse of 7 (mod 26), x with (7 * x) = 1 (mod 26)")
check("latex: the new-questions mistake, a comparison", rc.clean("window size N ($N > 1$)"), "window size N (N > 1)")
check("latex: the second new-questions mistakes",
      rc.clean("1. **Bandwidth (R)**: 20 \\text{ Mbps} = 20 * 10^6 \\text{ bps}\n$\\text{BDP} = R * d_{\\text{prop}}$ and "
               "$\\frac{L}{R} \\approx 1$"),
      "1. **Bandwidth (R)**: 20  Mbps = 20 * 10^6  bps\nBDP = R * d_prop and (L)/(R) ~ 1")
check("latex: the tutor is told the course's units", "1 MB = 1,000,000 bytes" in agent.TUTOR_PERSONALITY)
check("slide: the heading names the asked slide",
      rc.right_slide("🔍 **Chapter 4 Slide 22: Longest Prefix Matching**\nSee also slide 22 and slide 30.", [21]),
      "🔍 **Chapter 4 Slide 21: Longest Prefix Matching**\nSee also slide 22 and slide 30.")
check("slide: a right heading, or several slides, stay", (rc.right_slide("Slide 21: LPM", [21]),
      rc.right_slide("Slides 21 and 22", [21, 22]), rc.right_slide("one line", [3])), ("Slide 21: LPM", "Slides 21 and 22", "one line"))
check("latex: code is left alone", rc.clean("```\nprint('\\equiv')\n```"), "```\nprint('\\equiv')\n```")


class Empty:
    def __init__(self, texts):
        self.texts = texts

    def send_message(self, prompt):
        text = self.texts.pop(0)
        return type("R", (), {"text": text, "automatic_function_calling_history": []})()

    def get_history(self):
        return []


for texts, want in ((["", "The answer."], "The answer."), (["", ""], agent.EMPTY_ANSWER)):
    chat = agent.Session()
    chat.model = agent.gemini_models.order()[0]
    fake = Empty(list(texts))
    real_make, agent.make_chat = agent.make_chat, lambda model, history=None: fake
    chat._fresh_gemini_chat()
    check(f"empty: the retest mistake: {texts} gives {want[:20]!r}", chat._ask_gemini("hi")[0], want)
    agent.make_chat = real_make

# ---- drawings of the right topic ----
import drawing_check as dc  # noqa: E402
import visual_kit  # noqa: E402
known = {f"explainer:{k}" for k in visual_kit.KINDS} | {f.__name__ for f in agent._DRAWING}
check("drawings: every drawing named in the topics exists", set(dc.OWNERS) - known, set())
GBN_ANSWER = ("📉 **Go-Back-N (GBN)** wastes significantly more bandwidth than Selective Repeat when packet "
              "errors occur.")
for question, last, linked, topics in [
    ("animate that one", GBN_ANSWER, ["compare go back n and selective repeat"], {"go-back-n"}),
    ("animate selective repeat", GBN_ANSWER, [], {"selective repeat"}),
    ("animate it", "The TCP 3-way handshake has three steps.", [], {"handshake"}),
    ("animate it", "Sure.", ["explain dijkstra"], {"dijkstra"}),
    ("animate the sliding window of go back n", "", [], {"go-back-n", "sliding window"}),
    ("animate the second one", "Stop-and-wait sends one packet. Go-Back-N sends many.",
     ["compare stop and wait with go back n"], {"go-back-n"}),
    ("animate the first one", "", ["compare stop and wait with go back n"], {"stop-and-wait"}),
    ("animate the last one", "", ["compare stop and wait, go back n and selective repeat"], {"selective repeat"}),
    ("animate the second one", "", ["compare the sliding window of stop and wait with go back n"], {"go-back-n"}),
    ("animate the second one", "TCP, UDP: two protocols.", ["compare tcp and udp"], set()),
    ("draw a network with 3 PCs", "Go-Back-N resends.", [], set()),
    ("what is UDP?", GBN_ANSWER, [], set()),
]:
    dc.expect(question, last, linked)
    check(f"drawings: the topic of {question!r}", (dc._expected.get() or {}).get("topics", set()), topics)
dc.expect("animate that one", GBN_ANSWER, ["compare go back n and selective repeat"])
made.clear()


def animate_sliding_window(total_packets: int = 10, window_size: int = 4, name: str = "x") -> dict:
    made.append("sliding")
    return {"saved_to": "animations/x.mp4"}


def animate_explainer(kind: str, inputs: list[str], name: str = "") -> dict:
    made.append(kind)
    return {"saved_to": "animations/x.mp4"}


sliding, explainer = dc.checked(animate_sliding_window), dc.checked(animate_explainer)
first = sliding(10, 4)
check("drawings: the live mistake: a general sliding window for Go-Back-N is refused, and the right kind named",
      ("error" in first, "kind=go_back_n" in first.get("error", ""), made), (True, True, []))
check("drawings: the right one is made", ("error" in explainer("go_back_n", []), made), (False, ["go_back_n"]))
dc.expect("animate that one", GBN_ANSWER)
explainer("caesar", [])
check("drawings: only refused once (it may know better)", ("error" in explainer("caesar", []), made[-1]),
      (False, "caesar"))
dc.expect("draw a network with 3 PCs and a switch")
check("drawings: a message without a known topic is never checked", "error" in sliding(10, 4), False)
dc.expect("animate selective repeat")
check("drawings: a drawing without a topic is never refused",
      "error" in dc.checked(lambda dot_code="", name="": {"saved_to": "x"})(), False)
dc.expect("")

# ---- known mistakes ----
import fact_check  # noqa: E402
TOPICS1 = ("| Feature | Stop-And-Wait | Go-Back-N (GBN) |\n|---|---|---|\n| **Receiver Behavior** | Accepts only "
           "in-order packets. | Can accept out-of-order packets or discard them depending on the implementation. |")
check("facts: the new-questions mistake is found in its table", len(fact_check.mistakes(TOPICS1)), 1)
for text, wrong in [("A Go-Back-N receiver buffers out-of-order packets.", 1), ("Go-Back-N discards out-of-order packets.", 0),
                    ("Only accepts packets in order; discards out-of-order packets.", 0), ("UDP provides reliable delivery.", 1),
                    ("UDP does not provide reliable delivery.", 0), ("UDP is fast, while TCP provides reliability.", 0),
                    ("TCP is secure because of the handshake.", 1), ("OSPF is a distance-vector protocol.", 1),
                    ("The ARP reply is broadcast to all hosts.", 1), ("The ARP query is broadcast.", 0),
                    ("```\nUDP provides reliable delivery\n```", 0)]:
    check(f"facts: {wrong} mistake(s) in {text[:45]!r}", len(fact_check.mistakes(text)), wrong)
chat = session_with(["UDP provides reliable delivery. It uses port 53."])
chat._rewrite = lambda instruction: "UDP does not provide reliable delivery. It uses port 53."
check("facts: a wrong sentence is corrected", chat.ask("tell me about UDP", backend="gemini")["reply"],
      "UDP does not provide reliable delivery. It uses port 53.")
chat = session_with(["UDP provides reliable delivery. It uses port 53."])
chat._rewrite = lambda instruction: "UDP is great. It uses port 99."
reply = chat.ask("tell me about UDP", backend="gemini")["reply"]
check("facts: a correction that changes a number is not used; a note is added instead",
      (reply.startswith("UDP provides reliable"), "Correction (checked by the app)" in reply, "port 53" in reply),
      (True, True, True))
chat = session_with(["الـ UDP بيوفر reliable delivery"])
check("facts: Arabic answers are not checked", "Correction" in chat.ask("شو هو UDP", backend="gemini")["reply"], False)

# ---- tool claims without a tool ----
for text, want in [
    ("Using `draw_explainer` with `ip_fragmentation`, here are the details.", "Here are the details."),
    ("Using our `ip_fragmentation` tool, here is the new breakdown:", "Here is the new breakdown:"),
    ("The offset is 185 (as calculated by the fragmentation tool).", "The offset is 185."),
    ("Using the formula L/R, the delay is 1 ms.", "Using the formula L/R, the delay is 1 ms."),
    ("With TCP, the sender waits.", "With TCP, the sender waits."),
]:
    check(f"tool claims: {text[:40]!r}", rc.without_tool_claims(text), want)
chat = session_with(["Using our `ip_fragmentation` tool, here is the breakdown: 3 fragments."])
check("tool claims: removed when no tool ran", chat.ask("fragment 4000 bytes, MTU 1500", backend="gemini")["reply"],
      "Here is the breakdown: 3 fragments.")

# ---- 6. more explanation ----
for question, more in [("explain more", True), ("اشرح اكتر", True), ("can you explain that in detail?", True),
                       ("what is more efficient?", False), ("explain TCP", False)]:
    chat = session_with(["ok"])
    chat.transcript = [{"role": "user", "text": "what is ARP?"}, {"role": "model", "text": "A protocol."}]
    chat.ask(question, backend="gemini")
    check(f"more: {question!r}: {more}", agent.MORE_NOTE in chat.prompts[0], more)

print("\nproblems:", problems if problems else "none")
sys.exit(1 if problems else 0)
