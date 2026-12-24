"""The tutor's answers: short rules, the course's own lesson as its source, a shape for each kind of
question, pictures inside the text, live text, and check questions that count. No internet: Gemini is
played by a fake model behind the real google-genai chat class."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(ROOT))

from google.genai import chats, models, types  # noqa: E402

import agent  # noqa: E402
import course_map  # noqa: E402
import gemini_models  # noqa: E402
import plan_router  # noqa: E402
import progress  # noqa: E402
import settings  # noqa: E402
import time  # noqa: E402
import tool_choice  # noqa: E402
import topic_pack  # noqa: E402
import tutor_rules  # noqa: E402

failed = 0


def check(name, ok, extra=""):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {extra}"), flush=True)
    failed += not ok


# ---------- the rules ----------
check("rules: the core has at most 600 words", tutor_rules.words(tutor_rules.CORE) <= 600, tutor_rules.words(tutor_rules.CORE))
check("rules: everything together stays under 900 words", tutor_rules.words() < 900, tutor_rules.words())
check("rules: the tutor gets exactly these", agent.TUTOR_PERSONALITY == tutor_rules.PROMPT)

KINDS = {"What is a socket?": "what", "What is NAT and why do we need it?": "what", "How does slow start work?": "how", "explain subnetting": "how",
         "Why does UDP exist if TCP is reliable?": "why", "Go-Back-N or selective repeat: what is the difference?": "compare",
         "How many hosts fit in 192.168.10.0/26, and what is the broadcast address?": "calculate", "Encrypt hello with caesar key 3": "calculate",
         "Does UDP guarantee order?": "yes", "I still don't get it.": "confused", "Can you explain it more simply?": "simpler",
         "explain it in more detail": "more", "give me another example": "example", "thanks": "other",
         "اشرحلي كيف بشتغل ال DHCP": "how", "شو الفرق بين TCP و UDP؟": "compare", "ليش TCP بحتاج 3 رسائل": "why", "مش فاهم": "confused"}
wrong = {q: tutor_rules.kind(q) for q, k in KINDS.items() if tutor_rules.kind(q) != k}
check("kinds: every kind of question is recognised, in English and Arabic", not wrong, wrong)

# ---------- the lesson behind a question (the 28 topic questions of docs/overhaul-plan.md) ----------
FIND = [("What is a socket?", "processes_and_sockets socket_programming"), ("What is NAT and why do we need it?", "nat"),
        ("What is head-of-line blocking?", "router_queueing"), ("What is a VLAN?", "vlans"), ("What is BGP?", "bgp"),
        ("How does slow start work?", "tcp_congestion_control"), ("How does Go-Back-N recover from a lost packet?", "go_back_n"),
        ("How does a switch learn MAC addresses?", "switches"), ("How does DHCP give my laptop an IP address?", "dhcp"),
        ("How does DNS find the address of a website?", "dns"), ("How is the timeout calculated in TCP?", "tcp_rtt_timeout"),
        ("What happens when I open a website?", "day_in_the_life"), ("What does a router do inside?", "router_architecture"),
        ("Why does TCP need three messages to connect, and not two?", "tcp_3_way_handshake"), ("Why does UDP exist if TCP is reliable?", "udp"),
        ("Why does distance vector count to infinity?", "dv_link_cost_changes"), ("Why do we need both a MAC address and an IP address?", "mac_and_arp"),
        ("Why does Ethernet wait a random time after a collision?", "csma_cd"),
        ("Go-Back-N or selective repeat: what is the difference?", "selective_repeat go_back_n"),
        ("What is the difference between TCP and UDP?", "udp transport_services"),
        ("Packet switching vs circuit switching", "circuit_switching packet_switching"),
        ("Link state vs distance vector routing", "distance_vector routing_algorithms"),
        ("How many hosts fit in 192.168.10.0/26, and what is the broadcast address?", "ip_subnetting subnet_examples"),
        ("How long does it take to put a 1500-byte packet on a 10 Mbps link?", "packet_delay"),
        ("EstimatedRTT is 100 ms, SampleRTT is 120 ms, alpha is 0.125. What is the new EstimatedRTT?", "tcp_rtt_timeout"),
        ("اشرحلي كيف بشتغل ال DHCP", "dhcp"), ("شو الفرق بين TCP و UDP؟", "udp transport_services"), ("Why does UDP guarantee delivery?", "udp")]
missed = [(q, (topic_pack.find(q) or {}).get("id")) for q, want in FIND if (topic_pack.find(q) or {}).get("id") not in want.split()]
check("lesson: the 28 test questions find theirs", not missed, missed)
hidden = [t for t in course_map.topics() if plan_router.exercise(t)]
leaks = [t["id"] for t in hidden for q in (t["title"], *t.get("aliases", [])) for _, x in topic_pack.candidates(f"explain {q}") if x["id"] == t["id"]]
check("lesson: the course's own exercises never come", hidden and not leaks, leaks)
check("lesson: a new thing doesn't bring up the topic before it", topic_pack.find("What is QUIC?", ["explain NAT"]) is None and topic_pack.find("explain bluetooth", ["explain NAT"]) is None
      and all(topic_pack.find(q, ["explain NAT"])["id"] == "nat" for q in ("why?", "explain it again", "give me an example", "explain it simpler", "what happens next?", "I don't get it")))
SECURITY = [("how do passwords get stored", "user_authentication"), ("explain SQL injection", "sql_injection"), ("what is a race condition", "race_conditions"),
            ("role based access control", "access_control"), ("how do I configure bgp in packet tracer", "packet_tracer_bgp"), ("what does chmod 750 mean", "linux_permissions"), ("udp in wireshark", "wireshark_udp"),
            ("how do I connect to a real router", "real_routers"), ("what is a virtual machine", "lab_setup"), ("what is simulation mode", "packet_tracer_simulation"), ("explain networks lab 4", "packet_tracer_dynamic"), ("explain BGP", "bgp")]
SECURITY += [("which rights does an ftp user need", "ftp_rights"), ("what does rwdnl mean", "ftp_rights"), ("what is the native vlan", "trunk_rules"), ("switchport trunk allowed vlan", "trunk_rules"), ("access or trunk port?", "trunk_rules"),
             ("which cable do I need, crossover or straight-through?", "network_cables"), ("what is nvram", "router_inside"), ("gateway of last resort", "routing_table"), ("what is a floating static route", "static_route_kinds"), ("inside global address", "nat_names"),
             ("how does ospfv3 work", "ipv6_ospf"), ("what is a wildcard mask", "acl_wildcards"), ("how do I change one line in a named acl", "acl_standard")]
missed = [(q, (topic_pack.find(q) or {}).get("id")) for q, want in SECURITY if (topic_pack.find(q) or {}).get("id") != want]
check("lesson: questions about security find theirs", not missed, missed)
check("lesson: small talk has none", not any(topic_pack.find(q) for q in ("hello", "thanks a lot", "who made you", "what is the capital of france")))

pack = topic_pack.pack(course_map.by_id("nat"))
check("pack: the lesson, the slides, a check question and its answer", "138.76.29.7" in pack.text and "slide 74" in pack.text and pack.check["answer"] in pack.text)
check("pack: typical mistakes are in it", "Typical mistakes" in pack.text)
two = topic_pack.for_question("Go-Back-N or selective repeat: what is the difference?", compare=True)
check("pack: a comparison brings both lessons", '"Selective repeat"' in two.text and "Go-Back-N\"" in two.text)
check("pack: the pictures of both have different numbers", len({p["topic"] for p in two.pictures}) == 2)
check("pack: a follow-up without a topic uses the message before", topic_pack.for_question("I still don't get it", ["explain NAT"]).topic == "nat")
part = topic_pack.pack(course_map.by_id("public_key_principles"), 2500, about="What is a trap-door one-way function?")
check("pack: of a long lesson, the sections that fit the question are sent, and the others are named", "infeasible to undo, unless you know" in part.text and "Not sent" in part.text
      and len(part.text) < 9000 and part.pictures[-1]["title"] == "Trap-door one-way functions", part.text[-600:])
check("pack: no lesson is longer than the limit", all(len(topic_pack.pack(t).text) < topic_pack.MOST + 4000 for t in topic_pack.course_guide.topics()))

# ---------- pictures inside the text ----------
handshake = topic_pack.pack(course_map.by_id("routing_to_another_subnet"))
text, shown = topic_pack.place("First.\n\nThen [[picture 1]] and so on.\n\n[[picture 9]]\n\nEnd.", handshake, "how")
check("picture: its marker stands alone on its line, one that does not exist goes", "\n\n[[picture 1]]\n\n" in text and "9" not in text and len(shown) == 1, text)
long = "It sends a frame.\n\n1. A looks at the address of B, and sees another network.\n2. A sends the frame to the router.\n3. The router makes a new frame.\n\n" \
       "**Common mistake:** thinking that the MAC address of B is on the first frame. It only works inside one network, so nobody would take the frame." + " More." * 20
text, shown = topic_pack.place(long, handshake, "how")
check("picture: forgotten by the AI, it goes after the steps", 0 < text.find("new frame.") < text.find("[[picture 1]]") < text.find("**Common"), text)
check("picture: none is added to a short answer or a calculation", topic_pack.place("Yes.", handshake, "how")[1] == [] and topic_pack.place(long, handshake, "calculate")[1] == [])
check("picture: at most two", len(topic_pack.place("[[picture 1]] [[picture 2]] [[picture 3]] [[picture 4]]", two, "")[1]) == 2)


# ---------- a whole answer, live ----------
class FakeModel(models.Models):
    """Answers with the chunks it is given: text, ("call", name, args) or an exception."""
    def __init__(self, rounds):
        self.rounds, self.asked = list(rounds), []

    def generate_content_stream(self, *, model, contents, config=None):
        self.asked.append(list(contents) if isinstance(contents, list) else [contents])
        pieces = self.rounds.pop(0)
        for i, piece in enumerate(pieces):
            if isinstance(piece, Exception):
                raise piece
            part = types.Part(text=piece) if isinstance(piece, str) else types.Part(function_call=types.FunctionCall(name=piece[1], args=piece[2]))
            yield types.GenerateContentResponse(candidates=[types.Candidate(
                content=types.Content(role="model", parts=[part]), finish_reason="STOP" if i == len(pieces) - 1 else None)])

    def generate_content(self, *, model, contents, config=None):
        self.asked.append(list(contents) if isinstance(contents, list) else [contents])
        parts = [types.Part(text="".join(self.rounds.pop(0)))]
        return types.GenerateContentResponse(candidates=[types.Candidate(content=types.Content(role="model", parts=parts), finish_reason="STOP")])


def session(*rounds, state=None, history=None):
    fake = FakeModel(rounds)
    agent.make_chat = lambda model, history=None: chats.Chat(modules=fake, model=model, config=agent.CONFIG, history=list(history or []))
    gemini_models.order = lambda light=False: ["gemini-a", "gemini-b"]
    s = agent.Session(history=history, state=state)
    s._rewrite = lambda instruction: None
    return s, fake


settings.save({"gemini_api_key": "test"})
seen = []
s, fake = session(["NAT lets a whole home ", "share one address.\n\n", "[[pict", "ure 1]]\n\n", "The router keeps a table.\n\n**Check yourself:** Two phones use port 5000. ", "What does the router do?"])
r = s.ask("What is NAT and why do we need it?", on_text=seen.append)
prompt = fake.asked[0][-1].parts[0].text
check("answer: the lesson is sent first, with the shape of the question", prompt.startswith(agent.EXCERPT_START) and "LESSON of the course" in prompt
      and tutor_rules.SHAPES["what"] in prompt)
check("live: the text grows on the page", len(seen) >= 4 and seen[-1].startswith("NAT lets") and all(len(a) <= len(b) + 14 for a, b in zip(seen, seen[1:])), seen)
check("live: no marker is shown half written", not any("[[" in t for t in seen), seen)
check("answer: its picture, its topic and its check question", r["pictures"] and r["topic"]["id"] == "nat" and r["topic"]["practice"]
      and s.check["question"].startswith("Two phones"), (r["pictures"], r["topic"], s.check))
check("answer: the chat keeps one entry for a streamed answer", len(s.chat.get_history()) == 2, len(s.chat.get_history()))
check("progress: the topic was looked at", progress.status("nat") == "seen")

fake.rounds = [["[[right]] Exactly: it gives them different outside ports."]]
seen.clear()
r = s.ask("it picks a new port for one of them", on_text=seen.append)
check("check question: the tutor is asked to grade the reply, with the course's answer", topic_pack.pack(course_map.by_id("nat")).check["answer"]
      in fake.asked[1][-1].parts[0].text and "[[right]]" in fake.asked[1][-1].parts[0].text)
check("check question: the mark is taken off and counted", r["graded"] == "right" and "[[" not in r["reply"] and "[[" not in "".join(seen)
      and progress.everything()["nat"]["right"] == 1, r["reply"])
check("check question: the buttons of the topic stay", (r["topic"] or {}).get("id") == "nat", r["topic"])
own = topic_pack.pack(course_map.by_id("nat")).check
check("check question: the course's answer only for the course's question", own["answer"] in agent.own_answer(own["question"], {"answer": own["answer"], "asked": own["question"]})
      and own["answer"] not in agent.own_answer("Window of 3, packet 1 gets lost. What is sent again?", {"answer": own["answer"], "asked": own["question"]}))
s.check = {"topic": "nat", "question": "Q?", "answer": "A"}
fake.rounds = [["[[wrong]] Almost."]]
s.ask("the router sends it to both", on_text=seen.append)
check("check question: a wrong answer puts the topic on the list", progress.status("nat") == "again" and "nat" in progress.review())
s.check = {"topic": "nat", "question": "Q?", "answer": "A"}
fake.rounds = [["DHCP gives you an address."]]
r = s.ask("What is DHCP?", on_text=seen.append)
check("check question: a new question is not graded", r["graded"] == "" and "ended with this check question" not in fake.asked[-1][-1].parts[0].text)

# a tool call in the middle: the text before it stays, and the model gets the result
s, fake = session(["Let me calculate it. ", ("call", "subnet_info", {"cidr": "192.168.10.0/26"})], ["**62 hosts**, and the broadcast address is 192.168.10.63."])
status = []
r = s.ask("How many hosts fit in 192.168.10.0/26, and what is the broadcast address?", on_text=seen.append, on_status=status.append)
check("live tools: the answer has both parts and the tool's name", "62 hosts" in r["reply"] and "Let me calculate" in r["reply"] and "subnet_info" in r["tools"], r)
check("live tools: the page says what happens", "Calculating..." in status, status)
check("live tools: the shape of a calculation", tutor_rules.SHAPES["calculate"] in fake.asked[0][-1].parts[0].text)

# a model that fails halfway: its text goes, the next model starts again with a clean chat
s, fake = session(["Half an ans", ConnectionError("gone")], ["The whole answer about BGP. " * 3])
seen.clear()
r = s.ask("What is BGP?", on_text=seen.append)
check("live: half an answer is taken back when a model fails", "" in seen and seen[-1].startswith("The whole") and r["reply"].startswith("The whole"), seen)
check("live: the next model gets no half answer", len(fake.asked[1]) == 1, len(fake.asked[1]))

# homework: nothing is shown before it was checked
s, fake = session(["Which delay grows with the size of the packet?"])
seen.clear()
r = s.ask("This is my homework: A packet of 1500 bytes goes over 3 links of 2 Mbps, each 5000 km long. Find the total end-to-end delay.", on_text=seen.append)
check("homework: no text appears early, and no lesson is sent", s.hint and seen in ([], [""]) and not r["pictures"] and r["topic"] is None, (s.hint, seen))

# the level, and a quiz that needs no AI
s, fake = session(["Short."])
s.ask("What is a VLAN?", level="exam", on_text=seen.append)
check("level: exam review reaches the tutor", tutor_rules.LEVELS["exam"] in fake.asked[0][-1].parts[0].text)
s, fake = session()
r = s.ask("quiz me on subnetting")
check("quiz: the course's own questions, without an AI", r["practice"]["topic"] == "ip_subnetting" and not fake.asked)
check("quiz: a special one is still written by the AI", not agent.wants_practice("give me a packet analysis quiz on DHCP") and not agent.wants_practice("what is a quiz"))
asked = "Draw the TCP three-way handshake"
# ---------- numbers: worked out by the app, and not left to the AI's memory (a small model calls no calculator for half of them) ----------
exact = {(name, asked): r for name, asked, r in tool_choice.calculated("Is 172.3.209.229/29 in the same subnet as 10.0.0.1/8? And 45^162 mod 91, and the inverse of 64 modulo 271?")}
check("numbers: subnets, powers and inverses are worked out before the AI is asked", exact[("subnet_info", "172.3.209.229/29")]["broadcast_address"] == "172.3.209.231"
      and exact[("subnet_info", "10.0.0.1/8")]["network_address"] == "10.0.0.0" and exact[("modular_power", "45^162 mod 91")]["result"] == 64
      and exact[("modular_inverse", "the inverse of 64 mod 271")]["inverse"] == 72, exact)
check("numbers: nothing is worked out for a question without them, or with impossible ones", not any(tool_choice.calculated(q) for q in ("What is a /24 network?", "What is NAT?", "slides 3/4", "the host 300.1.1.1/99")))
for q, tool in (("How long does it take to put a 1500-byte packet on a 10 Mbps link?", "delay_calculation"), ("What is the Internet checksum of 82E2 and C446?", "internet_checksum_calculate"),
                ("Links: u-v 2, u-w 8, v-z 5. What is the cheapest path from u to z?", "dijkstra_shortest_paths")):
    check(f"numbers: {q!r} needs a calculator", tool in tool_choice.needed(q), tool_choice.needed(q))
began = time.time()
for long in ("path a-b 1 " * 9000, "delay 1500 bytes " * 6000, "checksum 82E2 " * 7000, "2^" * 40000, "1" * 90000, "inverse of " * 9000, "10.0.0.1/" * 9000, "a " * 50000 + "path"):
    tool_choice.needed(long), tool_choice.calculated(long)
check("numbers: a very long message is read in a moment", time.time() - began < 3, time.time() - began)
for q in ("What is the propagation delay?", "Why does UDP have a checksum?", "Explain the shortest path algorithm", "Why is the header checksum 16 bits?"):
    check(f"numbers: {q!r} needs none", not tool_choice.needed(q), tool_choice.needed(q))

check("drawing: when no tool made one, the lesson's own picture stands there", tool_choice.plain_drawing(asked)
      and len(topic_pack.place("SYN, SYN-ACK, ACK.", topic_pack.for_question(asked), "draw")[1]) == 1)
check("drawing: never a ready picture for the student's own values", not any(tool_choice.plain_drawing(q) for q in ("Draw a network with 5 routers", "What is NAT?", "draw 10.0.0.0/8 split")))
check("quiz: as many questions as the student asks for", [agent.how_many(t) for t in ("Quiz me on subnetting with 3 questions", "give me ten hard questions about CRC", "امتحني 4 أسئلة عن NAT", "quiz me on 802.11", "give me 50 practice questions")] == [3, 10, 4, 5, 20])
state = agent.Session(state={"check": {"topic": "nat", "question": "Q?", "answer": "A"}}).state()
check("state: an open check question survives a restart", state["check"]["topic"] == "nat")

print("all passed" if not failed else f"{failed} failed")
sys.exit(1 if failed else 0)
