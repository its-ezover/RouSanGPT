"""Which tools a question needs.

Sending every tool costs about 10,000 tokens per request, so a question gets the tools
of its subject (networks, cryptography or both). When the choice is wrong, the AI calls
more_tools_needed, and the question is asked again with every tool.

needed() is the other side: a question that clearly needs a tool ("encrypt NETWORK with
key 3", "animate ..."). When the answer came without one, it is asked once more.
"""
import contextvars
import re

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
_DRAWINGS = {"draw_explainer", "draw_sequence_diagram", "draw_topology", "draw_packet_header"}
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


def needed(question, before=""):
    """The tools of which one must be called for this question (empty: none must).
    before: the topic's earlier messages, for "and with 5?"."""
    for pattern, tools in _NEEDED:
        if pattern.search(question):
            return set(tools)
    if _CRC.search(question):
        return {"crc_calculate", "crc_check"}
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
