"""A chapter in the chat, one slide at a time, with what past exams asked, and animations that play inside the chat.
The AI is faked.

    python tests/test_slide_tour.py
"""
import io
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(tempfile.mkdtemp(prefix="rousangpt-tour-"))
os.environ["ROUSANGPT_DATA_DIR"] = str(DATA)
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
matplotlib.rcParams["pdf.fonttype"] = 42
import matplotlib.pyplot as plt  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from PIL import Image  # noqa: E402

import agent  # noqa: E402
import course_map  # noqa: E402
import history_store  # noqa: E402
import ingest_lib  # noqa: E402
import knowledge  # noqa: E402
import native_animations  # noqa: E402
import past_exams  # noqa: E402
import server  # noqa: E402
import slide_tour  # noqa: E402

failed = 0


def check(name, ok, got=None):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or got is None else f"\n        got: {got}"), flush=True)
    failed += not ok


def pdf(name, pages):
    with PdfPages(DATA / "materials" / name) as d:
        for lines in pages:
            f = plt.figure(figsize=(10, 6.2))
            for k, line in enumerate(lines):
                f.text(.07, .86 - .11 * k, line, size=26 if k == 0 else 17)
            d.savefig(f)
            plt.close(f)


(DATA / "materials").mkdir(exist_ok=True)

# ---------- what a message wants ----------
for text, want in [("explain chapter 4", ("networks", 4)), ("explain chapter 4 slide by slide", ("networks", 4)), ("Go through chapter 9 with me", ("crypto", 9)), ("explain the networks lab", ("netlab", 0)),
                   ("\u0627\u0634\u0631\u062d\u0644\u064a \u0634\u0627\u0628\u062a\u0631 4 \u0633\u0644\u0627\u064a\u062f \u0633\u0644\u0627\u064a\u062f", ("networks", 4)), ("explain the whole chapter", ""), ("explain NAT", None), ("explain chapter 4 slide 14", None),
                   ("make a video about chapter 3", None), ("summarize chapter 4", None), ("quiz me on chapter 3", None), ("explain question 5 of chapter 3", None)]:
    check(f"starts: {text!r} -> {want!r}", slide_tour.starts(text) == want, slide_tour.starts(text))
stands = {"on": True, "course": "crypto", "chapter": 6}
for text, ready, want in [("next", False, "next"), ("ok, next slide please", False, "next"), ("yes", True, "next"), ("yes", False, None), ("back", False, "back"), ("no thanks", True, "stop"), ("no", False, None),
                          ("slide 27", False, 27), ("go to slide 3", False, 3), ("what is next in line?", False, None), ("why?", True, None), ("a0", True, None), ("\u0627\u0644\u062a\u0627\u0644\u064a", False, "next")]:
    check(f"wanted: {text!r}{' after say next' if ready else ''} -> {want!r}", slide_tour.wanted(text, stands, ready) == want, slide_tour.wanted(text, stands, ready))
check("wanted: a tour that stopped goes on when the student says so", slide_tour.wanted("continue the chapter", {**stands, "on": False}) == "resume" and slide_tour.wanted("next", {**stands, "on": False}) is None and slide_tour.wanted("next", None) is None)

# ---------- without slides: the course guide, and no AI ----------
asked = []
session = agent.TutorSession() if hasattr(agent, "TutorSession") else next(c for n, c in vars(agent).items() if isinstance(c, type) and hasattr(c, "_ask_gemini"))()
session._answer = lambda prompt, backend, slides=(): (asked.append((prompt, slides)), (ANSWER, [], [], "gemini: fake"))[1]
ANSWER = "# AddRoundKey (page 3)\n\nThis is the easiest step: **XOR the State with the key.**\n\nBoth are grids of 16 bytes, so each byte meets the key byte at the same place.\n\n**Example (from this slide)**\n\n43 XOR 23 = 60.\n\n**For the exam**\n- Its inverse is itself.\n\n**Your turn:** State byte 88, key byte 28. What is the result?"
first = session.ask("explain chapter 6 of crypto")
check("without slides, the course guide is explained part by part, without the AI", not asked and "one part at a time" in first["reply"] and "Materials" in first["reply"] and first["tour"]["word"] == "Part" and first["tour"]["k"] == 1, first["reply"][:300])
check("the first answer also offers the whole chapter as a video", first["lesson"] and first["lesson"]["chapter"] and first["lesson"]["topic"] == "chapter-crypto-6")
second = session.ask("yes")
check("\"yes\" goes on", second["tour"]["k"] == 2 and "Say **\"next\"** for part 3" in second["reply"] and "lesson" not in second, second["reply"][-200:])
seen, last = {second["tour"]["n"]}, second
while last["tour"]["next"] and "Your turn:" not in last["reply"]:
    last = session.ask("next")
    seen.add(last["tour"]["n"])
check("a topic ends with the exam points and a question that the app can check", "**For the exam**" in last["reply"] and session.check and session.check["answer"], session.check)
check("every part has its animation or figure where it has one", all(p["kind"] in ("film", "figure") for p in second["pictures"] + last["pictures"]))
stop = session.ask("stop here")
check("stop keeps the place", not stop["tour"]["on"] and "continue the chapter" in stop["reply"] and session.ask("continue the chapter")["tour"]["n"] == last["tour"]["n"])
lab = session.ask("explain the information security lab")
check("a whole lab works, too", lab["tour"]["title"] == "Information Security Lab" and lab["tour"]["of"] > 40, lab["tour"])

# ---------- with slides and past exams ----------
pdf("Ch06-AES.pdf", [["Advanced Encryption Standard", "Chapter 6"], ["AES Structure", "Ten rounds with a key of 128 bits", "Substitute bytes, shift rows, mix columns"],
                     ["AddRoundKey Transformation", "the 128 bits of State are XORed with the round key", "column by column: State and one word of the key"],
                     ["ShiftRows Transformation", "the first row is not altered"], ["ShiftRows Transformation", "the first row is not altered", "the second row: a circular left shift by one byte"]])
pdf("Midterm 2023.pdf", [["Midterm Exam", "Q1) What does AddRoundKey do, and why is it its own inverse?", "Q2) Explain the DHCP messages discover, offer, request, ack."]])
pdf("Final 2022.pdf", [["Final Exam", "1) XOR the State with the round key: compute AddRoundKey for the byte 43", "2) Compute the greatest common divisor of 1970 and 1066."]])
pdf("Old paper.pdf", [["Problem 1: Describe the NAT translation table with an example.", "Problem 2: What is a subnet mask?"]])
pdf("Midterm solutions.pdf", [["Q1) the answer is XOR", "Q2) four messages"]])
for f in sorted((DATA / "materials").glob("*.pdf")):
    ingest_lib.add_file(f)
knowledge.refresh_sources()
check("the old exams of the university are known by their topics only: no question is in the app", all(not r["text"] and course_map.by_id(r["topic"]) for r in past_exams.table() if r["exam"] in past_exams.KNOWN)
      and {t for _, asked in past_exams.KNOWN.values() for ts in asked.values() for t in ts.split()} <= {t["id"] for t in course_map.topics()})
known = past_exams.about("ftp_rights")
check("a topic of the lab says in how many exams of the lab it came", known and known["exams"] == 2 and known["of"] == 2 and known["often"] and "Lab final 2021 (questions 11, 18, 23)" in known["say"], known)
check("... and one of the networks course counts the exams of that course", past_exams.about("dijkstra")["of"] == 2 and past_exams.about("dijkstra")["times"] == 3, past_exams.about("dijkstra"))
rows = [r for r in past_exams.table() if r["exam"] not in past_exams.KNOWN]
check("the questions of the exams are found, and never those of an answer key", [(r["exam"], r["number"]) for r in rows] == [("Final 2022", 1), ("Final 2022", 2), ("Midterm 2023", 1), ("Midterm 2023", 2)], [(r["exam"], r["number"]) for r in rows])
check("a question finds its topic and its slide", rows[2]["topic"] == "aes_addroundkey_key_expansion" and ["Ch06-AES.pdf", 3] in rows[2]["slides"] and ["Ch06-AES.pdf", 3] in rows[0]["slides"], [(r["topic"], r["slides"]) for r in rows])
found = past_exams.about("aes_addroundkey_key_expansion", "Ch06-AES.pdf", [3])
check("it says how often, and in which exams", found["exams"] == 2 and found["of"] == 2 and found["here"] and "this slide came in 2 of 2 exams" in found["say"] and "Midterm 2023 (question 1)" in found["say"], found)
client = TestClient(server.app, base_url="http://127.0.0.1:8765")
check("the student can mark a file as an exam, and only a real file", client.post("/api/materials/exam", json={"name": "Old paper.pdf", "exam": True}).json() == {"exam": True} and any(r["exam"] == "Old paper" and r["topic"] == "nat" for r in past_exams.table())
      and client.post("/api/materials/exam", json={"name": "nothing.pdf", "exam": True}).status_code == 404 and client.post("/api/materials/exam", json={"name": "Midterm solutions.pdf", "exam": True}).json() == {"exam": False})
plain, marked = (Image.open(io.BytesIO(client.get("/api/material-page", params={"file": "Ch06-AES.pdf", "number": 3, "exam": e}).content)).convert("RGB") for e in ("false", "true"))
yellow = sum(n for n, (r, g, b) in marked.getcolors(1 << 24) if r > 240 and g > 220 and b < 130)
check("the slide shows what the exams asked, highlighted", yellow > 2000 and not any(r > 240 and g > 220 and b < 130 for _, (r, g, b) in plain.getcolors(1 << 24)), yellow)
check("what is important for the exam: the most frequent topic first", "AddRoundKey" in session.ask("what is important for the exam?")["reply"].split("\n")[4] and not asked)
lab_exams = session.ask("what is important for the networks lab exam?")["reply"]
check("... and for a course that is named, the old exams of the university count, too", "Lab final 2021" in lab_exams and "Lab midterm 2020" in lab_exams and "Networks final" not in lab_exams and not asked, lab_exams)

one = session.ask("explain chapter 6 of crypto")
prompt, slides = asked[-1]
check("with slides, the first slide goes to the AI, with its picture", one["tour"]["file"] == "Ch06-AES.pdf" and one["tour"]["n"] == 1 and [m["location"] for m in slides] == ["page 1"] and "Advanced Encryption Standard" in prompt and "ONE slide at a time" in prompt)
session.ask("next")
three = session.ask("next")
prompt, slides = next(x for x in reversed(asked) if "ONE slide at a time" in x[0])        # (the last one asks for forgotten details)
check("next is the next slide", three["tour"]["n"] == 3 and [m["location"] for m in slides] == ["page 3"] and "column by column" in prompt, three["tour"])
check("the AI knows what the exams asked about this slide, and the slides before", "Midterm 2023 (question 1)" in prompt and "own inverse" in prompt and "2 AES Structure" in prompt)
check("the answer says how often it came, and names the next slide", "came in 2 of 2 exams" in three["reply"] and three["reply"].endswith("Say **\"next\"** for slide 5: ShiftRows Transformation."), three["reply"][-300:])
check("a slide that is built up in two steps is explained once", three["tour"]["next"]["n"] == 5 and three["tour"]["of"] == 4)
check("the answer has the animation of the course for this slide", three["pictures"] and three["pictures"][0]["topic"] == "aes_addroundkey_key_expansion" and "[[picture 1]]" in three["reply"], three["pictures"])
check("the exams stand before the question, and only the slide's own answer shows the slide", three["reply"].index("came in 2 of 2") < three["reply"].index("**Your turn") and three["tour"]["show"], three["reply"])
check("the question under \"Your turn\" can be answered", session.check["question"].startswith("State byte 88"), session.check)
ANSWER = "[[right]] Exactly: 88 XOR 28 = a0."
answer = session.ask("a0")
check("a right answer is graded, and the way goes on", answer["graded"] == "right" and "a0" in answer["reply"] and "Say **\"next\"** for slide 5" in answer["reply"] and answer["tour"]["n"] == 3 and not answer["tour"]["show"], answer["reply"])

# ---------- is everything in it? ----------
step = {"n": 3, "text": "AddRoundKey Transformation\nthe 128 bits of State are XORed with the round key\nPadding: one 1 bit and 353 zeros\nDHCP uses the ports 67 and 68"}
good = "# AddRoundKey (slide 3)\n\nThe State has **128 bits**, and every bit is XORed with one bit of the round key. That is the whole transformation, and it is done column by column.\n\n**For the exam**\n- XOR\n\n**Your turn:** what is 88 XOR 28?"
requests = []


def more(answer):
    def again(request):
        requests.append(request)
        if isinstance(answer, Exception):
            raise answer
        return answer
    return again


full = slide_tour.nothing_lost(good, step, more("- **Padding**: a 1, then 353 zeros.\n- **Ports**: DHCP listens on 67 and 68."))
check("a detail that the explanation forgot is asked for", len(requests) == 1 and "353 zeros" in requests[0] and "67 and 68" in requests[0] and "128 bits" not in requests[0], requests)
check("and stands before the exam part", full.index("Also on this slide") < full.index("353 zeros") < full.index("**For the exam**") < full.index("**Your turn:**"), full)
check("nothing is missing: nothing is asked", slide_tour.nothing_lost(full.replace("**Also on this slide**", ""), step, more("- no")).count("Also on") == 0 and len(requests) == 1)
check("no second answer, or a useless one: the line is shown as it stands on the slide", all("- DHCP uses the ports 67 and 68" in slide_tour.nothing_lost(good, step, a) for a in (more(RuntimeError("429")), more("Sorry."), None)))
seen = "[[seen: State 4x4; Kc = 0x1F; Rijndael; the key]]\n" + good + " It is part of Rijndael."
requests.clear()
kept = slide_tour.nothing_lost(seen, {**step, "text": "AddRoundKey"}, more("- **Kc**: the constant 0x1F."))
check("what the AI reads in the picture counts, too, and its list is never shown", "[[seen" not in kept and "0x1F" in requests[0] and "Rijndael" not in requests[0] and "the constant 0x1F" in kept, (kept, requests))
check("the list isn't shown while the answer is written", agent._MARKS.sub("", "[[seen: a; b") == "" and agent._MARKS.sub("", "[[seen: a; b]]\n# Title") == "# Title" and agent._MARKS.sub("", "x [[picture 1]] y") == "xy", agent._MARKS.sub("", "[[seen: a; b]]\n# Title"))
arabic = "السلايد بحكي عن AddRoundKey: كل 128 bits من الـ State بنعمل إلهم XOR مع مفتاح الجولة، عمود عمود، وهاي هي كل الخطوة. بعدها بنكمل على الجولة اللي بعدها بنفس الطريقة، وما في أصعب من هيك."
check("an Arabic explanation is compared by its numbers and names", "353" in slide_tour.nothing_lost(arabic, step, None, "arabic") and "كمان على هاد السلايد" in slide_tour.nothing_lost(arabic, step, None, "arabic"))

ANSWER = "Because XOR undoes itself."
between = session.ask("why is it its own inverse?")
check("a question in between is about this slide, and keeps the place", [m["location"] for m in asked[-1][1]] == ["page 3"] and between["tour"]["n"] == 3 and "Say **" not in between["reply"], asked[-1][1])
session.ask("yes")
check("a \"yes\" to something else doesn't turn the page", session.tour["at"] == 3)
check("jump and back", session.ask("slide 5")["tour"]["n"] == 5 and session.ask("back")["tour"]["n"] == 3)
again = type(session)([dict(m) for m in session.transcript], json.loads(json.dumps(session.state())))
again._answer = session._answer
check("the place is still known after the chat was closed", again.ask("next")["tour"]["n"] == 5)
end = again.ask("next")
check("after the last slide it says so", not end["tour"]["on"] and "the last one" in end["reply"], end["reply"])

ANSWER = "NAT keeps a table with one line for each connection."
kept = session.ask("this came in the final 2021: Explain how NAT changes the source address and the port of a packet.")
check("a question from an exam in the chat is kept, and then answered", "I keep this with your past exams" in kept["reply"] and "NAT keeps a table" in kept["reply"] and any(r["exam"] == "Final 2021" and r["topic"] == "nat" for r in past_exams.table()), kept["reply"])

# ---------- animations inside the chat ----------
d = native_animations.dijkstra(["u-v:2", "u-x:1", "u-w:5", "v-x:2", "v-w:3", "x-w:3", "x-y:1", "w-y:1", "w-z:5", "y-z:2"], "u")
check("Dijkstra: the numbers of the exact tool, step by step", d["calculated"]["shortest_distances"] == {"u": 0, "v": 2, "w": 3, "x": 1, "y": 2, "z": 4} and "w costs 1 + 3 = 4, better than 5" in d["film"]["scenes"][0]["beats"][1]["say"], d)
check("a wrong message is explained to the AI", "error" in native_animations.message_exchange("x", ["A", "B"], ["A to B: hello"]) and "film" in native_animations.message_exchange("x", ["A", "B"], ["A -> B: hello"]))
check("a window of 1, a flow over one link", "film" in native_animations.sliding_window(3, 1) and "film" in native_animations.packet_flow("x", ["A", "B"], 1))
good = dict(title="AddRoundKey", stage="board", things=["s | State | 43", "k | Key | 23", "r | Result | 60"], steps=["Two bytes meet. => light s k", "They are XORed. => arrow s r ; arrow k r", "43 XOR 23 is 60. => note r \"60\" good"])
check("the tutor's own animation is checked", "film" in native_animations.show_animation(**good) and "error" in native_animations.show_animation(**{**good, "steps": ["x => dance", "y => fly"]}))
agent.disable_popups()
tool = agent.TOOL_MAP["animate_message_exchange"]


def with_tool(prompt, backend, slides=()):
    made = tool(title="DHCP", participants=["Client", "Server"], messages=["Client -> Server: DISCOVER", "Server -> Client: OFFER"])
    return f"First the client asks.\n\n{made['marker']}\n\nThen the server offers an address.", ["animate_message_exchange"], [], "gemini: fake"


session._answer = with_tool
shown = session.ask("animate the DHCP messages")
check("an animation of a tool plays inside the answer, and no video file is made", len(shown["pictures"]) == 1 and shown["pictures"][0]["film"]["scenes"][0]["stage"] == "timeline" and "[[picture 1]]" in shown["reply"] and not shown["media"], (shown["reply"], shown["media"]))
check("its description doesn't promise a video", "video" not in tool.__doc__ and "marker" in tool.__doc__, tool.__doc__)
history_store.init() if hasattr(history_store, "init") else None

print(f"\n{failed} failed" if failed else "\nall passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
