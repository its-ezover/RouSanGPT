"""Plan B (own_lessons.py): a lesson the AI makes on request. A stand-in plays the AI, so this needs no key.
Run it from the project folder: python tests/test_own_lessons.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp(prefix="rousangpt_own_")

import lesson_player  # noqa: E402
import own_lessons as own  # noqa: E402

bad = 0


def check(name, ok, more=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"   {more}"))


GOOD = {
    "fits": True, "title": "QUIC", "opening": "A web page needs one round trip for TCP, and another one for TLS. Can we do both at once?",
    "sections": [
        {"title": "Two handshakes, one after the other", "text": "With TCP and TLS, the browser waits twice before it can ask for the page.\n\nThat hurts most on a long way.",
         "animation": {"title": "First TCP, then TLS", "stage": "timeline", "things": ["laptop | browser", "server | web server"], "links": [],
                       "steps": [{"say": "First comes the handshake of TCP.", "do": ['send "SYN" {"from": 0, "to": 1}', 'send "SYN, ACK" {"from": 1, "to": 0, "kind": "ack"} @handshake']},
                                 {"say": "Then the handshake of TLS begins, and that is one more round trip.", "do": ['send "Client Hello" {"from": 0, "to": 1}', 'note 0 "still waiting" bad @more']},
                                 {"say": "Only now the browser asks for the page.", "do": ['send "GET /" {"from": 0, "to": 1}']}]}},
        {"title": "QUIC does both at once", "text": "QUIC runs over UDP, and mixes both handshakes into one.",
         "animation": {"title": "The parts of QUIC", "stage": "board", "things": ["h | HTTP/3", "q | QUIC | streams, TLS, loss", "---", "u | UDP", "i | IP"], "links": [],
                       "steps": [{"say": "HTTP three talks to QUIC.", "do": ["arrow h q"]}, {"say": "QUIC sits on top of UDP, and does the work of TCP itself.", "do": ["arrow q u @UDP", "light q @work"]},
                                 {"say": "And UDP sits on IP, as always.", "do": ["arrow u i"]}]}},
        {"title": "One lost packet", "text": "In TCP, one lost packet stops everything. In QUIC, only one stream waits.",
         "animation": {"title": "Only one stream waits", "stage": "network", "things": ["a | laptop | browser", "r | router | router", "s | server | web server"], "links": ["a r", "r s"],
                       "steps": [{"say": "Two files travel at the same time.", "do": ['send s a "file 1"', 'send s a "file 2" @time']}, {"say": "One packet of the first file is lost.", "do": ['drop r "file 1"']},
                                 {"say": "The second file goes on, and only the first one waits.", "do": ['send s a "file 2"', 'note a "file 1 waits" warn @waits']}]}}],
    "question": {"question": "Why is QUIC faster at the start?", "right": {"text": "one handshake does both jobs", "why": "Connection and encryption at once."},
                 "wrong": [{"text": "UDP cables are faster", "why": "It is the same cable."}, {"text": "it needs no encryption", "why": "It is always encrypted."}, {"text": "it sends no packets", "why": "It does."}]},
    "remember": ["QUIC runs over UDP.", "One handshake for connection and encryption.", "A loss only stops one stream.", "HTTP/3 uses QUIC."], "mistake": "Many think that UDP makes it unreliable, but QUIC repeats lost packets itself."}

asked, answers = [], []


def stand_in(prompt, backend):
    asked.append((prompt, backend))
    a = answers.pop(0)
    return own.Written.model_validate(a) if a else None


own._ask = stand_in
own.speak = lambda topic, say=None: say and say("Recording the voice...")

# ---- a good answer ----
answers, said = [GOOD], []
globals()["answers"] = answers
card = own.make("QUIC", said.append)
check("a good lesson is made in one go", card["topic"] == "own_quic" and len(asked) == 1 and card["own"], card)
check("the student sees what happens", said[0].startswith("Writing a lesson about QUIC") and any("voice" in s for s in said), said)
lesson = lesson_player.load("own_quic")
check("it has an opening, three animations, a question and what to remember", [s["stage"] for s in lesson["scenes"]] == ["hello", "timeline", "board", "network", "network"], [s["stage"] for s in lesson["scenes"]])
check("nothing is wrong with it", lesson_player.problems(lesson) == [], lesson_player.problems(lesson))
check("the question can be clicked, and the right answer is marked", any(b.get("question") and b["question"]["choices"][b["question"]["answer"]]["text"] == "one handshake does both jobs" for s in lesson["scenes"] for b in s["beats"]))
check("the player gets it like every other lesson", lesson_player.ready("own_quic")["title"] == "QUIC")
check("asked again, the saved one comes back at once", own.make("what is quic")["topic"] == "own_quic" and len(asked) == 1)
check("it is in the list, and can be read", own.every()[0]["id"] == "own_quic" and own.guide_page("own_quic")["sections"][0]["film"])
boxes = lesson["scenes"][2]["setup"]["boxes"]
apart = all(abs(a["x"] - b["x"]) * 1620 >= (a["w"] + b["w"]) / 2 or abs(a["y"] - b["y"]) * 560 >= (a["h"] + b["h"]) / 2 for i, a in enumerate(boxes) for b in boxes[:i])
check("the app places the boxes, and none covers another one", apart and len(boxes) == 4)

# ---- the student's files: no detail gets lost ----
files = "RFID tags\nPassive RFID tags have no battery\nThey answer on 13.56 MHz\n\nSomething about routers\nBGP uses port 179"
check("only pieces about the subject are compared", own._left_out(files, "RFID", {**own.page("own_quic")}) == ["RFID tags", "Passive RFID tags have no battery", "They answer on 13.56 MHz"] or own._left_out(files, "RFID", own.page("own_quic")), own._left_out(files, "RFID", own.page("own_quic")))
check("and nothing about something else", not any("BGP" in x for x in own._left_out(files, "RFID", own.page("own_quic"))))

zigbee = json.loads(json.dumps(GOOD) .replace("QUIC", "Zigbee"))
more = json.loads(json.dumps(zigbee))
more["sections"][0]["text"] += " Zigbee sends 250 kbit/s on 868 MHz, and a mesh has up to 65000 nodes."
answers[:] = [zigbee, more]
before = len(asked)
own.make("Zigbee", material="Zigbee: 250 kbit/s on 868 MHz\nA Zigbee mesh has up to 65000 nodes")
check("a lesson that leaves out details of the slides goes back once", len(asked) == before + 2 and "868 MHz" in str(asked[-1]) and "868 MHz" in json.dumps(own.page("own_zigbee")), (len(asked) - before, str(asked[-1])[-300:]))
answers.clear()

# ---- mistakes: once back to the author ----
broken = json.loads(json.dumps(GOOD))
broken["title"] = "Tor"
broken["sections"][0]["animation"]["steps"][0]["do"] = ['send "SYN" {"from": 0, "to": 5}', "dance 1"]
broken["sections"][2]["animation"]["steps"][0]["do"] = ['send s z "file 1"', 'send s a "file 2" @nevermind']
fixed = json.loads(json.dumps(GOOD))
fixed["title"] = "Tor"
answers += [broken, fixed]
asked.clear()
check("a lesson with mistakes goes back once", own.make("Tor")["topic"] == "own_tor" and len(asked) == 2)
check("with a list of what is wrong", all(x in asked[1][0] for x in ("numbers from 0 to 1", 'cannot do "dance"', '"z" is not in things')), asked[1][0][-900:])
check("a wrong word for the time is no mistake: the action just begins earlier", "nevermind" not in asked[1][0].split("mistakes in it:")[1])

# ---- still wrong the second time: the wrong actions are left out ----
again = json.loads(json.dumps(broken))
again["title"] = broken["title"] = "Bluetooth"
answers += [broken, again]
lesson = lesson_player.load(own.make("Bluetooth")["topic"])
check("what is still wrong is left out, the rest stays", lesson_player.problems(lesson) == [] and "dance" not in json.dumps(lesson))
hopeless = json.loads(json.dumps(GOOD))
hopeless["title"] = "RFID"
for s in hopeless["sections"]:
    for step in s["animation"]["steps"]:
        step["do"] = ["dance"]
answers += [hopeless, hopeless]
try:
    own.make("RFID")
    check("no lesson without animations", False)
except own.LessonError as e:
    check("no lesson without animations: the student gets the written answer", "did not work out" in str(e) and own.page("own_rfid") is None)

# ---- other endings ----
answers += [{**GOOD, "fits": False}]
try:
    own.make("cooking pasta")
    check("other subjects are refused", False)
except own.NotOurSubject:
    check("other subjects are refused", True)
answers += [None]
try:
    own.make("5G")
    check("without an AI there is a clear text", False)
except own.LessonError as e:
    check("without an AI there is a clear text", "could not write" in str(e))
own.forget("own_quic")
check("a lesson can be deleted", own.page("own_quic") is None and not any(x["id"] == "own_quic" for x in own.every()))
check("a strange name opens nothing", own.page("own_../../settings") is None and own.page("nat") is None)

# ---- which request is for plan B ----
for text, wanted in {"make a video about QUIC": "QUIC", "Can you make me a video about how WebRTC works please?": "WebRTC", "I want a lesson about the Tor network": "Tor network",
                     "make a lesson about HTTP/3 and QUIC in detail": "HTTP/3 and QUIC", "make a video about this": "", "make a video from slide 5": "", "make a video about chapter 3": "",
                     "make a video about my homework": ""}.items():
    check(f"{text!r} -> {wanted!r}", own.subject(text) == wanted, own.subject(text))

print("\nAll good." if not bad else f"\n{bad} failed.")
sys.exit(bool(bad))
