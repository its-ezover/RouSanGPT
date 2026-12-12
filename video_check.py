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
    "ip_address": r"subnet|address|mask|cidr|prefix", "router_architecture": r"router|switching fabric|input port|output port|queue", "dijkstra_table": r"dijkstra|link.state|shortest|routing",
    "distance_vector": r"distance.vector|bellman|routing|\brip\b", "switch_learning": r"switch|learning|mac (?:address|table)|forwarding table", "aloha": r"aloha|random access|collision|slot",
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
DRAWS = {"router_architecture": r"router (?:architecture|inside|internals)|inside (?:a|the) router|switching fabric|"
                                r"input ports?|output ports?",
         "longest_prefix_match": r"longest prefix|forwarding table|destination.based forwarding",
         "ip_fragmentation": r"fragment", "ip_address": r"\bsubnet|cidr|ip address(?:es|ing)?\b",
         "crc": r"\bcrc\b|cyclic redundancy", "internet_checksum": r"checksum",
         "dijkstra_table": r"dijkstra|link.state", "distance_vector": r"distance.vector|bellman",
         "switch_learning": r"self.learning|switch table", "tcp_congestion": r"congestion control|slow start",
         "tcp_rtt": r"\brtt\b|round.trip time estimat|timeout interval", "go_back_n": r"go.back.n",
         "selective_repeat": r"selective repeat", "encapsulation": r"encapsulation",
         "caesar": r"caesar", "playfair": r"playfair", "vigenere": r"vigen", "rail_fence": r"rail.fence",
         "extended_euclid": r"extended euclid", "gcd": r"\bgcd\b|euclid", "miller_rabin": r"miller",
         "chinese_remainder": r"chinese remainder", "modular_power": r"modular exponent|fast power"}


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
        intro = i == 1 and len(board.scenes) > 2
        n = words(scene.narration)
        most = video_beats.room_for(scene, high)          # a picture of many parts may take longer
        missed = [] if intro else video_beats.unsaid_parts(scene, scene.narration)
        level = video_beats.detail_level(getattr(board, "detail", "") or None)
        untaught = video_beats.untaught_bullets(scene, scene.narration, None, level) if 1 < i < len(board.scenes) \
            else []
        if untaught:
            n = video_beats.taught_sentences(level)
            found.append((i, WORDS, "these bullets are shown but never taught: "
                                    + "; ".join(f"'{b}'" for b in untaught)
                                    + (f". Teach each in at least {n} sentences (what it is and how it works)" if n > 1
                                       else ". Give each its own sentence about it (what it is and how it works)")
                                    + ", or replace the bullet with what the scene does teach"))
        if missed:
            found.append((i, WORDS, "the narration never explains these parts of its picture: "
                                    + "; ".join(missed[:8]) + ". Explain every part, one short sentence each"))
        if intro:
            if len(video_beats.split_sentences(scene.narration)) > video_beats.INTRO_SENTENCES:
                found.append((i, WORDS, "the introduction must be at most 2 sentences"))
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
    return found


def safe_question(board):
    """The storyboard without its "Pause and think" question when the question or its
    answer is empty, too long, or has a known mistake (the video then has no question)."""
    question, answer = board.think_question.strip(), board.think_answer.strip()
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


def make_safe(board, problems):
    """The storyboard with what is still wrong made safe (a new Storyboard; the old one is
    not changed): a scene whose picture cannot be drawn becomes bullets, and sentences
    or bullets with a known mistake are left out. A too long or too short narration
    is kept: it only makes the scene a little longer or shorter."""
    scenes = [s.model_copy(deep=True) for s in board.scenes]
    for i in sorted({i for i, kind, _ in problems if kind == PICTURE}):
        scene = scenes[i - 1]
        mine = [why for j, kind, why in problems if j == i and kind == PICTURE]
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
    return board.model_copy(update={"scenes": scenes})
