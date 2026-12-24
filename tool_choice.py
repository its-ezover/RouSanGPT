"""Which tools a question needs.

Sending every tool costs about 10,000 tokens per request, so a question gets the tools
of its subject (networks, cryptography or both). When the choice is wrong, the AI calls
more_tools_needed, and the question is asked again with every tool.

needed() is the other side: a question that clearly needs a tool ("encrypt NETWORK with
key 3", "animate ..."). When the answer came without one, it is asked once more.
"""
import contextvars
import json
import re

from app_paths import PHONE

_CRYPTO = re.compile(
    r"crypto|cipher|encrypt|decrypt|plaintext|caesar|affine|vigen|playfair|\bhill\b|vernam|one[- ]time pad|\bxor\b"
    r"|rail ?fence|transposition|substitution|frequency analysis|letter frequenc|feistel|\b(?:des|aes|rsa|s-?box)\b"
    r"|diffie|\bkey ?space|brute|block size|\bmod(?:ulo|ular|ulus)?\b|congruen|inverse|euclid|\bgcd\b|euler|fermat"
    r"|totient|\bprimes?\b|primality|miller|rabin|remainder theorem|\bcrt\b|primitive root|discrete log|factor(?:i[sz]|s\b)"
    r"|polynomial|finite field|galois|\bgf\s*\(|\bz_?\d+\b|\brings?\b|abelian"
    r"|تشفير|شفر|قيصر|مفتاح|معكوس|باقي القسمة|أولي|اولي|متعددة الحدود|فك التشفير", re.I)
_NETWORKS = re.compile(
    r"network|router|routing|switch|subnet|\bip(?:v\d)?\b|\b(?:tcp|udp|dns|dhcp|http|arp|nat|ospf|bgp|rip|icmp|mac|crc"
    r"|rtt|lan|vlan|mpls|csma|aloha|cidr)\b|packet|checksum|dijkstra|distance vector|bellman|link|delay|bandwidth"
    r"|throughput|protocol|segment|datagram|frame|ethernet|window|go[- ]back|selective|congestion|slide|chapter"
    r"|شبك|راوتر|سلايد|شابتر|بروتوكول|\d+\.\d+\.\d+\.\d+|/\d\d\b", re.I)
# the word "NETWORK" as the text to encrypt is not about networks
_QUOTED = re.compile(r"\b[A-Z]{3,}\b(?=.*(?:key|shift|بمفتاح|مفتاح))|\b(?:encrypt|decrypt|شفرلي|شفر)\s+\S+")

_asked = contextvars.ContextVar("more_tools_asked", default=None)


def subject(texts):
    """'networks', 'crypto' or 'both', from the question and what it continues."""
    text = " \n ".join(texts)
    crypto = bool(_CRYPTO.search(text))
    networks = bool(_NETWORKS.search(_QUOTED.sub(" ", text) if crypto else text))
    if crypto:
        return "both" if networks else "crypto"
    return "networks" if networks else "both"    # not clear: everything


def more_tools_needed(reason: str) -> dict:
    """Call this when the question needs a calculation, cipher, number theory or drawing
    tool that you do not have now. The app then asks the question again with ALL tools.
    Never do such a calculation in your head instead. reason: what you need."""
    if _asked.get() is not None:
        _asked.get().append(reason)
    return {"ok": "The app will ask again with all tools. Write nothing else now."}


def start():
    _asked.set([])


def asked():
    return bool(_asked.get())


# ---------------------------------------------------------------- a tool is clearly needed

_ANIMATIONS = {"animate_explainer", "animate_message_exchange", "animate_packet_flow", "animate_sliding_window",
               "animate_dijkstra", "show_animation", "create_video"}
_VIDEOS = {"create_video", "make_video_from_plan", "change_video_plan", "redo_scene"}
if PHONE:                                        # no video files on a phone: an animation is the answer to "make a video"
    _ANIMATIONS = _VIDEOS = _ANIMATIONS - _VIDEOS
_DRAWINGS = {"draw_explainer", "draw_sequence_diagram", "draw_topology", "draw_packet_header"}
MAKES_PICTURES = _ANIMATIONS | _VIDEOS | _DRAWINGS
_NEEDED = [(re.compile(pattern, re.I if flags else 0), tools) for pattern, flags, tools in [
    (r"^\W*(?:please |can you |could you |now |ok |and )*animate\b|(?:اعمل|اعملي|اعمللي|بدي)\w*\s+(?:أنيميشن|انيميشن)"
     r"|^\W*(?:حرك|حركلي)\b", True, _ANIMATIONS),
    (r"^\W*(?:please |can you |could you |now |ok |and )*draw\b|^\W*(?:ارسم|ارسملي)\b", True, _DRAWINGS | _ANIMATIONS),
    # "make a 3-scene video about UDP": a plan written as text has no Make video button
    (r"\b(?:make|create|generate|produce|render|record)\b[^.?!\n]{0,60}\bvideos?\b"
     r"|(?:اعمل|اعملي|اعمللي|سوي|سويلي|بدي|ابعتلي)\w*\s+(?:\S+\s+){0,2}(?:فيديو|مقطع)", True, _VIDEOS),
]]
_CIPHERS = [(re.compile(name, re.I), tool) for name, tool in [
    (r"caesar|قيصر", "caesar_cipher"), (r"affine", "affine_cipher"), (r"vigen|فيجنر", "vigenere_cipher"),
    (r"playfair|بلايفير", "playfair_cipher"), (r"\bhill\b", "hill_cipher"),
    (r"rail ?fence", "rail_fence_cipher"), (r"vernam|one[- ]time pad", "vernam_xor")]]
_DO = re.compile(r"\b(?:en|de)crypt\b|\b(?:en|de)cipher\b|شفرلي|شفر(?:ها)?\b|فك", re.I)
_AGAIN = re.compile(r"^\W*(?:and |now |ok |what about |طيب |و\s*|هسا )*(?:with |shift |key |بمفتاح |مفتاح |\s|و)*\d+\W*$", re.I)
_CRC = re.compile(r"\bcrc\b" + r"(?=.*\b[01]{4,}\b)", re.I)


# questions with numbers in them that a small model likes to answer from its head: a word, and enough numbers of the right kind.
# (Counted one after the other. One big pattern for all of it needed minutes for a long message.)
_CALCULATE = [(re.compile(word, re.I), [(re.compile(number, re.I), least) for number, least in numbers], tools) for word, numbers, tools in [
    (r"\bchecksum\b", [(r"\b(?:0x)?(?=[a-f]{0,3}\d)[0-9a-f]{4}\b|\b[01]{8,}\b", 2)], {"internet_checksum_calculate", "internet_checksum_verify"}),
    (r"\bdelay\b|\bhow long\b", [(r"\d[\s-]?(?:bits?|bytes?|[kmg]?b)\b", 1), (r"\d\s?[kmg]?(?:bps|bit/s|b/s)\b", 1)], {"delay_calculation"}),
    (r"\bpaths?\b|\bdijkstra\b|\broutes?\b|\brouting\b", [(r"\b[a-z]\d?\s?[-–]\s?[a-z]\d?\s?[:=(]?\s?\d", 3)],
     {"dijkstra_shortest_paths", "animate_dijkstra", "draw_explainer", "animate_explainer"}),
]]
def calculated(question):
    """Numbers that can be read straight from the question are worked out before the AI is asked, so that it only has to
    explain them: [(tool, what was asked, result)]. A small model often forgets to call the calculator, and with a big one it
    saves a request (Google gives 20 a day for free to its strong models)."""
    import calc_steps
    out = []
    for name, asked, inputs in calc_steps.read(question):
        try:
            result = calc_steps.result(name, inputs)
        except Exception:
            continue
        if isinstance(result, dict) and "error" not in result:
            out.append((name, asked, result))
    return out


_WANTS_MORE = re.compile(r"\b(?:quiz|test me|exam|practi[cs]e|exercises?|video|animat\w*|draw|calculator|slides?|chapter)\b|\b(?:show|make|give|with|see|create)\b[^.?!\n]{0,40}\b(?:picture|diagram|image|figure)"
                         r"|كويز|اختبر|امتحان|تمرين|تمارين|فيديو|ارسم|رسمة|سلايد|شابتر", re.I)


def few(question, kind, done, must):
    """The names of the tools that a small model gets for this question, or None: those of the subject. The description of
    every tool has to be read before the first word of the answer: 65 to 77% of all the text, minutes on a weak computer.
    kind: tutor_rules.kind. done: calculated(question). must: needed(question)."""
    if must:
        return set(must)
    if done and kind == "calculate":
        return set()
    if kind in ("what", "how", "why", "compare", "yes", "more", "confused", "simpler") and not _WANTS_MORE.search(question) and (done or not re.search(r"\d{2}", question)):
        return set()                             # an explanation: the lesson and the course's words are in the message
    return None


STEPS_NOTE = ("The app adds the exact steps under your answer. So write only: the result in bold, then at most four sentences about the idea of the way (why it works). "
              "No calculation of your own, no list of steps, no table and no intermediate results.")
FEW_NOTE = ("TOOLS NOW: {tools}. The lesson, the excerpts and the calculators' results that you need are already in the message, so write the answer "
            "now. Only when the question needs a calculation that is not there, call more_tools_needed. Never call a tool that was not sent.")


def as_text(results):
    """The results for the AI, at the top of the course material."""
    if not results:
        return ""
    # (without the calculator's steps: the app shows them, and a small model copies them with mistakes)
    results = [(name, asked, {k: v for k, v in result.items() if k not in ("steps", "division_steps", "table", "exponent_in_binary", "shortcut", "t1_from_table")})
               for name, asked, result in results]
    return ("EXACT RESULTS of the app's calculators for this message. They are right: use them, copy them exactly, and tell the "
            "student what they mean. The app itself shows the exact steps under your answer: do not write out the calculation. Say the result first, "
            "then explain in a few sentences how one gets there, and why it works like that.\n"
            + "\n".join(f"- {name}({asked}): {json.dumps(result, default=str)[:1500]}" for name, asked, result in results))


def needed(question, before=""):
    """The tools of which one must be called for this question (empty: none must).
    before: the topic's earlier messages, for "and with 5?"."""
    for pattern, tools in _NEEDED:
        if pattern.search(question):
            return set(tools)
    if _CRC.search(question):
        return {"crc_calculate", "crc_check"}
    for word, numbers, tools in _CALCULATE:
        if word.search(question) and all(len(number.findall(question)) >= least for number, least in numbers):
            return set(tools)
    short = bool(_AGAIN.match(question)) and bool(_DO.search(before))
    if short or (_DO.search(question) and re.search(r"\d", question)
                 and re.search(r"\b[A-Za-z]{3,}\b", question)):
        for pattern, tool in _CIPHERS:
            if pattern.search(question) or pattern.search(before):
                return {tool}
    return set()


def plain_drawing(question):
    """"Draw the TCP three-way handshake": a drawing of a topic, without the student's own values. A ready
    picture of the lesson is right for it, too ("draw a network with 5 routers" needs a new one)."""
    return bool(needed(question) & _DRAWINGS) and len(question.split()) <= 10 and not re.search(r"\d", question)


_DECLINED = re.compile(
    r"\b(?:blank|empty|nothing to (?:draw|animate|show)|does(?: not|n['’]t) (?:exist|contain|have|show)"
    r"|no (?:content|diagram|graph|figure|process|links?)|(?:can(?:not|['’]t)|could not|couldn['’]t|unable to) "
    r"(?:draw|animate|make|create|read|see|find|encrypt|decrypt|calculate))\b"
    r"|\b(?:which|what|could you|can you|please)\b[^.!\n]{0,90}\b(?:do you mean|would you like|tell me|give me|send me|"
    r"specify|provide)\b|\bwhich (?:\w+ ){1,3}(?:do|would|should)\b[^.!\n]*\?"
    r"|فاضي|فارغ|ما فيه? |ما في |مش موجود|ما بقدر|ما قدرت|أي واحد|اي واحد|شو بدك|حددلي|ابعتلي|اعطيني", re.I)


def declined(text):
    """Does the answer say why no tool can be used, or ask for what is missing? Then
    asking again would only force something that does not fit (it made an unrelated
    animation for a blank slide)."""
    return bool(_DECLINED.search(text))


def retry_text(tools):
    return ("(The app: you did not call a tool, but this message needs one. Call one of these now: "
            + ", ".join(sorted(tools)) + ". Then write the COMPLETE answer to the student's message again, in "
            "the same language, with the tool's result. Do not mention this note. Never draw something else that "
            "was not asked for. If no tool can do it, or there is nothing to draw, say so "
            "and do not say that anything was made.)")
