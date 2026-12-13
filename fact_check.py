"""Course facts that the AI has got wrong, checked in every English answer.

The AI said that a Go-Back-N receiver can accept out-of-order packets. This cannot find
every wrong sentence, only these known mistakes. A sentence counts when it says the
wrong thing, and not when it says that it is NOT so ("UDP is not reliable"), or when it
compares ("unlike Go-Back-N, ..."). A wrong sentence is corrected by one more request;
if that fails, a correction is added under the answer.
"""
import re

_NOT = re.compile(r"\b(?:not|n't|never|no|cannot|without|unlike|whereas|while|instead|rather than|"
                  r"except|myth|misconception|wrong|false|incorrect|common mistake)\b|❌", re.I)

# (the mistake, the right fact)
MISTAKES = [
    (r"\b(?:go[\s-]*back[\s-]*n|gbn)\b[^.\n]{0,80}\b(?:accepts?|buffers?|stores?|keeps?|saves?)(?:\s+\w+){0,2}?\s+"
     r"out[\s-]*of[\s-]*order",
     "A Go-Back-N receiver discards out-of-order packets (it buffers none) and re-ACKs the last in-order packet."),
    (r"\b(?:selective[\s-]*repeat)\b[^.\n]{0,80}\b(?:discards?|drops?|throws? away)(?:\s+\w+){0,2}?\s+out[\s-]*of[\s-]*order",
     "A Selective Repeat receiver buffers out-of-order packets and ACKs each one."),
    (r"\budp\b[^.\n]{0,40}\b(?:is|provides|offers|guarantees|ensures|has|uses)\b[^.\n]{0,25}"
     r"\b(?:reliable|reliability|in[\s-]*order|congestion control|flow control|retransmi\w*|handshake|connection[\s-]*oriented)\b",
     "UDP is connectionless and unreliable: no handshake, no retransmission, no in-order delivery, no flow or "
     "congestion control."),
    (r"\btcp\b[^.\n]{0,40}\b(?:is|provides|offers|guarantees|ensures)\b[^.\n]{0,20}\b(?:secure|security|encrypt\w*)\b",
     "TCP itself provides no security or encryption; TLS on top of TCP does."),
    (r"\bdns\b[^.\n]{0,40}\b(?:only|mainly|mostly|primarily|always)\s+(?:uses|runs over|runs on)\s+tcp\b",
     "DNS queries mainly use UDP (port 53); TCP is used for large answers and zone transfers."),
    (r"\bospf\b[^.\n]{0,30}\bis\b[^.\n]{0,20}\bdistance[\s-]*vector\b",
     "OSPF is a link-state protocol (it uses Dijkstra)."),
    (r"\brip\b[^.\n]{0,30}\bis\b[^.\n]{0,20}\blink[\s-]*state\b", "RIP is a distance-vector protocol."),
    (r"\b(?:head(?:er)?[\s-]*len(?:gth)?|hlen|ihl)\b(?![^.\n]{0,60}\b(?:32[\s-]*bit|4[\s-]*byte|words?)\b)[^.\n]{0,60}"
     r"\b(?:number of bytes|in bytes|bytes in the header|how many bytes)",
     "The header length field counts 32-bit words (4 bytes each), not bytes: 5 means a 20-byte header."),
    (r"\bbgp\b[^.\n]{0,30}\bis\b[^.\n]{0,20}\b(?:link[\s-]*state|distance[\s-]*vector)\b",
     "BGP is a path-vector protocol."),
    (r"\barp\s+(?:reply|response)\b[^.\n]{0,40}\b(?:is|are)\s+(?:a\s+)?broadcast", "An ARP reply is unicast; the "
     "ARP query is broadcast."),
    (r"\barp\s+(?:request|query)\b[^.\n]{0,40}\b(?:is|are)\s+(?:a\s+)?unicast", "An ARP query is broadcast "
     "(FF-FF-FF-FF-FF-FF); the reply is unicast."),
    (r"\b(?:dhcp|icmp)\b[^.\n]{0,30}\b(?:uses|runs over|runs on|is carried (?:by|in|over))\s+tcp\b",
     "DHCP runs over UDP, and ICMP is carried directly in IP datagrams (not in TCP)."),
    (r"\bswitch(?:es)?\b[^.\n]{0,30}\bforwards?\b[^.\n]{0,30}\b(?:based on|using)\b[^.\n]{0,20}\bip address",
     "A switch forwards frames by MAC address; a router forwards datagrams by IP address."),
    (r"\bcsma/cd\b[^.\n]{0,40}\b(?:is used|used)\b[^.\n]{0,20}\b(?:wi-?fi|wireless|802\.11)\b",
     "CSMA/CD is used in wired Ethernet; Wi-Fi (802.11) uses CSMA/CA."),
    (r"\bslotted aloha\b[^.\n]{0,60}\b(?:0\.18|18\s*%|1/\(?2e\)?)", "Slotted ALOHA's best efficiency is 1/e = 0.37; "
     "pure ALOHA's is 1/(2e) = 0.18."),
    (r"\bpure aloha\b[^.\n]{0,60}\b(?:0\.37|37\s*%|1/e\b)", "Pure ALOHA's best efficiency is 1/(2e) = 0.18; "
     "slotted ALOHA's is 1/e = 0.37."),
    (r"\brdt\s*2\.0\b[^.\n]{0,60}\b(?:adds?|introduces?|uses|has|includes?)\b[^.\n]{0,20}\bsequence numbers?",
     "rdt2.0 has no sequence numbers; rdt2.1 adds them, so the receiver can spot a duplicate after a garbled ACK."),
    (r"\bqueu\w*\s+delay[^.\n]{0,80}\b(?:only\b[^.\n]{0,25}\b(?:when|if|once|after)|(?:starts?|begins?)\s+(?:to\s+grow|growing|"
     r"to\s+increase|increasing|to\s+rise|rising)\s+(?:only\s+)?(?:when|once|if|after))\b[^.\n]{0,40}"
     r"\b(?:above|exceeds?|greater than|more than|over|bigger than)\s+1\b",
     "Queueing delay grows large as the traffic intensity La/R approaches 1 (not only above 1); above 1 it grows "
     "without limit."),
    (r"\bgf\s*\(?\s*2\s*\^\s*8\s*\)?[^.\n]{0,40}\b(?:has|contains|with|of)\s+(?:only\s+|exactly\s+)?"
     r"(?:8|16|128|255|512)\s+elements",
     "GF(2^8) has 256 elements (0 to 255), and each one fits in 8 bits, one byte."),
    (r"\bgf\s*\(?\s*2\s*\^\s*8\s*\)?[^.\n]{0,80}\belements?\b[^.\n]{0,40}\b(?:256|16|255)[\s-]*bits?\b",
     "GF(2^8) has 256 elements, and each one fits in 8 bits, one byte."),
]
_MISTAKES = [(re.compile(p, re.I), fact) for p, fact in MISTAKES]

CACHING = ("In the web caching example 1.54 Mbps is the access link's capacity, not its traffic; the "
           "utilization without a cache is 1.50/1.54 = 0.97 (97%, not 100%), so the access delay grows to minutes; a 154 Mbps link cuts the total delay to about 2 seconds "
           "(expensive); a cache with hit rate 0.4 gives utilization 0.58 and about 1.2 s (cheaper and faster).")
# mistakes that are said WITH a "not" ("the delay does not improve"): checked even then
NEGATED = [(re.compile(p, re.I), fact) for p, fact in [
    (r"\b(?:154\s*(?:mbps|megabits?)|faster (?:access )?link|link upgrade|upgrad\w+|bigger (?:access )?link|wider pipe)"
     r"[^.\n]{0,100}\b(?:(?:does|do|did|will|would)(?:\s+not|n't)|won't|never|barely|hardly)\s+(?:really\s+)?"
     r"(?:improve|help|get better|go down|drop|shrink|change|speed)", CACHING),
]]
_MISTAKES += [(re.compile(p, re.I), CACHING) for p in [
    r"\b(?:access[\s-]*link\s+)?utili[sz]ation\b[^.\n]{0,50}\b(?:hits?|reaches?|is|of|at|becomes?|=)\s+(?:about\s+|nearly\s+)?"
    r"100\s*(?:%|percent)",
    r"\b1\.5\d?\b[^.\n]{0,80}\b(?:fills?|saturates?|uses? up|maxes? out|clogs?)\b[^.\n]{0,30}\b(?:entirely|completely|"
    r"fully|totally|100)",
    r"\b(?:data rate|traffic|load|demand)\b[^.\n]{0,40}\b(?:over|on|across|through) (?:the )?access link\b[^.\n]{0,15}"
    r"\b(?:is|=|of|becomes|drops to)\s+1\.54\b",
]]

_GOES_INTO = re.compile(r"\b(\d+)\s+goes\s+into\s+(\d+)\b", re.I)
REVERSED = "In Euclid's division the smaller number goes into the bigger one: \"550 goes into 1759 3 times\"."


def _reversed_division(sentence):
    """"1759 goes into 550": a bigger number never goes into a smaller one."""
    return any(int(a) > int(b) for a, b in _GOES_INTO.findall(sentence))


def _sentences(text):
    """The sentences of an answer. A table cell becomes "its column's heading: the cell",
    because a table says "Go-Back-N" only in its heading."""
    lines, heading = [], None
    for line in text.split("\n"):
        if not line.strip().startswith("|"):
            heading = None
            lines.append(line)
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue                             # the line under the heading
        if heading is None:
            heading = cells
            continue
        lines += [f"{heading[i]}: {cells[0]}: {cell}." for i, cell in enumerate(cells) if i and i < len(heading)]
    return [s for line in lines for s in re.split(r"(?<=[.!?])\s+", line)]


def mistakes(text):
    """[(the wrong sentence, the right fact)] of an answer (code is not checked)."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    found = []
    for sentence in _sentences(text):
        clean = re.sub(r"[*_`#>|]", "", sentence)
        for pattern, fact in NEGATED:
            if pattern.search(clean) and fact not in (f for _, f in found):
                found.append((sentence.strip(), fact))
        if _NOT.search(clean):
            continue
        for pattern, fact in _MISTAKES:
            if pattern.search(clean) and fact not in (f for _, f in found):
                found.append((sentence.strip(), fact))
        if _reversed_division(clean) and REVERSED not in (f for _, f in found):
            found.append((sentence.strip(), REVERSED))
    return found


FIX = """A tutor's answer has these mistakes. Rewrite the answer with ONLY these sentences
corrected. Keep everything else exactly as it is: the language, every number, the
tables, the Markdown and the emojis. Write only the corrected answer.

MISTAKES:
{mistakes}

ANSWER:
{answer}"""

NOTE = {"english": "⚠️ **Correction (checked by the app):** ", "arabic": "⚠️ **تصحيح (فحص التطبيق):** "}


def correction(found, language):
    return NOTE[language] + " ".join(fact for _, fact in found)
