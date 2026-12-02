"""Checks that a drawing or animation shows the topic being discussed.

"Animate that one" after a question about Go-Back-N once made a general sliding-window
animation. Every drawing tool (and every kind of draw_explainer) belongs to topics. The
topic of a message comes from its own words; for "it" or "that one", from the topic
the last answer starts with, then from the messages it continues. A drawing of another
known topic is refused and the AI is told which drawings fit. A drawing that belongs to
no topic (a topology, a header) is never refused, and neither is a second try.
"""
import contextvars
import functools
import inspect
import re

# topic: (its words, the drawings that show it)
TOPICS = {
    "go-back-n": (r"go[\s-]*back[\s-]*n\b|\bgbn\b", {"explainer:go_back_n"}),
    "selective repeat": (r"selective[\s-]*repeat", {"explainer:selective_repeat"}),
    "stop-and-wait": (r"stop[\s-]*and[\s-]*wait|\brdt\s*3", {"explainer:stop_and_wait"}),
    "sliding window": (r"sliding[\s-]*window|pipelin", {"animate_sliding_window", "explainer:go_back_n",
                                                        "explainer:selective_repeat", "explainer:stop_and_wait"}),
    "dijkstra": (r"dijkstra|link[\s-]*state|shortest[\s-]*path", {"animate_dijkstra", "explainer:dijkstra_table"}),
    "distance vector": (r"distance[\s-]*vector|bellman", {"explainer:distance_vector"}),
    "handshake": (r"handshake|\bsyn\b|connection (?:setup|establishment)", {"animate_message_exchange",
                                                                           "draw_sequence_diagram"}),
    "message exchange": (r"\b(?:dns|dhcp|arp|smtp)\b|request and response", {"animate_message_exchange",
                                                                              "draw_sequence_diagram"}),
    "http": (r"\bhttp\b|persistent", {"animate_message_exchange", "draw_sequence_diagram",
                                      "explainer:http_response_time"}),
    "store-and-forward": (r"store[\s-]*and[\s-]*forward|packet flow|packets? (?:travel|move)",
                          {"animate_packet_flow"}),
    "encapsulation": (r"encapsulat|protocol stack|headers? (?:are )?added", {"explainer:encapsulation"}),
    "congestion": (r"congestion|slow[\s-]*start|cwnd|\breno\b|\btahoe\b|\baimd\b", {"explainer:tcp_congestion"}),
    "rtt": (r"estimated\s*rtt|dev\s*rtt|timeout\s*interval", {"explainer:tcp_rtt"}),
    "crc": (r"\bcrc\b|cyclic redundancy", {"explainer:crc"}),
    "checksum": (r"checksum", {"explainer:internet_checksum"}),
    "prefix": (r"longest[\s-]*prefix|forwarding table lookup", {"explainer:longest_prefix_match"}),
    "fragmentation": (r"fragment", {"explainer:ip_fragmentation"}),
    "ip address": (r"\bsubnet|\bcidr\b|ip address|\bmask\b", {"explainer:ip_address", "draw_topology"}),
    "switch learning": (r"self[\s-]*learn|switch (?:table|learn)", {"explainer:switch_learning"}),
    "aloha": (r"aloha", {"explainer:aloha"}),
    "circuit switching": (r"circuit[\s-]*switch", {"explainer:packet_vs_circuit"}),
    "caesar": (r"caesar|قيصر", {"explainer:caesar"}),
    "vigenere": (r"vigen", {"explainer:vigenere"}),
    "playfair": (r"playfair", {"explainer:playfair"}),
    "rail fence": (r"rail[\s-]*fence", {"explainer:rail_fence"}),
    "transposition": (r"transposition", {"explainer:row_transposition"}),
    "vernam": (r"vernam|one[\s-]*time[\s-]*pad", {"explainer:vernam"}),
    "euclid": (r"euclid|\bgcd\b", {"explainer:gcd", "explainer:extended_euclid", "explainer:modular_inverse"}),
    "inverse": (r"inverse", {"explainer:modular_inverse", "explainer:extended_euclid", "explainer:gf2n_inverse"}),
    "modular power": (r"square[\s-]*and[\s-]*multiply|\d+\s*\^\s*\d+\s*mod", {"explainer:modular_power"}),
    "miller-rabin": (r"miller|rabin", {"explainer:miller_rabin"}),
    "crt": (r"chinese remainder|\bcrt\b", {"explainer:chinese_remainder"}),
    "finite field": (r"\bgf\s*\(|galois|finite field", {"explainer:gf2n_multiply", "explainer:gf2n_inverse"}),
}
_COMPILED = {name: re.compile(words, re.I) for name, (words, _) in TOPICS.items()}
OWNERS = {}                                      # drawing -> the topics it belongs to
for _name, (_, _drawings) in TOPICS.items():
    for _drawing in _drawings:
        OWNERS.setdefault(_drawing, set()).add(_name)

_POINTS = re.compile(r"\b(?:it|that|this|those|them|one|same)\b|^\W*(?:now |ok |and |please )*(?:animate|draw)\W*$"
                     r"|هاد|هاي|هذا|هذه", re.I)
# "the second one": which of the topics named before, in their order
_ORDINALS = [(re.compile(p, re.I), i) for p, i in [
    (r"\b(?:first|former)\b|الأول|الاول", 0), (r"\bsecond\b|التاني|الثاني", 1), (r"\bthird\b|الثالث|التالت", 2),
    (r"\b(?:last|latter)\b|الأخير|الاخير", -1)]]
_expected = contextvars.ContextVar("expected_drawing", default=None)


def topics_in(text, first=False, general=True):
    """The topics a text names, in their order (first=True: only the one it names first).
    general=False: "sliding window" is left out next to a protocol that it is part of
    (for "the second one"; a message that asks for the sliding window gets it)."""
    places = []
    for name, pattern in _COMPILED.items():
        match = pattern.search(text or "")
        if match:
            places.append((match.start(), name))
    found = [name for _, name in sorted(places)]
    if not general and len(found) > 1 and "sliding window" in found:
        found.remove("sliding window")
    return found[:1 if first else None]


def _picked(question, last_answer, linked):
    """The topic that "the second one" (first, last...) points at, or None."""
    for pattern, index in _ORDINALS:
        if pattern.search(question):
            for text in (*reversed(list(linked)), last_answer[:600]):    # the student's own words first
                topics = topics_in(text, general=False)
                if len(topics) > 1 and -len(topics) <= index < len(topics):
                    return topics[index]
    return None


def expect(question, last_answer="", linked=()):
    """Note the topics of this message, for the drawing tools."""
    topics = topics_in(question)
    if not topics and (picked := _picked(question, last_answer, linked)):
        topics = [picked]
    elif not topics and _POINTS.search(question):
        topics = topics_in(last_answer[:400], first=True) or topics_in(" ".join(linked))
    _expected.set({"topics": set(topics), "refused": 0} if topics else None)


def which(tool, arguments):
    return f"explainer:{arguments.get('kind')}" if tool in ("draw_explainer", "animate_explainer") else tool


def problem(drawing, topics):
    """Why this drawing does not fit these topics, or None."""
    owners = OWNERS.get(drawing)
    if not owners or owners & topics:
        return None
    fitting = sorted({d for t in topics for d in TOPICS[t][1]})
    shown = ", ".join(d.replace("explainer:", "draw_explainer/animate_explainer with kind=") for d in fitting)
    return (f"This message is about {', '.join(sorted(topics))}, but this drawing shows {', '.join(sorted(owners))}. "
            f"Use one of these instead: {shown}.")


def checked(func):
    """Wrap a drawing tool: a drawing of another topic is refused once."""
    signature = inspect.signature(func)

    @functools.wraps(func)
    def tool(*args, **kwargs):
        expected = _expected.get()
        if expected and not expected["refused"]:
            wrong = problem(which(func.__name__, signature.bind(*args, **kwargs).arguments), expected["topics"])
            if wrong:
                expected["refused"] += 1
                print(f"  (drawing check: {wrong})", flush=True)
                return {"error": "Nothing was made. " + wrong}
        return func(*args, **kwargs)
    return tool
