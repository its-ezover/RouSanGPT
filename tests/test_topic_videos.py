"""Checks of the fixes found by the "IP Subnetting" video (13:08, correct but too long) and
the "How DNS Works" video (7:20, wrong slides), made for any topic: no padding, every scene on the topic, slides from the topic's own section, the DNS key
facts, and reply arrows in message exchanges.

    python tests/test_topic_videos.py

No Gemini and no internet: the course's headings and slides are made up here. Exit code
0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-topic-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import course_facts  # noqa: E402
import knowledge  # noqa: E402
import teaching_style  # noqa: E402
import topic_scope  # noqa: E402
import video_beats  # noqa: E402
import video_rules  # noqa: E402
import video_tools  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    if not ok:
        failed += 1
    print(("PASS  " if ok else "FAIL  ") + name)


def scene(**fields):
    data = {**video_tools._BLANK_SCENE, "title": "t", "bullets": [], "narration": "n.", "diagram_type": "none",
            **fields}
    return video_tools.Scene.model_validate(data)


def board(*scenes, **fields):
    return video_tools.Storyboard(video_title="v", scenes=list(scenes), **fields)


def B(sentence, step=-1):
    return video_tools.Beat(sentence=sentence, step=step, mood="calm", point_at="", on_word="", effect="")


DNS = video_beats.video_about("How DNS works")

# ---------- 2. padding, for any topic ----------
for sentence, why in [
        ("Think of a hostname as a friendly contact name on your phone.", "analogy"),
        ("Each header acts like an envelope with instructions.", "analogy"),
        ("Routers would crash under the load.", "consequence"),
        ("Broadcast storms would slow down every computer.", "consequence"),
        ("Without this organization, naming conflicts would break how we navigate the web today.", "consequence"),
        ("Your computer or phone is a host, which is any device connecting to a network.", "defines 'host'"),
        ("Routers are network devices that forward packets.", "defines 'router'"),
        ("Protocols are agreed-upon rules that computers follow.", "defines 'protocol'"),
        ("An IP packet is a digital data container labeled with addresses.", "defines 'packet'")]:
    check(f"padding: {why}: {sentence[:50]}", video_beats.padding_reason(sentence, None, DNS) != "")
for sentence in ["DNS runs over UDP on port 53.", "The root server tells the local server to ask the .edu TLD server.",
                 "A DNS server is a program that answers name queries.", "The router is the next hop.",
                 "Protocols like TCP and UDP carry the query.", "The server replies with the IP address."]:
    check(f"padding: a real sentence stays: {sentence[:50]}", video_beats.padding_reason(sentence, None, DNS) == "")
check("padding: an IP address may be defined in a video about IP addresses (subnetting)",
      video_beats.padding_reason("An IP address is a 32-bit number written as 4 octets.", None,
                                 video_beats.video_about("IP subnetting")) == "")
whys = ["Without this step, the network would not know where your request belongs.",
        "This is important because every lookup starts here.", "The resolver asks the root."]
check("padding: one 'why it matters' a scene, the second one goes",
      [k for k, _ in video_beats.padding(whys, None, DNS)] == [1])
check("padding: a key fact is never padding",
      video_beats.padding(["Routers would crash without the 1.5 Mbps link."], None, DNS,
                          keep=lambda x: "1.5" in x) == [])
_saved_lines = video_beats.slide_text_lines
video_beats.slide_text_lines = lambda sc: [{"text": "DNS is like a phone book for the Internet"}]
check("padding: an analogy the scene's own slide makes may be said",
      video_beats.padding_reason("DNS works like a phone book for the internet.",
                                 scene(diagram_type="course_slide", slide_file="c.pptx", slide_number=3), DNS) == "")
video_beats.slide_text_lines = _saved_lines
kept = video_beats.without_padding([B("Think of DNS as a phone book.", 0), B("The host asks the local DNS server."),
                                    B("Routers would crash.", 1)], None, DNS)
check("padding: a step's padding sentence hands the step to the next sentence; a step's only sentence stays",
      [(b.sentence, b.step) for b in kept] == [("The host asks the local DNS server.", 0), ("Routers would crash.", 1)])
check("padding: the video rules are in the script prompt, the beats prompt and the lesson prompt",
      "VIDEO RULES" in video_tools._script_rules("DNS")
      and "VIDEO RULES" in video_beats.beats_prompt("DNS", [scene()], "detailed")
      and "reminder of at most 2 sentences" in video_tools.LESSON_PROMPT)
check("padding: the beats prompt no longer asks for an everyday comparison",
      "everyday\n  comparison helps" not in video_beats.BEATS_PROMPT
      and "with an everyday comparison" not in video_beats.BEATS_PROMPT)
check("padding: basic words and analogies are said in the teaching rules for videos",
      "packet, protocol, router, switch, host" in " ".join(video_rules.VIDEO_RULES.split()))
padded = board(scene(title="i", narration="What is DNS? It maps names to addresses."),
               scene(title="DNS hierarchy", narration="The root servers sit at the top. Think of them as a phone book. "
                                                      "Routers would crash without them."),
               scene(title="s", narration="DNS maps names. It runs on UDP."))
check("padding: no_padding leaves it out of the script",
      video_tools.no_padding("DNS", padded).scenes[1].narration == "The root servers sit at the top.")

# ---------- 6. every request gets its reply arrow ----------
fwd = scene(diagram_type="anim_message_exchange", sequence_participants=["Client", "Router", "DNS Server"],
            sequence_messages=["Client -> Router: ARP Request", "Router -> Client: ARP Reply",
                               "Client -> Router: DNS Query", "Router -> DNS Server: Forwarded Query"])
got = video_rules.with_replies(board(scene(), fwd, scene())).scenes[1].sequence_messages
check("replies: a forwarded query is answered back along its path",
      got[4:] == ["DNS Server -> Router: Reply", "Router -> Client: DNS reply"])
hand = scene(diagram_type="sequence", sequence_participants=["Client", "Server"],
             sequence_messages=["Client -> Server: SYN", "Server -> Client: SYNACK", "Client -> Server: ACK"])
check("replies: an exchange that is answered is left as it is",
      video_rules.with_replies(board(hand)).scenes[0].sequence_messages == hand.sequence_messages)
check("replies: the app's DNS exchange answers every query",
      video_rules.unanswered(video_tools.SEQUENCES["dns"][3]) == [])
check("replies: force_pictures adds them to any storyboard",
      len(video_tools.force_pictures(board(scene(), fwd, scene())).scenes[1].sequence_messages) == 6)

# ---------- 3 and 4. the topic, its section and its slides (a made-up course) ----------
knowledge.SOURCES["slides"] = ["Chapter_2_test.pptx", "Chapter_4_test.pptx", "Chapter_6_test.pptx"]
topic_scope._cache.clear()
topic_scope._cache["headings"] = [
    ("Networks", 2, "Web caches (proxy servers)"), ("Networks", 2, "DNS: the Domain Name System"),
    ("Networks", 2, "DNS hierarchy"), ("Networks", 2, "DNS name resolution: iterated and recursive queries"),
    ("Networks", 2, "DNS records and messages"), ("Networks", 4, "IP addressing: introduction"),
    ("Networks", 4, "Subnets"), ("Networks", 4, "CIDR: Classless InterDomain Routing"),
    ("Networks", 4, "How does a host get an IP address: DHCP"), ("Networks", 4, "DHCP client-server scenario"),
    ("Networks", 4, "Hierarchical addressing and the subnet part"), ("Networks", 1, "Encapsulation"),
    ("Networks", 4, "IP datagram format"), ("Networks", 4, "IP fragmentation"), ("Networks", 4, "The IP protocol"),
    ("Networks", 6, "A day in the life of a web request: using DNS"), ("Networks", 4, "IP addresses: ICANN")]
topic_scope._cache["Chapter_2_test.pptx"] = [
    (10, "Web caches", "Web caches proxy server"), (11, "DNS: services, structure", "DNS hostname to IP address"),
    (12, "DNS: a distributed, hierarchical database", "root TLD authoritative"),
    (13, "DNS name resolution: iterated query", "cis.poly.edu gaia.cs.umass.edu"),
    (14, "DNS records", "DNS: distributed database storing resource records (RR). RR format: (name, value, type, ttl). "
                        "type=A: name is hostname, value is IP address. type=NS: name is domain, value is hostname of "
                        "authoritative name server. type=CNAME: name is alias. type=MX: value is name of mail server")]
topic_scope._cache["Chapter_4_test.pptx"] = [
    (46, "Subnets", "subnet part host part"), (50, "IP addressing: CIDR", "subnet portion of address; x bits in subnet "
                                                                           "portion"),
    (52, "DHCP: Dynamic Host Configuration Protocol", "host gets IP address"),
    (60, "DHCP: Wireshark output", "subnet mask, subnet mask"), (67, "IP addressing: the last word", "ICANN manages DNS")]
topic_scope._cache["Chapter_6_test.pptx"] = [(114, "A day in the life: using DNS", "A day in the life using DNS: the "
                                               "DNS query is put in a UDP segment, in an IP datagram, in an Ethernet "
                                               "frame; the day in the life query goes to the DNS server and the reply "
                                               "comes back")]
check("topic: DNS is a chapter 2 topic, subnetting a chapter 4 one",
      topic_scope.topic_chapter("How DNS works") == 2 and topic_scope.topic_chapter("explain IP subnetting") == 4)
check("topic: 'ip' says little (many headings), 'subnetting' says it",
      topic_scope.topic_stems("explain IP subnetting") == {"subnet"})
check("section: DNS uses chapter 2's DNS slides, never the chapter 4 ICANN or chapter 6 'day in the life' slides",
      topic_scope.section_slides("How DNS works") == {("Chapter_2_test.pptx", n) for n in (11, 12, 13, 14)})
check("section: subnetting has the Subnets and CIDR slides, never the DHCP ones (even one that says 'subnet mask')",
      topic_scope.section_slides("explain IP subnetting") == {("Chapter_4_test.pptx", 46), ("Chapter_4_test.pptx", 50)})
encaps = scene(title="Digital Containers and Paths", bullets=["Data travels inside containers"],
               narration="Each layer adds a header. The link layer adds a frame header. Bits go over the wire.")
icann = scene(title="What You Need to Know First", bullets=["Hosts and Network Applications"],
              narration="ICANN gives out addresses. ICANN also runs the top level DNS servers. It settles disputes. "
                        "Names have one owner.")
dhcp = scene(title="Getting an address with DHCP", bullets=["Discover, offer, request, ACK"],
             narration="A new host sends a DHCP discover. The server offers an address. The host requests it.")
hier = scene(title="Who knows which name", bullets=["Root, TLD, authoritative"],
             narration="The root servers point to the TLD servers. The DNS hierarchy has 3 levels.")
check("on topic: an encapsulation or ICANN scene is not about DNS; a hierarchy scene is",
      not topic_scope.on_topic(encaps, "How DNS works") and not topic_scope.on_topic(icann, "How DNS works")
      and topic_scope.on_topic(hier, "How DNS works"))
check("on topic: a DHCP scene is not about subnetting", not topic_scope.on_topic(dhcp, "explain IP subnetting"))
dns_board = board(scene(title="i"), encaps, hier, icann, scene(title="s"))
problems = video_rules.check_storyboard(dns_board, "", "How DNS works")
check("on topic: the check asks the AI to fix the off-topic scenes (2 and 4)",
      sorted(i for i, kind, _ in problems if kind == video_rules.TOPIC) == [2, 4])
check("on topic: a whole-chapter video is not checked this way",
      not [p for p in video_rules.check_storyboard(dns_board.model_copy(update={"chapter": "Networks 2"}), "",
                                                   "How DNS works") if p[1] == video_rules.TOPIC])
left = video_tools.only_on_topic("How DNS works", dns_board.model_copy(update={"predict_before": 3,
                                                                                "predict_question": "q?",
                                                                                "predict_answer": "a."}))
check("on topic: what is still off topic is left out (the Predict question follows its scene)",
      [s.title for s in left.scenes] == ["i", "Who knows which name", "s"] and left.predict_before == 2)

_saved_fit = video_tools.slide_match
video_tools.slide_lines.lines = lambda name, n, read_pictures=False: [
    {"text": t} for t in next((x[1:] for x in topic_scope._deck(name) if x[0] == int(n)), ("", ""))]
slid = board(scene(title="i"),
             scene(title="DNS records and their types", bullets=["A, NS, CNAME, MX records"], diagram_type="course_slide",
                   slide_file="Chapter_4_test.pptx", slide_number=67,
                   narration="DNS records have a name, a value, a type and a ttl."),
             scene(title="A day in the life using DNS", bullets=["the query in UDP"], diagram_type="course_slide",
                   slide_file="Chapter_6_test.pptx", slide_number=114,
                   narration="The DNS query goes in a UDP segment. The day in the life ends with the reply."),
             scene(title="ICANN", bullets=["who gives addresses"], diagram_type="course_slide",
                   slide_file="Chapter_4_test.pptx", slide_number=67, narration="ICANN gives addresses."),
             scene(title="s"))
own = video_tools.own_section_slides("How DNS works", slid).scenes
check("slides: a scene on another chapter's slide gets its own section's slide that fits",
      (own[1].slide_file, own[1].slide_number) == ("Chapter_2_test.pptx", 14))
check("slides: one slide from elsewhere stays when the scene is about exactly what it shows",
      (own[2].slide_file, own[2].slide_number) == ("Chapter_6_test.pptx", 114))
check("slides: no fitting slide in the section: bullets instead", own[3].diagram_type == "none")
check("slides: the prompt marks a slide of another section",
      "[ANOTHER SECTION]" in video_tools._slides_text([("Chapter_6_test.pptx", 114, "day in the life")], "How DNS works")
      and "[ANOTHER SECTION]" not in video_tools._slides_text([("Chapter_2_test.pptx", 13, "iterated")],
                                                               "How DNS works"))

# ---------- 5. the DNS key facts ----------
entry = course_facts.key_facts("explain DNS") or {}
names = " ".join(m["name"] for m in entry.get("must_cover") or [])
check("dns: the key facts cover the hierarchy, iterated vs recursive, caching with TTL and the records",
      all(w in names for w in ("hierarchy", "iterated and recursive", "TTL", "A, NS, CNAME, MX")))
check("dns: UDP port 53 and hostnames to IP addresses are facts it must say",
      {f["name"] for f in entry.get("facts") or []} == {"DNS maps hostnames to IP addresses", "DNS runs over UDP, port 53"})
seq_need = next(m for m in entry["must_cover"] if m.get("picture"))
_, _, _parties, _messages, _ = video_tools.SEQUENCES["dns"]
drawn = scene(title="Iterated query", diagram_type="sequence", sequence_participants=list(_parties),
              sequence_messages=list(_messages))
check("dns: iterated vs recursive is drawn as the message exchange host, local DNS, root, TLD, authoritative and back",
      drawn.sequence_participants[0] == "cis.poly.edu"
      and drawn.sequence_messages[-1] == "Local DNS -> cis.poly.edu: 128.119.245.12"
      and course_facts.shows(drawn, seq_need["picture"]))
check("dns: a long exchange says one sentence per arrow",
      video_beats.one_an_arrow(drawn)
      and "ONE sentence per arrow" in video_beats.beats_prompt("DNS", [drawn], "detailed")
      and not video_beats.one_an_arrow(hand))
check("subnetting: its foundations are a 2-sentence reminder that says every part",
      all(course_facts.said(m, " ".join(m.get("remind") or []))
          for m in course_facts.key_facts("IP subnetting")["must_cover"] if m.get("place") == "start"))

# ---------- the one rule file (video_rules.py) ----------
import animation_tools  # noqa: E402
import inspect  # noqa: E402

check("rules: one file holds them: the old copies are gone",
      not (ROOT / "video_check.py").exists() and not hasattr(teaching_style, "VIDEO_RULES")
      and video_beats.BEATS_PROMPT is video_rules.BEATS_PROMPT and video_beats.FILLER is video_rules.FILLER
      and "def _script_rules" in inspect.getsource(video_rules) and "def _script_rules" not in
      (ROOT / "video_tools.py").read_text())
check("rules: every rule of the policy is in the index, with what it is for and its check",
      {r[0] for r in video_rules.RULES} >= {"length", "pictures", "numbers", "key facts", "why", "analogies",
                                            "consequences", "basic words", "read numbers", "slide questions",
                                            "how it is made", "predict", "pause and think", "no repeats", "subject",
                                            "captions", "zoom", "labels"} and all(r[1] and r[3] for r in video_rules.RULES))
check("rules: no length limit and no minimum of pictures in the prompt",
      "no time limit" in video_rules.VIDEO_RULES and "bullets alone" not in video_tools._script_rules("DNS")
      and "no scene needs a picture" in video_tools._script_rules("DNS")
      and "the FACT wins" in video_tools._script_rules("DNS"))
why = ["DNS turns names into addresses.", "Without this, you would have to remember numbers.",
       "This matters because people remember names better.", "The root servers know the TLD servers.",
       "Without them, a resolver would not know where to start."]
check("rules: one 'why' per idea: a second one for the same fact goes, a new fact may have its own",
      [k for k, _ in video_rules.padding(why, None, DNS)] == [2])
check("rules: 'This is important because...' or a scene that opens with 'It is' has no subject",
      video_rules.subjectless(["It is a database.", "DNS maps names.", "This is important because names change.",
                               "Root servers and TLD servers answer.", "These are the top levels."])
      == ["It is a database.", "This is important because names change."])
check("rules: the storyboard check asks for a subject",
      any("no subject" in p for _, _, p in video_rules.check_storyboard(
          board(scene(title="i"), scene(title="m", narration="It is a hierarchy of servers. Root servers answer "
                                                             "first. " * 12), scene(title="s")))))
check("rules: a message label is never under 16 px at 720p (it goes on 2 lines instead)",
      animation_tools.message_label_least(True) * video_rules.ANIM_CARD_SCALE >= video_rules.MESSAGE_LABEL_PX
      and animation_tools._two_lines("1. Local DNS asks the TLD server") == ["1. Local DNS asks", "the TLD server"])
check("rules: a caption is cut into pieces of at most 2 lines",
      inspect.signature(video_tools.caption_pieces).parameters["lines"].default == video_rules.CAPTION_LINES == 2)

video_tools.REQUEST.set("")

print("\nall passed" if not failed else f"\n{failed} failed")
sys.exit(1 if failed else 0)
