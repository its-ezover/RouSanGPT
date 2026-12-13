"""Checks a video storyboard before the video is made (plan step A2).

check_storyboard(board) lists the problems of each scene: names in a message exchange
that are not among the participants, a Dijkstra start node that is not in the graph,
header fields that do not fit in rows of 32 bits, an unknown explainer, the same
picture twice, a narration that is too short or too long, and the known course
mistakes of fact_check.py. video_tools.py asks Gemini once to fix only those scenes;
what is still wrong after that is made safe by make_safe(): the picture becomes
bullets, and a sentence with a known mistake is left out. Nothing here needs Gemini.
"""
import re

import fact_check
import visual_kit
from more_tools import _read_edge

NARRATION_WORDS = (35, 60)   # at Quick detail (video_beats.DETAILS has each level's)

# what each picture type needs (the limits of the drawing tools)
_SEQUENCE = ("sequence", "anim_message_exchange")
_EXPLAINER = ("explainer", "anim_explainer")

# problems that come from the picture (a scene with one of these becomes bullets)
PICTURE = "picture"
WORDS = "words"
MISTAKE = "mistake"
REQUEST = "request"        # a picture the student asked for is missing (nothing to make safe)
PICTURE_HINT = "hint"      # a picture would show it better (nothing to make safe)

# The words a scene about each picture uses (title or bullets). A figure whose words are
# not there is about something else: "Connecting via DHCP" with the encapsulation figure.
TOPIC_WORDS = {
    "gcd": r"gcd|greatest common|euclid", "extended_euclid": r"extended|euclid|bezout|inverse",
    "modular_inverse": r"inverse|multiplicative|\bmod", "modular_power": r"power|exponent|square|rsa|encrypt|decrypt|mod",
    "miller_rabin": r"miller|rabin|prime|primality", "chinese_remainder": r"chinese|crt|remainder",
    "gf2n_multiply": r"gf|galois|finite field|polynomial|multipl|xtime|aes",
    "gf2n_inverse": r"inverse|gf|galois|finite field", "caesar": r"caesar|shift|substitution|monoalphabetic",
    "vigenere": r"vigen|polyalphabetic|keyword|key ?stream|repeat", "playfair": r"playfair|digraph|5 ?(?:x|by) ?5|pairs? of letters", "rail_fence": r"rail|zig.?zag",
    "row_transposition": r"transposition|column", "vernam": r"vernam|one.time|xor|\botp\b",
    "encapsulation": r"encapsulat|header|stack|layer", "packet_vs_circuit": r"circuit|packet switch",
    "http_response_time": r"http|persistent|response time|pipelin", "stop_and_wait": r"stop.and.wait|utili[sz]|pipelin",
    "end_to_end_delay": r"delay|store.and.forward|transmission|propagation", "go_back_n": r"go.back|\bgbn\b|cumulative|resend|retransmi",
    "selective_repeat": r"selective|individual ack|buffer|retransmi", "tcp_rtt": r"\brtt|round.trip|timeout|estimat",
    "tcp_congestion": r"congestion|cwnd|slow start|reno|tahoe", "internet_checksum": r"checksum|complement|error detect",
    "crc": r"\bcrc|cyclic|generator|modulo.?2|\bxor|remainder|polynomial|error detect|redundan|divi", "longest_prefix_match": r"prefix|forwarding", "ip_fragmentation": r"fragment|\bmtu",
    "forwarding_routing": r"forward|rout|data plane|control plane", "hol_blocking": r"queue|buffer|block|hol\b|drop",
    "switching_fabrics": r"switching fabric|crossbar|memory|\bbus\b|interconnection",
    "packet_scheduling": r"schedul|\bfifo\b|priorit|round.robin|weighted fair|\bwfq\b|queue|drop",
    "ipv6_tunneling": r"ipv6|tunnel", "nat": r"\bnat\b|address translation|private|public", "flow_table":
    r"match|action|sdn|software.defined|generalized forwarding|openflow|flow table",
    "ip_address": r"subnet|address|mask|cidr|prefix", "router_architecture": r"router|switching fabric|input port|output port|queue", "dijkstra_table": r"dijkstra|link.state|shortest|routing",
    "distance_vector": r"distance.vector|bellman|routing|\brip\b",
    "cia_triad": r"\bcia\b|confidential|integrity|availab|security (?:objective|goal)",
    "security_attacks": r"attack|passive|active|eavesdrop|intercept",
    "feistel": r"feistel|\bdes\b|round|block cipher", "stream_cipher": r"stream|keystream|\brc4\b", "switch_learning": r"switch|learning|mac (?:address|table)|forwarding table", "aloha": r"aloha|random access|collision|slot",
}
TYPE_WORDS = {"anim_dijkstra": r"dijkstra|shortest|link.state|routing",
              "anim_sliding_window": r"window|pipelin|go.back|selective|sliding"}


_PRIME_SCENE = re.compile(r"prime (?:finite )?fields?|\bGF ?\(? ?p\b|\bGF of p\b|modulo a prime|mod a prime", re.I)
_UNFIT = "the scene is about a prime field"
_MODULUS = {"modular_inverse": (1, ["11", "26"]), "extended_euclid": (0, ["1759", "550"])}


def unfit_example(scene):
    """A problem when the figure's example does not fit the scene: a scene about a prime
    field (GF(p)) whose inverse is taken modulo a number that is not prime."""
    kind = scene.explainer_kind.strip().lower()
    if scene.diagram_type not in _EXPLAINER or kind not in _MODULUS:
        return None
    if not _PRIME_SCENE.search(" ".join([scene.title, *scene.bullets, scene.narration])):
        return None
    where, default = _MODULUS[kind]
    inputs = list(scene.explainer_inputs) or default
    try:
        n = abs(int(str(inputs[where]).strip()))
        a = abs(int(str(inputs[1 - where]).strip()))
    except (ValueError, IndexError):
        return None
    if kind == "modular_inverse" and a >= n:
        return f"{_UNFIT}: the number ({a}) must be smaller than the modulus ({n}), for example [\"3\", \"7\"]"
    if n < 2 or any(n % d == 0 for d in range(2, int(n ** 0.5) + 1)):
        return (f"{_UNFIT}, but its figure works modulo {n}, which is not prime: give "
                f"explainer_inputs with a prime modulus (for example {'[\"3\", \"7\"]' if where else '[\"7\", \"3\"]'})")
    return None


def off_topic(scene):
    """A problem when the scene's picture is about another topic than the scene, or None."""
    kind = scene.diagram_type
    pattern = TOPIC_WORDS.get(scene.explainer_kind.strip().lower()) if kind in _EXPLAINER else TYPE_WORDS.get(kind)
    if not pattern:
        return None
    text = " ".join([scene.title, *scene.bullets, scene.narration])   # the narration says what is shown too
    if re.search(pattern, text, re.I):
        return None
    shown = scene.explainer_kind if kind in _EXPLAINER else kind
    return (f"the picture ({shown}) is not about this scene's subject ('{scene.title}'): choose the picture "
            "that shows this scene's subject, or make the scene about what the picture shows")


# ---------- the right picture with the right numbers ----------
# A figure drawn with the slides' example (inputs []) or with numbers of its own, while
# the student asked for other numbers, teaches the wrong calculation; a figure of
# another kind (the integer inverse modulo 256 for an inverse in GF(2^8)) teaches the
# wrong method. Both are problems of the picture: Gemini fixes the scene once, else a
# known fix is made here (fitting_fix), else the scene becomes bullets.

_GF = re.compile(r"\bgf\s*\(\s*2\s*\^|\bgf\(2|galois|\baes\b|\{[0-9a-f]{1,4}\}|\b0x[0-9a-f]+\b", re.I)
_INTEGER_KINDS = ("gcd", "extended_euclid", "modular_inverse", "modular_power")
_ARP = re.compile(r"\barp\b|address resolution", re.I)
_BROADCAST = re.compile(r"ff[-:]ff[-:]ff", re.I)       # the ARP request goes to FF-FF-FF-FF-FF-FF
ARP_EXCHANGE = (["Host A", "Host B"],
                ["Host A -> Host B: ARP request, broadcast to FF-FF-FF-FF-FF-FF: who has IP 137.196.7.14?",
                 "Host B -> Host A: ARP reply, unicast: 137.196.7.14 is at MAC 58-23-D7-FA-20-B0"])


def _hex_values(text):
    """GF(2^n) values written {57} or 0x57, as numbers."""
    return [int(a or b, 16) for a, b in re.findall(r"\{([0-9a-fA-F]{1,4})\}|\b0[xX]([0-9a-fA-F]{1,4})\b", text)]


def _plain_numbers(text):
    """The whole numbers of a sentence, without GF(2^8), x^8, {57}, 0x57 or "an 8-scene video"."""
    text = re.sub(r"\bgf\s*\(\s*\d+\s*(?:\^\s*\d+)?\s*\)|\bx\s*\^\s*\d+|\{[0-9a-fA-F]{1,4}\}|\b0[xX][0-9a-fA-F]+\b|"
                  r"\b\d+[- ]scenes?\b", " ", text, flags=re.I)
    return [int(n) for n in re.findall(r"(?<![\w.])\d+(?![\w.]\d)", text)]


def _sentences(request):
    return [" ".join(x.split()) for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])", str(request or "")) if x.strip()]


def asked_numbers(kind, request):
    """[(ordered inputs or None, the numbers)] that the student's request gives for a figure
    of this kind: "the inverse of 550 mod 1759" -> ([550, 1759] for modular_inverse)."""
    kind = kind.strip().lower()
    found = []
    for sentence in _sentences(request):
        gf = bool(_GF.search(sentence))
        if kind in ("gf2n_multiply", "gf2n_inverse"):
            if not gf:
                continue
            for part in re.split(r"(?i)\bthen\b|;", sentence):
                wanted = r"multipl|product|\btimes\b" if kind == "gf2n_multiply" else r"inverse"
                values = _hex_values(part)
                if re.search(wanted, part, re.I) and values:
                    count = 2 if kind == "gf2n_multiply" else 1
                    found.append((values[:count], values[:count]))
            continue
        if gf:
            continue
        nums = _plain_numbers(sentence)
        if kind == "gcd" and re.search(r"\bgcd\b|greatest common", sentence, re.I) and \
                not re.search(r"extended|inverse", sentence, re.I):
            m = re.search(r"gcd\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", sentence, re.I)
            found.append(([int(m.group(1)), int(m.group(2))] if m else None, set(nums[:2])))
        elif kind in ("modular_inverse", "extended_euclid") and re.search(r"inverse|extended euclid", sentence, re.I):
            m = re.search(r"inverse of (\d+) (?:mod|modulo) (\d+)", sentence, re.I)
            if m:
                a, n = int(m.group(1)), int(m.group(2))
                found.append(([a, n] if kind == "modular_inverse" else [n, a], {a, n}))
            elif len(nums) >= 2:
                found.append((None, set(nums[:2])))
        elif kind == "modular_power":
            m = re.search(r"(\d+)\s*\^\s*(\d+)\s*(?:mod|modulo)\s*(\d+)", sentence, re.I)
            if m:
                found.append(([int(g) for g in m.groups()], {int(g) for g in m.groups()}))
        elif kind == "miller_rabin" and re.search(r"miller|rabin", sentence, re.I):
            n, a = re.search(r"\bn\s*=\s*(\d+)", sentence), re.search(r"\ba\s*=\s*(\d+)", sentence)
            if n and a:
                found.append(([int(n.group(1)), int(a.group(1))], {int(n.group(1)), int(a.group(1))}))
    return found


def rsa_numbers(request):
    """{"p", "q", "e", "n", "phi", "d", "m", "c"} when the request sets RSA's p, q and e (and a
    message): what RSA's encryption and decryption pictures must compute; else None."""
    text = str(request or "")
    if not re.search(r"\brsa\b", text, re.I):
        return None
    got = {k: re.search(rf"\b{k}\s*=\s*(\d+)", text) for k in ("p", "q", "e")}
    if not all(got.values()):
        return None
    p, q, e = (int(got[k].group(1)) for k in ("p", "q", "e"))
    n, phi = p * q, (p - 1) * (q - 1)
    try:
        d = pow(e, -1, phi)
    except ValueError:
        return None
    out = {"p": p, "q": q, "e": e, "n": n, "phi": phi, "d": d}
    m = re.search(r"\b(?:message|plaintext|m)\s*(?:=\s*|is\s+)?(\d+)\b", text, re.I)
    if m and int(m.group(1)) < n:
        out["m"] = int(m.group(1))
        out["c"] = pow(out["m"], e, n)
    return out


def _input_values(kind, inputs):
    """A figure's inputs as numbers (GF values as their bits), or None when they cannot be read."""
    import finite_field_tools as ff
    try:
        if kind.startswith("gf2n"):
            count = 2 if kind == "gf2n_multiply" else 1
            return [ff.parse_gf2(x) for x in inputs[:count]]
        return [int(n) for x in inputs for n in re.findall(r"-?\d+", str(x))]
    except (ValueError, TypeError):
        return None


def _rsa_role(scene, request=""):
    """"encrypt" or "decrypt" when the scene is RSA's encryption or decryption, else ""."""
    title = scene.title
    text = " ".join([scene.title, *scene.bullets, scene.narration, "RSA" if rsa_numbers(request) else ""])
    if not re.search(r"\brsa\b", text, re.I) or re.search(r"key gen|generat|comput\w* d\b|"
                                                       r"find(?:ing)? d\b|choos", title, re.I):
        return ""
    if re.search(r"decrypt", title, re.I):
        return "decrypt"
    if re.search(r"encrypt", title, re.I):
        return "encrypt"
    return ""


def wrong_picture(scene, request=""):
    """[(problem, the fields that fix it or None)] when a scene's picture is not the one its
    subject needs, or does not have the numbers the student gave."""
    out = []
    kind = scene.explainer_kind.strip().lower() if scene.diagram_type in _EXPLAINER else ""
    text = " ".join([scene.title, *scene.bullets, scene.narration])
    title = scene.title
    gf = bool(_GF.search(text))
    rsa = rsa_numbers(request)

    def asked(k):
        return [want for want, _ in asked_numbers(k, request) if want]
    role = _rsa_role(scene, request)
    if kind in _INTEGER_KINDS and not gf:          # the student's GF value read as a plain number: {95} as 95
        typed = {int(f"{v:x}") for k in ("gf2n_inverse", "gf2n_multiply") for want in asked(k) for v in want
                 if f"{v:x}".isdigit()}
        if typed & set(_input_values(kind, scene.explainer_inputs) or []):
            gf = True

    if kind in ("gcd", "extended_euclid", "modular_inverse") and gf and re.search(r"inverse", title + " " +
                                                                                 " ".join(scene.bullets), re.I):
        want = asked("gf2n_inverse")
        out.append(("an inverse in GF(2^n) is found with polynomials, not integers: use explainer_kind "
                    "gf2n_inverse with the element in hexadecimal (for example [\"0x95\"]), never an integer "
                    "inverse modulo 256",
                    {"explainer_kind": "gf2n_inverse", "explainer_inputs": [f"0x{want[0][0]:02X}"]} if want else None))
    elif kind in _INTEGER_KINDS and gf and re.search(r"multipl|product", title + " " + " ".join(scene.bullets), re.I) \
            and not role:
        want = asked("gf2n_multiply")
        out.append(("a multiplication in GF(2^n) is done with polynomials (shift and XOR): use explainer_kind "
                    "gf2n_multiply with a and b in hexadecimal (for example [\"0x57\", \"0x83\"])",
                    {"explainer_kind": "gf2n_multiply", "explainer_inputs": [f"0x{v:02X}" for v in want[0]]}
                    if want else None))
    elif kind in ("gcd", "extended_euclid", "modular_inverse") and re.search(r"polynomial", title, re.I):
        out.append(("polynomial arithmetic needs a polynomial example: use explainer_kind gf2n_multiply (or "
                    "polynomial addition with XOR), never the integer gcd table",
                    {"explainer_kind": "gf2n_multiply", "explainer_inputs": []}))
    if role and (scene.diagram_type not in _EXPLAINER or kind != "modular_power"):
        fix = None
        if rsa and ("c" in rsa or role == "encrypt" and "m" in rsa):
            fix = {"diagram_type": "anim_explainer", "explainer_kind": "modular_power",
                   "explainer_inputs": [str(rsa["m"]), str(rsa["e"]), str(rsa["n"])] if role == "encrypt" else
                   [str(rsa["c"]), str(rsa["d"]), str(rsa["n"])]}
        if scene.diagram_type in _EXPLAINER or fix:
            out.append((f"RSA {role}ion is a power modulo n: use explainer_kind modular_power with "
                        f"{'[m, e, n]' if role == 'encrypt' else '[c, d, n]'}" +
                        (f", here {fix['explainer_inputs']}" if fix else "") + ", never gcd or Euclid's table", fix))
    elif role and rsa and kind == "modular_power":
        values = _input_values(kind, scene.explainer_inputs) or []
        want = [rsa["m"], rsa["e"], rsa["n"]] if role == "encrypt" and "m" in rsa else \
            [rsa["c"], rsa["d"], rsa["n"]] if role == "decrypt" and "c" in rsa else None
        if want and values[:3] != want:
            out.append((f"RSA {role}ion with p = {rsa['p']}, q = {rsa['q']} and e = {rsa['e']} computes "
                        f"{want[0]}^{want[1]} mod {want[2]}: explainer_inputs must be "
                        f"{[str(v) for v in want]} (the exact exponent, never shortened)",
                        {"explainer_inputs": [str(v) for v in want]}))
    if _ARP.search(title) and not (scene.diagram_type in _SEQUENCE and
                                   _BROADCAST.search(" ".join(scene.sequence_messages))):
        out.append(("ARP is a message exchange: use diagram_type anim_message_exchange, a broadcast ARP request "
                    "to FF-FF-FF-FF-FF-FF ('who has this IP address?') and a unicast ARP reply; never the IP "
                    "address picture",
                    {"diagram_type": "anim_message_exchange", "sequence_participants": list(ARP_EXCHANGE[0]),
                     "sequence_messages": list(ARP_EXCHANGE[1])}))
    if kind and not out:
        wanted = asked_numbers(kind, request)
        if wanted:
            values = _input_values(kind, scene.explainer_inputs) if scene.explainer_inputs else []
            given = set(values or [])
            if not any(set(nums) <= given for _, nums in wanted):
                order = next((w for w, _ in wanted if w), None)
                shown = [f"0x{v:02X}" for v in order] if order and kind.startswith("gf2n") else \
                    [str(v) for v in order] if order else None
                listed = [f"0x{v:02X}" for v in wanted[0][1]] if kind.startswith("gf2n") else sorted(wanted[0][1])
                out.append((f"the student gave the numbers {listed} for this {kind} picture, but its "
                            f"explainer_inputs are {list(scene.explainer_inputs) or '[] (the slides example)'}: put "
                            f"the student's numbers in explainer_inputs" + (f", {shown}" if shown else ""),
                            {"explainer_inputs": shown} if shown else None))
    named = next((k for k, words in DRAWS.items() if re.search(words, title, re.I)), "")
    if kind and named and named != kind and not re.search(TOPIC_WORDS.get(kind, "$^"), title, re.I) and \
            not any(p.startswith("the student gave") for p, _ in out):
        out.append((f"the title '{title}' names {named.replace('_', ' ')}, but the picture is {kind}: choose the "
                    "picture of the title's subject", None))
    return out


def fitting_fix(scene, request=""):
    """The scene with its picture fixed by a known fix (the right kind and numbers), or None."""
    for _, fix in wrong_picture(scene, request):
        if fix:
            fixed = scene.model_copy(update=fix)
            if not picture_problems(fixed) and not wrong_picture(fixed, request):
                return fixed
    return None


# pictures a student names, and the scene types that are that picture
_ASKED = [(re.compile(r"\bflow ?chart", re.I), ("flowchart",), "a flowchart"),
          (re.compile(r"\btopolog|\bnetwork (?:layout|path)|\bshow the network\b", re.I), ("topology",),
           "a network layout (topology)"),
          (re.compile(r"\bheaders?\b(?! (?:are|is) added)", re.I), ("packet_header",), "a packet header")]


def missing_pictures(board, request):
    """[(scene number, problem)] for each picture the student's request names that no
    scene has: the problem goes to the scene (not the first or the last) whose title
    and bullets share the most words with the request's sentence."""
    if not request or len(board.scenes) < 3:
        return []
    found = []
    sentences = [" ".join(x.split()) for x in re.split(r"(?<=[.!?])\s+", request) if x.strip()]
    for pattern, types, name in _ASKED:
        asked = [x for x in sentences if pattern.search(x)]
        if not asked or any(sc.diagram_type in types for sc in board.scenes):
            continue
        if types == ("packet_header",) and not re.search(r"\b(tcp|udp|ip|ipv4|ipv6)\b", asked[0], re.I):
            continue
        want = set(re.findall(r"[a-z]{4,}", asked[0].lower()))
        middle = range(1, len(board.scenes) - 1)
        best = max(middle, key=lambda k: (len(want & set(re.findall(r"[a-z]{4,}", (
            board.scenes[k].title + " " + " ".join(board.scenes[k].bullets)).lower()))),
            board.scenes[k].diagram_type == "none"))
        found.append((best + 1, f"the student asked for {name} ('{asked[0][:160]}') but no scene has it: "
                                f"make this scene that picture (diagram_type {types[0]})"))
    return found


def _messages(scene):
    """The problems of a message exchange (names must come from the participants)."""
    found = []
    names = [p.strip() for p in scene.sequence_participants if p.strip()]
    if len(names) < 2:
        return ["a message exchange needs at least 2 participants"]
    if scene.diagram_type == "anim_message_exchange" and not 2 <= len(names) <= 5:
        found.append(f"use 2 to 5 participants, not {len(names)}")
    if not 1 <= len(scene.sequence_messages) <= 8:
        found.append(f"use 1 to 8 messages, not {len(scene.sequence_messages)}")
    for msg in scene.sequence_messages:
        try:
            route, _ = msg.split(":", 1)
            sender, receiver = [s.strip() for s in route.split("->")]
        except ValueError:
            found.append(f"message '{msg}' is not written 'Sender -> Receiver: label'")
            continue
        missing = [n for n in (sender, receiver) if n not in names]
        if missing:
            found.append(f"message '{msg}' uses {', '.join(repr(n) for n in missing)}, "
                         f"which is not in sequence_participants {names}")
    return found


def _dijkstra(scene):
    nodes = set()
    for edge in scene.graph_edges:
        try:
            a, b, cost = _read_edge(edge)
        except ValueError:
            return [f"edge '{edge}' is not written 'A-B:cost'"]
        if cost < 0:
            return [f"edge '{edge}' has a negative cost"]
        nodes |= {a, b}
    if not nodes:
        return ["graph_edges is empty"]
    found = []
    if len(nodes) > 8:
        found.append(f"use at most 8 nodes, not {len(nodes)}")
    if scene.graph_source.strip() not in nodes:
        found.append(f"graph_source '{scene.graph_source}' is not in graph_edges (nodes: {sorted(nodes)})")
    return found


def _header(scene):
    """Fields must fill rows of 32 bits: none may cross from one row to the next, and a
    field longer than 32 bits starts a row and fills whole rows."""
    if not scene.header_fields:
        return ["header_fields is empty"]
    used = 0
    for field in scene.header_fields:
        try:
            label, bits = field.rsplit(":", 1)
            bits = int(bits)
            if bits <= 0:
                raise ValueError
        except ValueError:
            return [f"field '{field}' is not written 'Field name:bits'"]
        if bits > 32:
            if used or bits % 32:
                return [f"field '{field}' must start a row and fill whole rows of 32 bits"]
        elif used + bits > 32:
            return [f"field '{field}' crosses into the next 32-bit row ({used} bits are used "
                    "in this row): check the field sizes"]
        else:
            used = (used + bits) % 32
    if used:
        return [f"the last row has {used} bits, not 32: check the field sizes"]
    return []


# The real layouts of the headers the course draws (as in the slides): a header scene
# about one of them always uses this, so the sizes never depend on Gemini.
STANDARD_HEADERS = {
    "TCP": ["Source port:16", "Destination port:16", "Sequence number:32",
            "Acknowledgment number:32", "Head len:4", "Not used:4",
            "Flags (CEUAPRSF):8", "Receive window:16", "Checksum:16",
            "Urgent data pointer:16", "Options (variable length):32",
            "Application data (variable length):32"],
    "UDP": ["Source port:16", "Destination port:16", "Length:16", "Checksum:16",
            "Application data (message):32"],
    "IPv4": ["Version:4", "Head len:4", "Type of service:8", "Datagram length (bytes):16",
             "16-bit identifier:16", "Flags:3", "Fragment offset:13", "Time to live:8",
             "Upper-layer protocol:8", "Header checksum:16", "Source IP address:32",
             "Destination IP address:32", "Options (if any):32", "Data (variable length):32"],
    "IPv6": ["Version:4", "Traffic class:8", "Flow label:20", "Payload length:16",
             "Next header:8", "Hop limit:8", "Source address (128 bits):128",
             "Destination address (128 bits):128", "Data (variable length):32"],
}
_HEADER_WORDS = re.compile(r"\bheaders?\b|\bsegment format\b|\bdatagram format\b", re.I)


def standard_header(scene):
    """The name of the course header a scene is about ("TCP", "UDP", "IPv4", "IPv6"), or
    None. Read from the title first, then the bullets and the fields."""
    for text in (scene.title, " ".join(scene.bullets) + " " + " ".join(scene.header_fields)):
        if re.search(r"\bIPv6\b", text, re.I):
            return "IPv6"
        if re.search(r"\bTCP\b", text):
            return "TCP"
        if re.search(r"\bUDP\b", text):
            return "UDP"
        if re.search(r"\b(IPv4|IP)\b", text):
            return "IPv4"
    return None


def use_standard_headers(board):
    """The storyboard with every header scene about TCP, UDP or IP drawn with the real
    field sizes. A scene without a picture whose title is about such a header (for
    example "Inspecting the TCP Header") gets the header picture too."""
    scenes = []
    for scene in board.scenes:
        kind = standard_header(scene)
        about_header = scene.diagram_type == "packet_header" or (
            scene.diagram_type == "none" and _HEADER_WORDS.search(scene.title))
        if kind and about_header:
            scene = scene.model_copy(update={"diagram_type": "packet_header",
                                             "header_fields": list(STANDARD_HEADERS[kind])})
        scenes.append(scene)
    return board.model_copy(update={"scenes": scenes})


# "explainer" is the code's word for a course figure; a student should never hear it
_JARGON = re.compile(r"\bexplainer(?:\s+(?:table|picture|figure|diagram|animation|chart))?\b", re.I)


def plain_words(text):
    """Text without the code's own words: "the explainer table" -> "the figure"."""
    return _JARGON.sub("figure", text or "")


_DANGLING = re.compile(r"\b(?:to|of|the|a|an|and|or|with|for|by|from|in|on|at|as|than|per|"
                       r"up to [a-z]+)$", re.I)


def bullet_problems(scene):
    """Bullets that stop in the middle of a phrase ("acknowledge up to byte")."""
    found = []
    for bullet in scene.bullets:
        text = bullet.strip().rstrip(".!?")
        if _DANGLING.search(text) and not re.search(r"up to (?:date|\d)", text, re.I):
            found.append(f"the bullet '{bullet}' stops in the middle of a phrase: "
                         "write a complete phrase of at most 8 words")
        if _JARGON.search(bullet):
            found.append(f"the bullet '{bullet}' says 'explainer': say what the figure shows")
    if _JARGON.search(scene.narration):
        found.append("the narration says 'explainer': call it the figure, the table or the chart "
                     "it really is, and say what it shows")
    return found


def _explainer(scene):
    try:
        visual_kit.build(scene.explainer_kind, scene.explainer_inputs)
    except Exception as e:
        return [f"explainer '{scene.explainer_kind}' with inputs {scene.explainer_inputs} "
                f"cannot be drawn: {str(e)[:120]}"]
    return []


def picture_problems(scene):
    """What is wrong with a scene's picture ([] when it can be drawn)."""
    kind = scene.diagram_type
    if kind in _SEQUENCE:
        return _messages(scene)
    if kind == "anim_dijkstra":
        return _dijkstra(scene)
    if kind == "packet_header":
        return _header(scene)
    if kind in _EXPLAINER:
        return _explainer(scene)
    if kind in ("topology", "flowchart"):
        return [] if scene.topology_dot.strip() else ["topology_dot is empty"]
    if kind == "course_slide":
        return _course_slide(scene)
    if kind == "anim_packet_flow":
        nodes = [n for n in scene.flow_nodes if n.strip()]
        found = [] if 2 <= len(nodes) <= 6 else [f"use 2 to 6 flow_nodes, not {len(nodes)}"]
        if not 1 <= scene.flow_packets <= 6:
            found.append(f"flow_packets is 1 to 6, not {scene.flow_packets}")
        return found
    if kind == "anim_sliding_window":
        found = [] if 3 <= scene.window_total <= 12 else [f"window_total is 3 to 12, not {scene.window_total}"]
        if not 1 <= scene.window_size <= 6:
            found.append(f"window_size is 1 to 6, not {scene.window_size}")
        if re.search(r"\b(lost|loss|lose|drops?|dropped|timeouts?|timed out|resen[dt]|retransmi)", scene.narration, re.I):
            found.append("the sliding window animation cannot show a lost packet: for a loss use an "
                         "explainer (go_back_n or selective_repeat, inputs [window, packets, lost packets])")
        return found
    return []


def zoom_box(zoom):
    """A course slide's zoom box (left, top, right, bottom from 0 to 1), or None for
    the whole slide (also when the box makes no sense or is tiny)."""
    if not zoom or len(zoom) != 4:
        return None
    left, top, right, bottom = (float(v) for v in zoom)
    if 0 <= left < right <= 1 and 0 <= top < bottom <= 1 and (right - left) * (bottom - top) >= 0.04:
        return left, top, right, bottom
    return None


def _course_slide(scene):
    import slide_images
    name = scene.slide_file.strip()
    count = slide_images.slide_count(name) if name else None
    if not count:
        return [f"there is no lecture file '{name}' with slides: choose one from the list or another picture"]
    if not 1 <= scene.slide_number <= count:
        return [f"{name} has slides 1 to {count}, not {scene.slide_number}"]
    if slide_images.is_blank(name, scene.slide_number):
        return [f"slide {scene.slide_number} of {name} is empty"]
    if scene.slide_zoom and not zoom_box(scene.slide_zoom):
        return ["slide_zoom must be [] or [left, top, right, bottom] from 0 to 1, not too small"]
    import video_beats
    off = sorted({n for sentence in video_beats.split_sentences(scene.narration)
                  for n in video_beats.off_slide_numbers(scene, sentence)})
    if off:
        return [f"the narration says {', '.join(off[:6])}, which slide {scene.slide_number} does not show: say only "
                "the numbers written on the slide, or choose the slide that shows them"]
    return []


def _picture_key(scene):
    """Two scenes show 'the same picture' when type and kind match (explainers differ by kind)."""
    kind = scene.diagram_type
    if kind == "none":
        return None
    if kind in _EXPLAINER:      # still or built step by step: the same figure
        return "explainer", scene.explainer_kind.strip().lower().replace(" ", "_").replace("-", "_")
    if kind == "course_slide":                 # two different slides are two pictures
        return kind, scene.slide_file.strip().lower(), scene.slide_number
    return (kind,)


def words(text):
    return len(re.findall(r"[A-Za-z0-9']+", text))


_POINTS_AT_PICTURE = re.compile(
    r"\b(?:look at|see|watch|notice|in|on) (?:the|this) (?:diagram|chart|figure|table|animation|graph|drawing|picture)"
    r"|\b(?:this|the) (?:diagram|chart|figure|table|animation|graph) (?:here |below |above )?"
    r"(?:shows|compares|illustrates|displays)", re.I)


def same_topic(a, b):
    """True when two scenes teach the same thing (their titles and bullets share most
    of their words)."""
    import video_beats
    x = set(video_beats._stems(a.title + " " + " ".join(a.bullets)))
    y = set(video_beats._stems(b.title + " " + " ".join(b.bullets)))
    shared = x & y
    title = set(video_beats._stems(a.title)) & set(video_beats._stems(b.title))
    return len(shared) >= 3 and len(shared) >= 0.6 * min(len(x), len(y)) or \
        len(title) >= 2 and len(title) >= 0.75 * min(len(video_beats._stems(a.title)), len(video_beats._stems(b.title)))


def missed_headings(scene, section):
    """The headings of a scene's section ("Title: heading; heading") that its bullets and
    narration never name: their short name (CIDR), or their main words (both of a
    longer one)."""
    import video_beats
    text = " ".join(scene.bullets) + " " + scene.narration
    said = set(re.findall(r"[a-z0-9]+", text.lower()))

    def named(piece):
        key = video_beats._key_words(piece)
        short = video_beats._acronym(piece)
        caps = [c.lower() for c in re.findall(r"\b[A-Z]{3,}\d?\b", piece)]   # "CIDR: Classless InterDomain Routing"
        if any(c in said or video_beats.spelled_out(c, text) for c in caps + ([short] if short else [])):
            return True
        need = len(key) if (short or caps) else min(2, len(key))    # a named term: its short name or all of it
        return not key or sum(any(video_beats._same_word(w, t) for t in said) for w in key) >= need
    return [heading for heading in video_beats.section_headings(section)       # one of its topics is enough
            if not any(named(p) for p in re.split(r"\s+and\s+|,\s*|:\s*", heading) if p.strip())]


def covers(scene, section):
    """True when a scene is about its section (they share words)."""
    import video_beats
    mine = set(video_beats._stems(" ".join(scene.bullets) + " " + scene.narration))   # what it says, not its title
    return len(mine & set(video_beats._stems(section))) >= 2


def drawable(scene):
    """The picture that would show a bullet-only scene's subject ("explainer kind" or
    "packet_header"), or "" when nothing fits."""
    if scene.diagram_type != "none":
        return ""
    title = scene.title
    if _HEADER_WORDS.search(title) and re.search(r"\b(?:tcp|udp|ip|ipv4|datagram|segment)\b", title, re.I):
        return "packet_header"
    for kind, words in DRAWS.items():
        if re.search(words, title, re.I):
            return f"explainer {kind}"
    return ""


# Titles that a figure shows better than bullets (kind: what the title says)
DRAWS = {"forwarding_routing": r"forwarding (?:vs\.?|versus|and) routing|data plane (?:and|vs\.?|versus) (?:the )?"
                               r"control plane|two key network.layer functions",
         "switching_fabrics": r"switching fabric|crossbar|switching via (?:memory|(?:a )?bus)",
         "packet_scheduling": r"packet scheduling|scheduling (?:polic|disciplin|mechanism)|\bfifo\b|round.robin|"
                              r"weighted fair|\bwfq\b|priority (?:queu|schedul)",
         "hol_blocking": r"head.of.(?:the.)?line|\bhol blocking|input port queu|output port queu|buffer management|"
                         r"how much buffering",
         "ipv6_tunneling": r"ipv6 tunnel|tunnel\w* (?:for |of )?ipv6|ipv6 transition|from ipv4 to ipv6",
         "nat": r"\bnat\b|network address translation",
         "flow_table": r"generalized forwarding|match plus action|match.action|\bopenflow\b|flow table|\bsdn\b",
         "router_architecture": r"router (?:architecture|inside|internals)|inside (?:a|the) router|switching fabric|"
                                r"input ports?|output ports?",
         "longest_prefix_match": r"longest prefix|forwarding table|destination.based forwarding",
         "ip_fragmentation": r"fragment", "ip_address": r"(?<!another )\bsubnet|cidr|ip address(?:es|ing)?\b",
         "crc": r"\bcrc\b|cyclic redundancy", "internet_checksum": r"checksum",
         "packet_vs_circuit": r"circuit switching|packet switching (?:vs\.?|versus)",
         "end_to_end_delay": r"sources of (?:packet )?delay|packet delay|nodal delay|end.to.end delay|"
                             r"transmission delay|loss and delay|queu\w* delay|caravan",
         "http_response_time": r"persistent|http connections|response time",
         "stop_and_wait": r"stop.and.wait|rdt ?3\.0|pipelined protocols",
         "aloha": r"aloha|random access", "cia_triad": r"cia triad|security objectives",
         "security_attacks": r"security attacks|passive attacks?|active attacks?",
         "feistel": r"feistel", "stream_cipher": r"stream ciphers?",
         "gf2n_inverse": r"multiplicative inverse in gf|inverse in gf|polynomial gcd",
         "gf2n_multiply": r"polynomial arithmetic|polynomials over gf|polynomial division|gf\(2\^n\)|"
                          r"gf\(2\^8\) multiplication|gf\(2\^3\)|xtime|n.bit word",
         "dijkstra_table": r"dijkstra|link.state", "distance_vector": r"distance.vector|bellman",
         "switch_learning": r"self.learning|switch table|ethernet switch",
         "tcp_congestion": r"congestion control|slow start|\baimd\b|tahoe|reno",
         "tcp_rtt": r"\brtt\b|round.trip time|timeout interval", "go_back_n": r"go.back.n",
         "selective_repeat": r"selective repeat", "encapsulation": r"encapsulation",
         "caesar": r"caesar", "playfair": r"playfair", "vigenere": r"vigen", "rail_fence": r"rail.fence",
         "extended_euclid": r"extended euclid", "gcd": r"(?<!polynomial )\bgcd\b|euclid", "miller_rabin": r"miller",
         "chinese_remainder": r"chinese remainder", "modular_power": r"modular exponent|fast power",
         "modular_inverse": r"form gf\(p\)|\bgf\(p\)|prime fields?"}


def check_storyboard(board, request=""):
    """[(scene number from 1, kind, problem)] where kind is PICTURE, WORDS, MISTAKE or
    REQUEST. request: the student's own words (pictures they name must be there)."""
    import video_beats
    found, seen = [], {}
    low, high = video_beats.DETAILS[video_beats.detail_level(getattr(board, "detail", "") or None)]["words"]
    import video_tools
    words_here = video_tools.scene_words(board)
    if words_here:
        low, high = words_here
    if high is None:
        high = 10 ** 6                        # Settings > Videos > Length: no limit
    sections = list(getattr(board, "sections", []) or [])
    for i, scene in enumerate(board.scenes, start=1):
        for problem in picture_problems(scene):
            found.append((i, PICTURE, problem))
        for problem in (off_topic(scene), unfit_example(scene)):
            if problem:
                found.append((i, PICTURE, problem))
        for problem, _ in wrong_picture(scene, request):
            found.append((i, PICTURE, problem))
        key = _picture_key(scene)
        if key in seen:
            found.append((i, PICTURE, f"the same picture ({scene.diagram_type} "
                                      f"{scene.explainer_kind}".strip() + f") as scene {seen[key]}: "
                                      "choose a different one"))
        elif key:
            seen[key] = i
        for problem in bullet_problems(scene):
            found.append((i, WORDS, problem))
        if scene.diagram_type == "none" and _POINTS_AT_PICTURE.search(scene.narration):
            found.append((i, WORDS, "the narration talks about a picture (a diagram, chart, figure, table or "
                                    "animation), but this scene has only bullet points: talk about the "
                                    "bullet points, or give the scene that picture"))
        wrong = video_beats.picture_mismatch(scene, scene.narration)
        if wrong:
            found.append((i, WORDS, wrong))
        filler = [s for s in video_beats.split_sentences(scene.narration) if video_beats.is_filler(s)]
        if filler:
            found.append((i, WORDS, f"'{filler[0][:70]}' is filler: it says nothing to learn; leave it out"))
        internal = [s for s in video_beats.split_sentences(scene.narration) if video_beats.internal_talk(s)]
        if internal:
            found.append((i, WORDS, f"'{internal[0][:70]}' talks about how the video is made (line or row numbers, "
                                    "boxes, zooming): leave that out and say the idea itself"))
        reading = [s for s in video_beats.split_sentences(scene.narration) if video_beats.is_reading(s)]
        if reading:
            found.append((i, WORDS, f"'{reading[0][:70]}' tells how to read the picture: leave it out and say "
                                    "what each step does instead"))
        if len(scene.bullets) > 5:                # a slide shows 5: the rest would never be seen or taught
            found.append((i, WORDS, f"{len(scene.bullets)} bullets is too many: at most 5 (join two close ones)"))
        intro = i == 1 and len(board.scenes) > 2
        n = words(scene.narration)
        most = video_beats.room_for(scene, high)          # a picture of many parts may take longer
        missed = [] if intro else video_beats.unsaid_parts(scene, scene.narration)
        level = video_beats.detail_level(getattr(board, "detail", "") or None)
        untaught = video_beats.untaught_bullets(scene, scene.narration, None, level) if 1 < i < len(board.scenes) \
            else []
        if untaught:
            need = video_beats.taught_sentences(level)        # (n stays the word count)
            found.append((i, WORDS, "these bullets are shown but never taught: "
                                    + "; ".join(f"'{b}'" for b in untaught)
                                    + (f". Teach each in at least {need} sentences (what it is and how it works)"
                                       if need > 1 else
                                       ". Give each its own sentence about it (what it is and how it works)")
                                    + ", or replace the bullet with what the scene does teach"))
        if missed:
            found.append((i, WORDS, "the narration never explains these parts of its picture: "
                                    + "; ".join(missed[:8]) + ". Explain every part, one short sentence each"))
        if intro:
            most = 1 + len(scene.bullets) if scene.bullets else video_beats.INTRO_SENTENCES
            if len(video_beats.split_sentences(scene.narration)) > most:
                found.append((i, WORDS, f"the introduction must be at most {most} sentences: one opening question, "
                                        "then one sentence that explains each bullet"))
        elif getattr(board, "chapter", "") and i == len(board.scenes):
            if n > most:                      # a chapter's summary: one line a section, shorter is fine
                found.append((i, WORDS, f"the narration has {n} words, more than {most}"))
        elif not (low * 0.85 if getattr(board, "chapter", "") else low) <= n <= most:
            found.append((i, WORDS, f"the narration has {n} words, not {low} to {most}"))
        if sections and 1 < i < len(board.scenes) and i - 2 < len(sections):
            section = sections[i - 2]
            missed = missed_headings(scene, section)
            total = len(section.split(": ", 1)[-1].split("; "))
            whole = getattr(board, "length", "") == "full"        # no limit: every heading is taught
            if not covers(scene, section) or (missed and (whole or len(missed) * 2 > total)):
                found.append((i, WORDS, f"this scene must teach its own section: {section}"
                                        + (f". It leaves out: {'; '.join(missed)}" if missed else "")))
            others = [t for t in getattr(board, "topics", []) or [] if t != section]
            for sentence, name in video_beats.off_picture(scene, scene.narration, section, others)[:2]:
                found.append((i, WORDS, f"'{sentence[:70]}' is about {name}, which another scene teaches and this "
                                        "picture does not show: leave it out (one topic per scene)"))
        twin = next((j for j, other in enumerate(board.scenes[:i - 1], start=1) if same_topic(scene, other)), None)
        if twin and 1 < i < len(board.scenes):
            found.append((i, WORDS, f"it teaches the same topic as scene {twin}: give it a different topic"))
        better = drawable(scene) if 1 < i < len(board.scenes) else ""
        if better and better.split()[-1] not in {s.explainer_kind for s in board.scenes} | \
                {s.diagram_type for s in board.scenes}:
            found.append((i, PICTURE_HINT, f"this subject can be drawn: show it with a picture "
                                           f"(diagram_type {'packet_header' if better == 'packet_header' else 'explainer or anim_explainer, explainer_kind ' + better.split()[-1]}), not bullets only"))
        for sentence, fact in fact_check.mistakes(scene.narration + "\n" + "\n".join(scene.bullets)):
            found.append((i, MISTAKE, f"'{sentence}' is wrong: {fact}"))
    found += [(i, REQUEST, problem) for i, problem in missing_pictures(board, request)]
    found += _key_fact_problems(board, request)
    last = board.scenes[-1] if board.scenes else None
    if last is not None and len(board.scenes) > 2 and last.diagram_type != "none" and \
            not getattr(board, "next_part", ""):
        found.append((len(board.scenes), PICTURE, "the last scene must be the short SUMMARY: diagram_type none, one "
                                                   "bullet for each main idea of the video, one sentence for each "
                                                   "bullet and one closing sentence"))
    return found


def _key_fact_problems(board, request):
    """The topic's key facts (key_facts.json) that the script does not say, in the scene
    they belong to, and a missing prediction question when the video works out a result."""
    import course_facts
    import video_beats
    topic = f"{request} {board.video_title}"
    found = []
    for fact, k in course_facts.missing_facts(topic, board.scenes):
        if k is not None:
            found.append((k + 1, WORDS, f"it must SAY {fact.get('name', 'this')}: \"{fact['say']}\""))
    worked = [i for i, sc in enumerate(board.scenes[1:-1], start=2) if video_beats.worked_example(sc)]
    if worked and not (getattr(board, "predict_question", "") or "").strip() and \
            not course_facts.prediction(topic, board.scenes):
        found.append((worked[0], WORDS, "this scene works out a result: set predict_question (the student guesses "
                                        f"the result first), predict_answer and predict_before = {worked[0]}"))
    return found


# "3, 2, 1." or "Three, two, one!" written into a question or its answer: the card
# shows its own countdown, so it is never said
COUNTDOWN = re.compile(r"[\s,.;:!-]*\b(?:3|three)\s*[,.]?\s*(?:2|two)\s*[,.]?\s*(?:1|one)\b(?:\s*\.\.\.)?[\s,.;:!-]*",
                       re.I)


def no_countdown(text):
    """The text without a countdown ("3, 2, 1.") that only the picture shows."""
    out = COUNTDOWN.sub(" ", str(text or ""))
    out = re.sub(r"\s+", " ", out).strip(" ,;:-")
    return out + "." if out and out[-1] not in ".!?" else out


def safe_question(board):
    """The storyboard without its "Pause and think" question when the question or its
    answer is empty, too long, or has a known mistake (the video then has no question).
    A countdown written into them is taken out (the card shows its own)."""
    question, answer = no_countdown(board.think_question), no_countdown(board.think_answer)
    if (question, answer) != (board.think_question.strip(), board.think_answer.strip()):
        board = board.model_copy(update={"think_question": question, "think_answer": answer})
    if (question and answer and words(question) <= 25 and words(answer) <= 45
            and not fact_check.mistakes(question + "\n" + answer)):
        return board
    return board.model_copy(update={"think_question": "", "think_answer": ""})


def as_text(problems):
    """The problems as lines for Gemini, grouped by scene."""
    lines = []
    for i in sorted({i for i, _, _ in problems}):
        lines.append(f"Scene {i}:")
        lines += [f"  - {text}" for j, _, text in problems if j == i]
    return "\n".join(lines)


def _without_mistakes(text, joiner=" "):
    wrong = {sentence for sentence, _ in fact_check.mistakes(text)}
    if not wrong:
        return text
    kept = [s for s in re.split(r"(?<=[.!?])\s+", text) if s.strip() not in wrong]
    return joiner.join(kept).strip()


def make_safe(board, problems, request=""):
    """The storyboard with what is still wrong made safe (a new Storyboard; the old one is
    not changed): a scene whose picture cannot be drawn becomes bullets, and sentences
    or bullets with a known mistake are left out. A too long or too short narration
    is kept: it only makes the scene a little longer or shorter."""
    scenes = [s.model_copy(deep=True) for s in board.scenes]
    for i in sorted({i for i, kind, _ in problems if kind == PICTURE}):
        scene = scenes[i - 1]
        mine = [why for j, kind, why in problems if j == i and kind == PICTURE]
        fixed = fitting_fix(scene, request)
        if fixed is not None and not [p for p in picture_problems(fixed)]:     # a known fix: the right picture
            scenes[i - 1] = fixed
            continue
        if all(why.startswith(_UNFIT) for why in mine):     # only its example is wrong: fix the numbers
            fitting = {"modular_inverse": ["3", "7"], "extended_euclid": ["1759", "550"]}
            scenes[i - 1] = scene.model_copy(update={"explainer_inputs":
                                                     fitting.get(scene.explainer_kind.strip().lower(), [])})
            continue
        blank = {name: ([] if isinstance(value, list) else 0 if isinstance(value, int) else "")
                 for name, value in scene.model_dump().items()
                 if name not in ("title", "bullets", "narration", "diagram_type")}
        scenes[i - 1] = scene.model_copy(update={"diagram_type": "none", **blank})
    for i in sorted({i for i, kind, _ in problems if kind == MISTAKE}):
        scene = scenes[i - 1]
        bullets = [b for b in scene.bullets if not fact_check.mistakes(b)] or [scene.title]
        narration = _without_mistakes(scene.narration) or ". ".join(bullets) + "."
        scenes[i - 1] = scene.model_copy(update={"narration": narration, "bullets": bullets})
    import video_beats
    for k, scene in enumerate(scenes):               # never "each arrow is one message, time goes down"
        said = video_beats.split_sentences(scene.narration)
        kept = [s for s in said if not video_beats.is_reading(s)]
        if kept and len(kept) < len(said):
            scenes[k] = scene.model_copy(update={"narration": " ".join(kept)})
    return board.model_copy(update={"scenes": scenes})
