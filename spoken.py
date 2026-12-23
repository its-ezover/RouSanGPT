"""How the app reads a text aloud: what a teacher would SAY for what is written.

A voice reads "cwnd = 1 MSS" as letters and "192.168.10.0/26" as a long decimal. This file
turns every written word into the words that are said ("congestion window equals one M S S"),
and remembers which written word they belong to, so captions and animations still find
the time of "cwnd".

    speech("RTT = 30 ms")          -> "round trip time equals thirty milliseconds"
    read(text)                     -> [Word(written, start, end, spoken)]
    plain(markdown)                -> an answer of the tutor as sentences to read aloud

The same words go to every voice (natural_voice.py on this computer, edge-tts online).
Rules of thumb: an abbreviation is said the way people say it ("ack", not "acknowledgment"),
the full name comes once, the first time; a number is said the way it is read in class.
"""
import re
from dataclasses import dataclass

# ---------- abbreviations ----------
# said as a word or in other words. Everything in capitals that is not here is said letter by letter.
SAY = {
    # TCP's flags, fields and variables
    "ACK": "ack", "NAK": "nack", "NACK": "nack", "SYN": "sin", "SYNACK": "sin ack", "SYN-ACK": "sin ack", "SYN/ACK": "sin ack",
    "FIN": "fin", "RST": "reset", "PSH": "push", "URG": "urgent", "SYNbit": "sin bit", "ACKbit": "ack bit", "FINbit": "fin bit",
    "ACKnum": "ack number", "acknum": "ack number", "seqnum": "sequence number", "Seq": "sequence number",
    "seq": "sequence number", "expectedseqnum": "expected sequence number", "nextseqnum": "next sequence number",
    "send_base": "send base", "rcv_base": "receive base", "SendBase": "send base", "NextSeqNum": "next sequence number",
    "cwnd": "congestion window", "rwnd": "receive window", "ssthresh": "slow start threshold",
    "EstimatedRTT": "estimated RTT", "SampleRTT": "sample RTT", "DevRTT": "dev RTT", "TimeoutInterval": "timeout interval",
    "SYNSENT": "sin sent", "SYNRCVD": "sin received", "ESTAB": "established", "RCVD": "received", "RcvBuffer": "receive buffer",
    "pkt": "packet", "pkts": "packets", "msg": "message", "hdr": "header", "addr": "address", "src": "source", "dst": "destination",
    "dest": "destination", "len": "length", "fragflag": "fragment flag", "rdt": "RDT",
    # protocols and devices that people say as words
    "NAT": "nat", "ARP": "arp", "CIDR": "cider", "DASH": "dash", "ALOHA": "aloha", "FIFO": "fie foe", "LAN": "lan", "WAN": "wan",
    "VLAN": "V lan", "WLAN": "W lan", "MAC": "mack", "RIP": "rip", "ICANN": "eye can", "IMAP": "eye map", "IMAP4": "eye map four",
    "QUIC": "quick", "MIB": "mib", "SONET": "sonnet", "TCAM": "T cam", "TCAMs": "T cams", "NVRAM": "N V ram", "RAM": "ram", "ROM": "rom",
    "JPEG": "jay peg", "MPEG": "em peg", "ASCII": "ass key", "NIST": "nist", "UNIX": "unix", "DOCSIS": "dock sis", "KEEPALIVE": "keep alive",
    "HMAC": "H mack", "CMAC": "C mack", "GHASH": "G hash", "Len": "length", "tracert": "trace route", "HttpOnly": "HTTP only", "OpenSSL": "open SSL", "openssl": "open SSL",
    "VoIP": "voice over IP", "IPsec": "IP sec", "Ed25519": "Ed two five five one nine", "X25519": "X two five five one nine", "S/MIME": "S mime", "DMARC": "D mark", "DKIM": "D kim", "SBOM": "S bomb", "DoS": "denial of service", "DDoS": "distributed denial of service",
    "WiFi": "why fie", "Wi-Fi": "why fie", "P2P": "peer to peer", "XOR": "ex or", "XORed": "ex ored",
    "XORing": "ex oring", "XORs": "ex ors", "HELO": "hello", "RCPT": "recipient", "DiffServ": "diff serve", "HTML": "HTML",
    "eBGP": "external BGP", "iBGP": "internal BGP", "RouSanGPT": "roo san GPT", "Rousan": "roo san",
    # said in full: short to write, long names to say
    "HOL": "head of line", "WFQ": "weighted fair queueing", "GBN": "go back N", "SR": "selective repeat", "TLD": "top level domain",
    "LSB": "least significant bit", "MSB": "most significant bit",
    "vs": "versus", "vs.": "versus", "e.g.": "for example", "e.g": "for example", "i.e.": "that is", "i.e": "that is", "etc.": "and so on",
    "etc": "and so on", "approx.": "about", "w/": "with", "w/o": "without", "Fig.": "figure", "Ch.": "chapter", "Dr.": "doctor",
    "No.": "number", "and/or": "and or", "bcast": "broadcast", "params": "parameters", "gcd": "GCD", "lcm": "LCM", "rcv": "receive", "recv": "receive", "recvfrom": "receive from",
    "sendto": "send to", "sendall": "send all", "avg": "average", "inv": "inverse", "util": "utilization", "pct": "percent", "segs": "segments",
    "seg": "segment", "vlan": "V lan", "html": "HTML", "php": "PHP", "css": "CSS", "www": "WWW", "sndpkt": "sent packet", "rcvpkt": "received packet",
    "Sendto": "send to", "Sendall": "send all", "sampleRTT": "sample RTT", "KingCDN": "king CDN", "kingcdn": "king CDN", "La/R": "L A over R",
    "Rcon": "R con", "a.b.c.d/x": "a dot b dot c dot d, slash x", "PUb": "P U B", "PRb": "P R B", "PUa": "P U A", "PRa": "P R A", "cafe": "café",
    "ipconfig": "IP config", "min()": "min", "sbox": "S box", "S-box": "S box", "S-boxes": "S boxes", "QoS": "quality of service",
}
# said with "the": "the congestion window is one MSS"
_WITH_THE = {"cwnd", "rwnd", "ssthresh"}
_HAS_OWN = re.compile(r"^(?:the|a|an|its|this|that|each|every|new|current|same|old|whole|my|your|their|our|no|sender's|receiver's)$", re.I)
# names whose value is read with "is" ("the RTT is thirty milliseconds"), or with nothing ("sequence number five")
_NAMES = {"cwnd", "rwnd", "ssthresh", "RTT", "MSS", "MTU", "TTL", "EstimatedRTT", "SampleRTT", "DevRTT", "TimeoutInterval", "seq", "Seq", "ACKnum",
          "acknum", "seqnum", "send_base", "rcv_base", "window", "offset", "length", "ID", "SYNbit", "ACKbit", "FINbit", "fragflag"}
_FIELDS = {"seq", "Seq", "ACKnum", "acknum", "seqnum", "SYNbit", "ACKbit", "FINbit", "offset", "ID"}
_FRACTIONS = {"1/2": "one half", "1/3": "one third", "2/3": "two thirds", "1/4": "one quarter", "3/4": "three quarters"}
_PLAIN = {"0B": "zero B", "169.254": "one sixty-nine dot two fifty-four", "&&": "and", "||": "or"}
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_SHAPES = {"square", "state", "matrix", "grid", "table", "block"}
_FOUR_BITS = re.compile(r"^[01]{4}$")
_POWERS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻ⁿ", "0123456789-n")
_COUNTED = {"all", "only", "more", "the", "of", "two", "three", "four", "five", "six", "seven", "eight", "many", "these", "and", "its", "no", "with"}
_THING = re.compile(r"^(?:links?|channels?|lines?|connections?|LANs?|Ethernet|networks?|ports?|cables?|modems?|disks?|files?|packets?|pages?)$")
# the full name, said the first time in a text; afterwards the short form
FIRST = {
    "RTT": "round trip time", "MSS": "maximum segment size", "MTU": "maximum transmission unit", "TTL": "time to live",
    "ISP": "internet service provider", "AIMD": "additive increase, multiplicative decrease",
}
# capitals that are ordinary words
CAPS = {"GET", "POST", "HEAD", "PUT", "DELETE", "WAIT", "LISTEN", "CLOSE", "CLOSED", "OPEN", "UPDATE", "TIMED", "LAST", "FROM", "TO", "MAIL",
        "DATA", "QUIT", "PATH", "NEXT", "HOP", "AND", "OR", "NOT", "NO", "YES", "STREAM", "NOTIFICATION", "DYNAMIC", "ESTABLISHED",
        "LISTENING", "ACK", "ALL", "ONE", "TWO", "THE", "SENT", "HUGELY", "ONLY", "NEVER", "ALWAYS", "EVERY", "AFTER", "BEFORE", "MUST",
        "WHY", "WHAT", "HOW", "STOP", "SAME", "BOTH", "ONCE", "TIP", "NOTE", "MARS"}
UNITS = {
    "ms": "millisecond", "s": "second", "sec": "second", "us": "microsecond", "µs": "microsecond", "μs": "microsecond", "ns": "nanosecond",
    "min": "minute", "h": "hour", "bps": "bit per second", "kbps": "kilobit per second", "Kbps": "kilobit per second",
    "Mbps": "megabit per second", "Gbps": "gigabit per second", "Tbps": "terabit per second", "kb/s": "kilobit per second",
    "Mb/s": "megabit per second", "Gb/s": "gigabit per second", "MB/s": "megabyte per second", "B": "byte", "KB": "kilobyte", "kB": "kilobyte",
    "MB": "megabyte", "GB": "gigabyte", "TB": "terabyte", "kb": "kilobit", "Kb": "kilobit", "Mb": "megabit", "Gb": "gigabit",
    "m": "meter", "km": "kilometer", "cm": "centimeter", "m/s": "meter per second", "km/s": "kilometer per second", "Hz": "hertz",
    "kHz": "kilohertz", "MHz": "megahertz", "GHz": "gigahertz", "%": "percent",
}
SYMBOLS = {
    "=": "equals", "≈": "is about", "~": "about", "≤": "is at most", "≥": "is at least", "<=": "is at most", ">=": "is at least",
    "<": "is less than", ">": "is more than", "≠": "is not", "!=": "is not", "≡": "is congruent to", "+": "plus", "−": "minus",
    "×": "times", "·": "times", "*": "times", "÷": "divided by", "→": "to", "->": "to", "⟶": "to", "=>": "so", "⇒": "so", "←": "from",
    "&": "and", "⊕": "ex or", "∞": "infinity", "√": "the square root of", "π": "pi", "Σ": "the sum of", "%": "percent", "@": "at", "#": "number",
    "α": "alpha", "β": "beta", "φ": "phi", "λ": "lambda", "μ": "mu", "∈": "in", "|": "", "/": "over", "^": "to the power of", "–": "to", "°": "degrees",
}
CONTRACT = {
    ("do", "not"): "don't", ("does", "not"): "doesn't", ("did", "not"): "didn't", ("is", "not"): "isn't", ("are", "not"): "aren't",
    ("was", "not"): "wasn't", ("were", "not"): "weren't", ("will", "not"): "won't", ("would", "not"): "wouldn't",
    ("should", "not"): "shouldn't", ("could", "not"): "couldn't", ("has", "not"): "hasn't", ("have", "not"): "haven't",
    ("can", "not"): "can't", ("it", "is"): "it's", ("that", "is"): "that's", ("there", "is"): "there's", ("what", "is"): "what's",
    ("here", "is"): "here's", ("we", "will"): "we'll", ("you", "will"): "you'll", ("it", "will"): "it'll", ("they", "will"): "they'll",
    ("let", "us"): "let's", ("we", "are"): "we're", ("you", "are"): "you're", ("they", "are"): "they're", ("i", "am"): "I'm",
    ("we", "have"): "we've", ("you", "have"): "you've",
}
_NO_CONTRACT_BEFORE = re.compile(r"^(?:to|an?|the|no|four|three|two|one|\d|enough|many|only)\b", re.I)     # "we have to", "you have a"

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
_TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()
_ORDINALS = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
_BIG = ((10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"))


def number(n):
    """An integer the way it is said: 1500 -> fifteen hundred, 1024 -> one thousand twenty-four."""
    n = int(n)
    if n < 0:
        return "minus " + number(-n)
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("-" + _ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return _ONES[n // 100] + " hundred" + (" " + number(n % 100) if n % 100 else "")
    if 1100 <= n < 10000 and n % 100 == 0 and n % 1000:
        return number(n // 100) + " hundred"
    for size, name in _BIG:
        if n >= size:
            if n >= 10 ** 15:
                break
            return number(n // size) + " " + name + (" " + number(n % size) if n % size else "")
    return digits(str(n))


def digits(text):
    return " ".join(_ONES[int(c)] if c.isdigit() else c.upper() for c in text)


def octet(part):
    """One part of an address: 192 -> one ninety-two, 0 -> zero, 100 -> one hundred, 105 -> one oh five."""
    if not part.isdigit():
        return part
    n = int(part)
    if n < 100 or n % 100 == 0 or n > 999:
        return number(n)
    return _ONES[n // 100] + (" oh " + _ONES[n % 100] if n % 100 < 10 else " " + number(n % 100))


def _decimal(text):
    whole, _, part = text.partition(".")
    return number(whole or 0) + " point " + digits(part)


def ordinal(n):
    words = number(n)
    head, last = re.match(r"(.*?)([a-z]+)$", words).groups()
    return head + (_ORDINALS.get(last) or (last[:-1] + "ieth" if last.endswith("y") else last + "th"))


@dataclass
class Word:
    written: str
    start: int
    end: int
    spoken: str = ""


_IP = re.compile(r"^((?:\d{1,3}\.){2,3}(?:\d{1,3}|[xX*]))(?:/(\d{1,2}))?(?::(\d{1,5}))?$")
_MAC = re.compile(r"^[0-9A-Fa-f]{2}(?:[-:][0-9A-Fa-f]{2}){5}$")
_HOST = re.compile(r"^(?:https?://)?((?:[a-z0-9-]+\.)+(?:com|edu|org|net|gov|jo|uk|io|tv|local|example))(/\S*)?$", re.I)
_NUM = re.compile(r"^[-−+]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$|^[-−+]?\d+(?:\.\d+)?$|^\.\d+$")
_BITS_BEFORE = re.compile(r"\b(?:bits?|binary|generator|remainder|pattern|string|crc|mask|checksum|sum|word|key|plaintext|ciphertext|"
                          r"bytes?|code|divisor|dividend|data)\b", re.I)


def _num(text):
    text = text.replace(",", "").replace("−", "-")
    sign = "minus " if text.startswith("-") else ""
    text = text.lstrip("+-")
    return sign + (_decimal(text) if "." in text else number(text))


class _Reader:
    def __init__(self, contract=True, known=()):
        self.contract, self.said, self.addresses = contract, set(known), []

    # ---- one word ----
    def core(self, w, before, after, prev_said=""):
        """The words said for one written word (without the marks around it)."""
        if w in _WITH_THE:
            return SAY[w] if before and _HAS_OWN.match(before[-1]) else "the " + SAY[w]
        if w in SAY:
            return SAY[w]
        if w in _PLAIN:
            return _PLAIN[w]
        if w in ("An", "an") and after and re.match(r"RST", after[0]):                    # it is said "a reset"
            return w[0]
        if re.match(r"^[0-7]{3}$", w) and before and before[-1].lower() in ("chmod", "rights"):      # chmod 640
            return digits(w)
        if w in _FRACTIONS:
            return _FRACTIONS[w]
        if len(w) > 2 and w[0] == "<" and w[-1] == ">":                                 # <bob@hamburger.edu>
            return self.core(w[1:-1], before, after)
        if re.search(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻ⁿ]", w):                                              # 10²⁶ is 10^26
            return self.core(re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻ⁿ]+", lambda m: "^" + m.group().translate(_POWERS), w), before, after)
        if (m := re.match(r"^([A-Z])′$", w)):
            return m.group(1) + " prime"
        if re.match(r"^0\d+$", w):                                                      # bits, a byte, a part of a number: digit by digit
            return ", ".join(digits(w[k:k + 4]) for k in range(0, len(w), 4)) if len(w) > 5 else digits(w)
        if w in ("0s", "1s") and before and before[-1].lower() in _COUNTED:               # "the data has three 1s"
            return "zeros" if w == "0s" else "ones"
        if (m := re.match(r"^(1[89]|20)([2-9]0)s$", w)):                                 # the 1970s
            return f"{number(m.group(1))} {number(m.group(2))[:-1]}ies"
        if w in FIRST:
            the = "the " if after and after[0] == "=" and not (before and re.match(r"^(?:the|an?|\d+|one|each|every|this|that)$", before[-1], re.I)) else ""
            many = "s" if before and re.match(r"^\d+$", before[-1]) and before[-1] != "1" and w == "RTT" else ""      # 2 RTT
            if w in self.said:
                return the + w + many
            self.said.add(w)
            return the + FIRST[w] + many
        if w in SYMBOLS or w == "-":
            return self.symbol(w, before, after)
        m = _IP.match(w)
        if m and all(p in "xX*" or int(p) < 256 for p in m.group(1).split(".")):
            return self.address(*m.groups())
        if _MAC.match(w):
            return ", ".join(digits(p) for p in re.split(r"[-:]", w))
        if re.match(r"^[01]{8,}$", w) or (re.match(r"^[01]{4,7}$", w) and _BITS_BEFORE.search(" ".join(before[-4:]))) or \
                re.match(r"^[01]{4}$", w) and (before and _FOUR_BITS.match(before[-1]) or after and _FOUR_BITS.match(after[0])):      # 0001 1011
            return ", ".join(digits(w[k:k + 4]) for k in range(0, len(w), 4))
        if re.match(r"^0[xX][0-9A-Fa-f]+$", w):
            return "hex " + digits(w[2:])
        if re.match(r"^/\d{1,2}$", w):
            return "slash " + number(w[1:])
        if re.match(r"^802\.\d+\w*$", w):
            head, tail = w.split(".")
            return "eight oh two dot " + " ".join(number(p) if p.isdigit() else p.upper() for p in re.findall(r"\d+|[a-z]+", tail, re.I))
        if _NUM.match(w):
            return self.plain_number(w, before, after)
        if (m := re.match(r"^(\d+)(st|nd|rd|th)$", w)):
            return ordinal(int(m.group(1)))
        if (m := re.match(r"^([-−]?[\d.,]*\d)(%|[a-zA-Zµμ/]+)$", w)) and m.group(2) in UNITS and _NUM.match(m.group(1)):
            return _num(m.group(1)) + " " + self.unit(m.group(2), m.group(1))
        if (m := re.match(r"^(\d+(?:\.\d+)?)(?:-|–|—|\.\.)(\d+(?:\.\d+)?)(%?)$", w)):
            return f"{_num(m.group(1))} to {_num(m.group(2))}" + (" percent" if m.group(3) else "")
        if (m := re.match(r"^[x×](\d+)$", w)):
            return "times " + number(m.group(1))
        if (m := _HOST.match(w)):
            host = re.sub(r"^www\.", "", m.group(1))
            return " dot ".join(p.upper() if len(p) <= 2 or p == "edu" else SAY.get(p, p) for p in host.split("."))
        if (m := re.match(r"^([A-Z][A-Za-z]+)/(\d)(?:\.(\d))?$", w)):                  # HTTP/1.1
            return f"{self.core(m.group(1), before, after)} {number(m.group(2))}" + (f" point {number(m.group(3))}" if m.group(3) else "")
        if (m := re.match(r"^(IP|ICMP|SNMP|TLS|SSH|DHCP)v(\d)$", w)):
            return f"{m.group(1)} V {number(m.group(2))}"
        # a known short form with a number, a plural or both: ACK300, pkt2, ACKs, AS1, RTTs
        if (m := re.match(r"^([A-Za-z_]+?)_?(\d+)$", w)) and (m.group(1) in SAY or m.group(1) in FIRST or m.group(1).isupper()
                                                               or m.group(1) in ("ack", "syn", "packet", "frame", "host", "router")):
            base = m.group(1) if m.group(1) not in ("ack", "syn") else m.group(1).upper()
            return f"{self.core(base, before, after)} {number(m.group(2))}"
        if (m := re.match(r"^([A-Za-z]+?)('?s)$", w)) and (m.group(1) in SAY or m.group(1) in FIRST):
            return self.core(m.group(1), before, after) + ("'s" if "'" in m.group(2) else "s")
        if (m := re.match(r"^(ACK|NAK|SYN|XOR)(ed|ing)$", w)):
            return SAY[m.group(1)] + m.group(2)
        if (m := re.match(r"^un-?ACKed$", w, re.I)):
            return "unacked"
        if w.isupper() and w.isalpha():
            return w.lower() if w in CAPS else w
        if w.isalpha():
            if re.match(r"^[A-Z]?[a-z]+(?:[A-Z][a-z]+)+$", w):                         # TimeoutInterval, headOfLine
                return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", w).lower()
            return w
        if "_" in w and re.match(r"^\w+$", w):
            return " ".join(self.core(p, before, after) for p in w.split("_") if p)
        if re.match(r"^[A-Za-z]+(?:['’][a-z]+)?$", w):
            return w.replace("’", "'")
        if "-" in w and re.match(r"^[\w.%]+(?:-[\w.%]+)+$", w):                         # store-and-forward, 1500-byte, Go-Back-N, 8-bit
            parts = w.split("-")
            if len(parts) == 2 and re.match(r"^[A-Z]$", parts[0]) and parts[1].isdigit():
                return f"{parts[0]} minus {number(parts[1])}"
            return " ".join(self.core(p, before, after) for p in parts)
        if (m := re.match(r"^([A-Za-z]+)/([A-Za-z]+)$", w)) and len(m.group(1)) > 1 and len(m.group(2)) > 1:
            return f"{self.core(m.group(1), before, after)} {self.core(m.group(2), before, after)}"        # client/server
        return self.formula(w, before, after)

    def plain_number(self, w, before, after):
        last = before[-1].lower() if before else ""
        if last in ("port", "ports") and w.isdigit():
            return digits(w) if len(w) == 3 else f"{number(w[:2])} {number(w[2:])}" if len(w) == 4 and w[2] != "0" else number(w)
        if last in ("rfc",) and w.isdigit() and len(w) in (3, 4):
            return octet(w) if len(w) == 3 else f"{number(w[:2])} {number(w[2:])}" if w[2] != "0" else number(w)
        if last in ("router", "switch", "model") and re.match(r"^\d{4}$", w):               # a router 1941
            return f"{number(w[:2])} {number(w[2:])}"
        if re.match(r"^(?:19|20)\d\d$", w) and last in ("in", "since", "year", "by", "until", "from", *_MONTHS):
            tail = w[2:]
            return "two thousand" + ("" if tail == "00" else " " + number(tail)) if w[:2] == "20" and tail < "10" else \
                f"{number(w[:2])} " + ("hundred" if tail == "00" else "oh " + number(tail) if tail < "10" else number(tail))
        return _num(w)

    def unit(self, u, amount):
        one = str(amount).replace(",", "") in ("1", "1.0")
        words = UNITS[u].split(" ")
        if words[0] not in ("percent", "hertz") and not words[0].endswith("hertz") and not one:
            words[0] += "s"
        return " ".join(words)

    def address(self, address, prefix, port):
        parts = address.split(".")
        shared = 0
        for other in self.addresses:
            same = 0
            while same < len(parts) - 1 and same < len(other) and parts[same] == other[same]:
                same += 1
            if parts != other:
                shared = max(shared, same)
        repeat = parts in self.addresses
        self.addresses.append(parts)
        if shared >= 3 and not repeat and not prefix:                     # a neighbour of an address said before
            said = "dot " + octet(parts[-1])
        else:
            said = " dot ".join(octet("x" if p in "xX*" else p) for p in parts)
        return said + (f", slash {number(prefix)}" if prefix else "") + (f", port {number(port)}" if port else "")

    def symbol(self, w, before, after):
        if w == "–" or w == "-":
            return "minus" if before and after and re.match(r"^(?:[\d(]|[A-Za-z](?![A-Za-z]))", after[0]) and re.search(r"(?:[\d)]|(?<![A-Za-z])[A-Za-z])$", before[-1]) else ""
        if w == "=" and before and "with" in [b.lower() for b in before[-4:-1]]:
            return "equal to"                                             # "with cwnd = 1 MSS"
        if w == "=" and before and re.sub(r"^.*[^\w]", "", before[-1]) in _NAMES:
            return "is"
        if w == "/" and before and after and not (re.search(r"[\d)]$", before[-1]) or len(before[-1]) == 1):
            return ""
        return SYMBOLS[w]

    _PIECES = re.compile(r"\d+(?:\.\d+)?|[A-Za-zα-ωΑ-Ω]+|<=|>=|!=|->|[^\s\w]|_")

    def formula(self, w, before, after):
        """Anything else, piece by piece: L/R, N−1, 2^k, D(v), cwnd=4, seq=5000, (2^r)-1."""
        pieces = self._PIECES.findall(w)
        out, k = [], 0
        while k < len(pieces):
            p, nxt = pieces[k], pieces[k + 1] if k + 1 < len(pieces) else ""
            prev = pieces[k - 1] if k else ""
            if p == "^" and nxt in ("2", "3"):
                out.append("squared" if nxt == "2" else "cubed")
                k += 2
                continue
            if p == "^" and nxt == "-" and k + 2 < len(pieces) and pieces[k + 2] == "1":
                out.append("inverse")
                k += 3
                continue
            if p in "-−" and (prev or nxt):
                out.append("minus" if re.match(r"[\w(]", nxt or "") else "")
            elif p == "/":
                out.append("over" if re.search(r"[\w)]$", prev) and (prev.isdigit() or len(prev) == 1 or prev == ")" or prev in SAY
                                                                     or nxt.isdigit()) else "")
            elif p == "(":
                out.append("of" if prev.isalpha() and len(prev) == 1 or prev in ("GF", "O", "phi", "φ", "Prob", "E", "D") else ",")
            elif p == ")":
                out.append("," if nxt and nxt not in "^*/+-−=)." else "")
            elif p in "[]{}\"“”'’`|":
                out.append("")
            elif p in ",;:":
                out.append(",")
            elif p == ".":
                out.append("dot" if prev and nxt else "")
            elif p == "_":
                out.append("")
            elif p == "=" and prev in _NAMES:
                out.append("" if prev in _FIELDS else "is")
            elif p in SYMBOLS:
                out.append(SYMBOLS[p])
            elif re.match(r"^\d", p):
                out.append(_num(p))
            elif p in SAY or p in FIRST or p.isalpha():
                out.append(self.core(p, before, after))
            k += 1
        return re.sub(r"\s+,", ",", " ".join(x for x in out if x))

    # ---- a text ----
    def read(self, text):
        raw = [(m.group(), m.start(), m.end()) for m in re.finditer(r"\S+", text or "")]
        cores = []
        for t, a, b in raw:
            m = re.match(r"^([(\[{\"“”'‘’*_`]*)(.*?)([)\]}\"“”'’*_`]*[.,!?;:…]*[)\]}\"“”'’*_`]*[.,!?;:…]*)$", t, re.S)
            lead, core, tail = m.groups()
            if not core:
                lead, core, tail = "", t, ""
            if core + tail[:1] in SAY and tail[:1] == ".":            # e.g., i.e., etc., vs.
                core, tail = core + ".", tail[1:]
            if "(" in core and tail.startswith(")") and core.count("(") > core.count(")"):
                core, tail = core + ")", tail[1:]
            cores.append((lead, core, tail))
        words, skip = [], False
        for k, (t, a, b) in enumerate(raw):
            lead, core, tail = cores[k]
            if skip:
                skip = False
                words.append(Word(t, a, b, ""))
                continue
            before = [c for _, c, _ in cores[max(0, k - 5):k]]
            after = [c for _, c, _ in cores[k + 1:k + 4]]
            said, marks = None, tail
            pair = (core.lower(), after[0].lower()) if after and not tail and not cores[k + 1][0] else None
            if self.contract and pair in CONTRACT and not (pair == ("what", "is") and len(after) > 1 and after[1][:1].isupper()) and "*" not in raw[k + 1][0] and after[0] != after[0].upper() \
                    and (pair[1] == "not" or not re.search(r"[.,!?;:]", cores[k + 1][2])) \
                    and not (pair[1] == "have" and len(cores) > k + 2 and _NO_CONTRACT_BEFORE.match(cores[k + 2][1])):
                said = CONTRACT[pair]
                if core[0].isupper():
                    said = said[0].upper() + said[1:]
                skip, marks = True, cores[k + 1][2]
            if said is None and "{" in lead and re.match(r"^[0-9A-Fa-f]{1,4}$", core) and not core.isdigit():
                said = "hex " + digits(core)                                 # {8A}: a value of GF(2^8)
            if said is None:
                last = before[-1] if before else ""
                if core in UNITS and _NUM.match(last):                    # "a 10 Mbps link": ten megabit
                    said = self.unit(core, 1 if after and not tail and _THING.match(after[0]) else last)
                elif core in UNITS and (core in ("Mbps", "Gbps", "Kbps", "kbps", "bps") or last.lower() == "in" and core in ("ms", "µs")):
                    said = self.unit(core, 2)
                elif core == "x" and _NUM.match(last) and after and re.match(r"^\d", after[0]):
                    said = "by" if len(after) > 1 and after[1].lower() in _SHAPES else "times"                  # a 4 x 4 matrix
                elif core == "x" and re.match(r"^(?:[A-Z]{2,}|[\d^]+)$", last) and after and re.match(r"^[A-Z\d]", after[0]):
                    said = "times"                                        # RTT x C, 2^4 x 3^2
                elif core.isdigit() and tail == "!" and after and after[0][:1].islower():
                    said, marks = number(core) + " factorial", ""         # 26! keys
                elif core == "/" and _NUM.match(last) and len(last) > 2 and after and after[0].isdigit():
                    said = "divided by"
                elif core in ("-", "–") and k and cores[k - 1][2][:1] == ")" and after and re.match(r"^(?:\d+|[A-Za-z])$", after[0]):
                    said = "minus"                                        # 2^(host bits) - 2
                else:
                    said = self.core(core, before, after)
            words.append(Word(t, a, b, _marked(said, lead, marks, words)))
        return words


def _marked(said, lead, tail, words):
    """The spoken words with the marks a voice listens to: brackets become short pauses."""
    end = "".join(c for c in tail if c in ".,!?;:…")[:1]
    if ("(" in lead or "[" in lead) and words and said:
        before = words[-1]
        if before.spoken and before.spoken[-1] not in ".,!?;:":
            before.spoken += ","
    if not end and re.search(r"[)\]]", tail):
        end = ","
    if not said:
        if end and words and words[-1].spoken and words[-1].spoken[-1] not in ".,!?;:":
            words[-1].spoken += end
        return ""
    said = said.rstrip(",") if end else said
    return said + end


def read(text, contract=True, known=()):
    """The text as a list of Word: each written word with the words said for it.
    known: abbreviations whose full name was already said (earlier in the same lesson)."""
    return _Reader(contract, known).read(text)


def speech(text, contract=True, known=()):
    """The text as it is said, as one string."""
    return joined(read(text, contract, known))


def joined(words):
    """The said words of a list of Word, as one string."""
    return re.sub(r"\s+([.,!?;:])", r"\1", " ".join(w.spoken for w in words if w.spoken))


# ---------- an answer of the tutor ----------
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]")
_ORDER = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth", "Tenth"]


def plain(markdown):
    """An answer (Markdown) as sentences to read aloud: no symbols, emojis, code or web
    addresses; headings and list items end like sentences; steps are said "First, ..."; a
    small table is read row by row."""
    text = re.sub(r"```.*?```", "\nThe example is on the screen.\n", markdown or "", flags=re.S)
    text = re.sub(r"\[\[[^\]]*\]\]", "", text)
    text = re.sub(r"!?\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", "the link on the screen", text)
    text = _EMOJI.sub("", text)
    out, table, steps = [], [], len(re.findall(r"^\s{0,1}\d+[.)]\s", text, re.M))

    def flush():
        if len(table) >= 2:
            head, rows = table[0], [r for r in table[1:] if not all(re.match(r"^:?-*:?$", c) for c in r)]
            if len(rows) <= 6 and len(head) <= 4:
                for r in rows:
                    out.append(r[0] + ": " + ", ".join((f"{h}, {c}" if h and len(head) > 2 else c) for h, c in zip(head[1:], r[1:]) if c) + ".")
            else:
                out.append("The table is on the screen.")
        table.clear()

    for line in text.split("\n"):
        if re.match(r"^\s*\|.*\|\s*$", line):
            table.append([re.sub(r"[*_`]", "", c).strip() for c in line.strip().strip("|").split("|")])
            continue
        flush()
        line = line.strip()
        if not line or re.match(r"^([-*_]\s*){3,}$", line):
            continue
        said = re.sub(r"^#{1,6}\s+|^>\s*", "", line)
        m = re.match(r"^(\d+)[.)]\s+(.*)$", said)
        if m and steps > 1:
            n = int(m.group(1))
            said = (_ORDER[n - 1] if 0 < n <= 10 else f"Step {n}") + ", " + _lower_first(re.sub(r"^\*+", "", m.group(2)))
        said = re.sub(r"^[-*•]\s+", "", said)
        said = re.sub(r"\*\*([^*]+)\*\*", r"\1", said)
        said = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"\1", said).replace("`", "").strip()
        said = re.sub(r"\*\*|__", "", said)
        if said and not re.search(r"[.!?:…,;][\"”')]*$", said):
            said += "."
        if said:
            out.append(re.sub(r":$", ".", said))
    flush()
    return "\n".join(out)


def _lower_first(text):
    """"The sender sends" after "First," -> "the sender sends"; a name or an abbreviation stays."""
    word = re.match(r"[A-Za-z']+", text)
    if word and word.group().istitle() and word.group().lower() in {
            "the", "a", "an", "it", "this", "that", "each", "every", "then", "when", "if", "you", "we", "your", "its", "find", "take",
            "send", "write", "add", "count", "now", "start", "look", "open", "make", "put", "use", "check", "compare", "divide", "after"}:
        return text[0].lower() + text[1:]
    return text


def pieces(text, first=140, most=320):
    """A long text cut at sentence ends for reading aloud: a short first piece, so the sound
    starts soon, then longer ones."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?…])[\"”')]*\s+|\n+", text or "") if s.strip()]
    out = []
    for s in sentences:
        limit = first if len(out) <= 1 else most
        if out and len(out[-1]) + len(s) + 1 <= limit:
            out[-1] += " " + s
        else:
            out.append(s)
    return out
