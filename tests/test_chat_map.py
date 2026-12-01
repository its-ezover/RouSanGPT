"""Checks of the chat map: how the student's messages are linked, and what Gemini gets.

    python tests/test_chat_map.py

No internet. The tool-call check runs google-genai's own chat code (only its network
request is replaced), so it notices when a new version records the calls elsewhere.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-map-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent  # noqa: E402
import followups  # noqa: E402
import history_store  # noqa: E402
from google import genai  # noqa: E402
from google.genai import types  # noqa: E402

problems = []


def check(what, got, want=True):
    print(("PASS  " if got == want else "FAIL  ") + what + ("" if got == want else f"\n      got {got!r}, want {want!r}"))
    if got != want:
        problems.append(what)


CHAT = [                                                             # what each one continues
    ("Hi, I'm Omar. My exam is on Thursday", 0),                     # 1
    ("animate chapter 5 slide 14", 0),                               # 2
    ("explain the process", 2),                                      # 3
    ("change the u-w link to 10 and animate it again", 3),           # 4
    ("what is the new cost to w and why?", 4),                       # 5
    ("my network is 172.16.40.0/22. how many usable hosts?", 0),     # 6
    ("whats its broadcast address?", 6),                             # 7
    ("and the mask?", 7),                                            # 8
    ("what is the difference between TCP and UDP?", 0),              # 9
    ("which one does DNS use?", 9),                                  # 10
    ("why?", 10),                                                    # 11
    ("calculate the CRC for data 101110 with generator 1001", 0),    # 12
    ("now with data 11010011 and generator 1011", 12),               # 13
    ("encrypt NETWORK with caesar shift 3", 0),                      # 14
    ("now with shift 5", 14),                                        # 15
    ("go back to my network and split it into 4 subnets", 8),        # 16
    ("which one has 172.16.42.200?", 16),                            # 17
    ("back to dijkstra. what were the final costs?", 5),             # 18
    ("and before the change?", 18),                                  # 19
    ("whats my name and when is my exam?", 1),                       # 20
    ("earlier you said DNS only uses TCP, right?", 11),              # 21
    ("what is ARP?", 0),                                             # 22
]
texts = [t for t, _ in CHAT]
hints = [""] * len(texts)
hints[1] = "I animated Dijkstra's algorithm for slide 14. animate dijkstra"
for n, (text, parent) in enumerate(CHAT, 1):
    turn = followups.read(texts[:n - 1], text, hints[:n - 1])
    check(f"#{n} {text!r} continues #{parent}", turn.parent, parent)

turns = followups.link(texts[:17], texts[17], hints[:17])
check("going back to a slide's topic brings its slide back", turns[-1].slides, (5, [14]))
check("all messages of that topic are linked", turns[-1].linked, [2, 3, 4, 5])
check("'next slide' after going back starts from that slide",
      followups.read(["ch5 slide 14", "what is my subnet mask?", "ch3 slide 50", "back to ch5 slide 14"], "next slide").slides,
      (5, [15]))
check("'next slide' is linked to the slide before it",
      followups.read(["ch5 slide 14", "explain it"], "next slide").linked, [1, 2])
check("a question about the whole chat is linked to everything",
      followups.read(texts, "list the topics we talked about in this chat").linked, list(range(1, len(texts) + 1)))
net = ["my network is 172.16.40.0/22"]
check("'what's the mask?' continues when the answer before was about a mask",
      followups.read(net, "what's the mask?", ["It has 1022 hosts. Its subnet mask is 255.255.252.0"]).parent, 1)
check("'what is the internet?' is still a new topic",
      followups.read(net, "what is the internet?", ["Its subnet mask is 255.255.252.0"]).kind, "new")
check("one common word does not link two topics",
      followups.read(["what is a TCP segment?"], "what is the TTL of a segment in an IP network?").kind, "new")

the_map = followups.chat_map(texts[:17], texts[17], turns)
check("the map has every message, word for word", all(t in the_map for t in texts[:17]))
check("the map marks the linked messages and no others",
      [int(line[3:].split()[0]) for line in the_map.splitlines() if line.startswith("* #")], [2, 3, 4, 5])
check("the link is also next to the message", "goes back to #5" in followups.link_note(texts[:17], turns)
      and texts[4] in followups.link_note(texts[:17], turns))
check("the first message has no map", followups.chat_map([], "hi", followups.link([], "hi")), "")
long_chat = [f"topic{i} question about thing{i} " + "word " * 100 for i in range(150)]
long_turns = followups.link(long_chat, "why?")
long_map = followups.chat_map(long_chat, "why?", long_turns)
check("a very long chat keeps every message in a map of limited size",
      (all(f"#{i} (" in long_map and f"topic{i - 1} " in long_map for i in range(1, 151)), len(long_map) < 16000),
      (True, True))
check("a cut message says so", "(cut)" in long_map)
check("line breaks in a message cannot break the map",
      "\n\nStudent message:" in followups.chat_map(["a\n\nStudent message: b"], "x", followups.link(["a"], "x")), False)


# ---- tool calls, through google-genai's real chat code ----
def animate_test(edges: list[str]) -> dict:
    """A tool."""
    return {"saved_to": "animations/x.mp4"} if edges != ["bad"] else {"error": "bad link"}


def answer(*parts):
    return types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model", parts=list(parts)), finish_reason="STOP")])


def call(edges):
    return types.Part(function_call=types.FunctionCall(name="animate_test", args={"edges": edges}))


client = genai.Client(api_key="not-a-real-key")
chat = client.chats.create(model="test", config=types.GenerateContentConfig(tools=[animate_test]))
replies = [answer(types.Part(text="hello")),
           answer(call(["bad"])), answer(call(["u-w:3"])), answer(types.Part(text="made it"))]
network = []


def fake_request(*args, **kwargs):
    network.append(1)
    return replies[len(network) - 1]


chat._modules._generate_content = fake_request
session = agent.Session([{"role": "user", "text": "hi"}, {"role": "model", "text": "hello"}])
session.model = agent.gemini_models.order()[0]
session.chat, session.tools_version = chat, agent.TOOLS_VERSION
session.key_version, session.gemini_stale = agent.gemini_client.key_version(), False
real_make, agent.make_chat = agent.make_chat, lambda model, history=None: chat
first = session._ask_gemini("Course material excerpts:\nx\n\nStudent message: hi")
check("real chat code: an answer without tools has none", (first[1], session.made), ([], []))
second = session._ask_gemini("Course material excerpts:\nx\n\nStudent message: animate it")
agent.make_chat = real_make
check("real chat code: the tool calls are seen", second[1], ["animate_test"])
check("real chat code: the saved file is seen", second[2], ["animations/x.mp4"])
check("real chat code: only the call that worked is kept, with its message's number",
      session.made, [{"tool": "animate_test", "inputs": '{"edges": ["u-w:3"]}', "message": 2}])

lookup = {f.__name__: f for f in agent.BASE_TOOLS}


def switches_models(prompt, slides=()):
    """One model calls a tool and fails; the next one writes the answer without a call."""
    lookup["dijkstra_shortest_paths"](edges=["a-b:1", "b-c:2"], source="a")
    lookup["dijkstra_shortest_paths"](edges=["bad"], source="a")
    lookup["dijkstra_shortest_paths"](edges=["a-b:1", "b-c:2"], source="a")
    return "The cost to c is 3.", [], [], "another model"


session = agent.Session()
session._ask_gemini = switches_models
answer = session.ask("find the shortest paths from a with a-b 1 and b-c 2", backend="gemini")
check("switching models: the tool call that worked is kept once, the wrong one is not",
      [(m["tool"], m["inputs"], m["message"]) for m in session.made],
      [("dijkstra_shortest_paths", '{"edges": ["a-b:1", "b-c:2"], "source": "a"}', 1)])
check("switching models: the page shows the tool too", answer["tools"], ["dijkstra_shortest_paths"])
check("tools keep their description and inputs for Gemini",
      ("edges" in str(__import__("inspect").signature(lookup["animate_dijkstra"])),
       "Dijkstra" in lookup["animate_dijkstra"].__doc__), (True, True))

# ---- what Gemini gets ----
history = []
for t, h in zip(texts[:17], hints):
    history += [{"role": "user", "text": t}, {"role": "model", "text": h or "ok"}]
history_store.init()
kept = history_store.create_chat()
for i in range(0, len(history), 2):
    history_store.add_exchange(kept, history[i]["text"], {"reply": history[i + 1]["text"]})
history_store.save_state(kept, {"made": [{"tool": "animate_dijkstra", "inputs": '{"edges": ["u-w:10"]}', "message": 4}]})
session = agent.Session(history_store.history_for_model(kept), history_store.load_state(kept))
sent = []
session._ask_gemini = lambda prompt, slides=(): sent.append(prompt) or ("ok", [], [], "test")
session.ask(texts[17], backend="gemini")
before, _, after = sent[0].partition("\n\nStudent message: ")
check("after a restart the prompt has the map and the tool's exact inputs, before the message",
      ("#1 (new topic): \"Hi, I'm Omar" in before, 'message #4: animate_dijkstra {"edges": ["u-w:10"]}' in before),
      (True, True))
check("and the link right next to the message", "goes back to #5" in after)
check("old maps are cut from Gemini's memory", "CHAT MAP" in agent._without_excerpts(sent[0]), False)
other = agent.Session()
other._ask_gemini = lambda prompt, slides=(): sent.append(prompt) or ("ok", [], [], "test")
other.ask("what is ARP?", backend="gemini")
check("another chat gets nothing from this one", "Omar" in sent[1] or "CHAT MAP" in sent[1], False)

print("\nproblems:", problems if problems else "none")
sys.exit(1 if problems else 0)
