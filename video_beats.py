"""Pictures that follow the voice (plan phase C).

C1, voice timing: edge-tts says when each word is spoken (tts.py). Here the words are
matched to the narration's sentences, so we know when each sentence starts and when
a given word ("here", "this", "look") is said.
"""
import re

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def split_sentences(text):
    """The sentences of a narration, in order (never empty strings)."""
    return [s.strip() for s in _SENTENCE_END.split(text or "") if s.strip()]


MAX_SKIP = 12          # letters of the text that may be left unspoken between two words


def _norm(text):
    return re.sub(r"[^0-9a-z]+", "", text.lower())


def sentence_words(text, words):
    """For each sentence of `text`: the spoken words in it, as [(word, start_s, end_s)].
    words: what tts.synthesize gave, in speaking order. Words that cannot be found
    in the text are left out; a sentence can end up with no words."""
    sentences = split_sentences(text)
    spans, joined = [], ""
    for s in sentences:                       # where each sentence is in the joined text
        start = len(joined)
        joined += _norm(s)
        spans.append((start, len(joined)))
    found = [[] for _ in sentences]
    cursor = 0
    for word, start, end in words or []:
        w = _norm(str(word))
        if not w:
            continue
        at = joined.find(w, cursor)
        if at < 0 or at - cursor > MAX_SKIP:  # not in the text (or far ahead): skip it
            continue
        cursor = at + len(w)
        for k, (a, b) in enumerate(spans):
            if a <= at < b:
                found[k].append((str(word), float(start), float(end)))
                break
    return found


def sentence_times(text, words):
    """[(sentence, start_s, end_s)] for each sentence, or None when the timing is missing
    or does not fit (a sentence without words, or times that go backwards): the video
    then works as before."""
    sentences = split_sentences(text)
    per = sentence_words(text, words)
    if not sentences or any(not w for w in per):
        return None
    times = [(s, w[0][1], w[-1][2]) for s, w in zip(sentences, per)]
    starts = [t[1] for t in times]
    if starts != sorted(starts):
        return None
    return times


# ---------- time to think: a pause after a result, so a beginner can follow the maths ----------
_BINARY = re.compile(r"(?<![01])[01]{8}(?![01])")
_MATH = re.compile(r"=|\bequals?\b|\bminus\b|\bplus\b|\btimes\b|\bdivided\b|\bto the (?:power|\d)|\^|"
                   r"\bgives?\b[^.]*\d|\bleaves?\b[^.]*\d|\bAND\b|\bXOR\b|\bremainder\b", re.I)
PAUSE_BINARY = 1.6         # seconds after a sentence that shows bits
PAUSE_MATH = 1.1           # after a calculation
PAUSE_MEANING = 0.9        # after the "So ..." sentence that says what a result means


def thinking_pause(sentence):
    """Seconds of silence after a sentence, so the student can follow it: bits, a
    calculation, or what a result means; 0 for the others."""
    if _BINARY.search(sentence):
        return PAUSE_BINARY
    if _MATH.search(sentence) and re.search(r"\d", sentence):
        return PAUSE_MATH
    if re.match(r"\s*So\b", sentence):
        return PAUSE_MEANING
    return 0.0


def word_time(text, words, sentence_index, word):
    """When `word` (for example "here") is first said in that sentence; None if it is not."""
    per = sentence_words(text, words)
    if not 0 <= sentence_index < len(per) or not word:
        return None
    target = _norm(word)
    for w, start, _ in per[sentence_index]:
        if _norm(w) == target:
            return start
    return None


# ---------- C2: beats (one narration sentence + one thing on screen) ----------
# The drawing code works out the steps of each scene first (message arrows, Dijkstra
# iterations, sliding-window rounds, table rows, bullets); then one Gemini call writes
# one sentence per step (video_tools.add_beats), and the steps are timed to the voice.

MOODS = ("calm", "happy", "thinking", "surprised", "nervous", "proud")
ENTRANCE = ("fade_in", "fly_in", "wipe", "grow", "typewriter", "draw")
EMPHASIS = ("pulse", "color", "box", "underline", "count_up")
EXIT = ("fade_out", "fly_out")
POINTERS = ("arrow", "laser", "circle", "spotlight", "magnifier", "callout", "check", "cross")
EFFECTS = ENTRANCE + EMPHASIS + EXIT + ("motion_path",) + POINTERS
MAX_BEATS = 8              # sentences in one scene (Quick; see DETAILS)

# How much a video explains (Settings > Videos > Detail, or the plan card). Every step of
# a picture gets its own sentences, and the picture waits on that step until they are
# said; the levels differ in how many steps a picture is cut into and how much is said
# about each one.
#   max_steps  steps of one picture (longer ones are grouped: "letters 4 to 8")
#   max_beats  sentences in one scene
#   per_step   what is said about each step (for the prompt)
#   no_steps   sentences of a scene that has no steps
#   words      the script's narration per scene (video_check)
DETAILS = {
    "quick": dict(label="Quick", max_steps=6, max_beats=10, no_steps="3 to 5", words=(35, 60), teach_max=2,
                  per_step="ONE short sentence per step (at most 15 words): its key fact and what it means; "
                           "the picture shows the rest, so never read a whole row aloud",
                  teach="ONE or TWO sentences: what the main term means, and why it matters"),
    "normal": dict(label="Normal", max_steps=8, max_beats=26, no_steps="4 to 7", words=(45, 110), teach_max=6,
                   per_step="ONE OR TWO sentences per step: the operation with its numbers, and what it means",
                   teach="the WHY in one sentence, every TERM in a few everyday words, and the FORMULA said in "
                         "words"),
    "detailed": dict(label="Detailed", max_steps=12, max_beats=40, no_steps="6 to 10", words=(60, 160),
                     teach_max=10,
                     per_step="TWO OR THREE sentences per step, like a teacher at the board: (1) what happens "
                              "now, in the subject's words (which packet, row, letter or bit), (2) the "
                              "operation done in this step, said with its numbers and their meaning (for example "
                              "\"1066 goes into 1970 once, with 904 left over\"), (3) WHY it is done or what it "
                              "tells us",
                     teach="the WHY (the problem it solves), then every TERM in everyday words, the FORMULA with "
                           "what each letter stands for: one idea per sentence"),
    # everything and extras, never cut: no word limit, no step grouping, up to 30 scenes (an hour is fine)
    "full": dict(label="Full details", max_steps=10 ** 6, max_beats=10 ** 6, no_steps="10 or more",
                 words=(160, None), teach_max=10 ** 6,
                 per_step="THREE TO FIVE sentences per step, like a teacher at the board with all the time in the "
                          "world: (1) what happens now, in the subject's words, (2) the operation with ALL its "
                          "numbers and their meaning, (3) WHY it is done, (4) what would go wrong otherwise or a "
                          "common mistake, (5) how it connects to the steps before",
                 teach="the WHY (the problem it solves and its history), then every TERM in everyday words, the "
                       "FORMULA with what each letter stands for, an everyday comparison, and where it is used in "
                       "real networks: one idea per sentence"),
}
DEFAULT_DETAIL = "detailed"


def detail_level(value=None):
    """A known detail level: value, or the one in Settings, or Detailed."""
    value = value.strip().lower() if isinstance(value, str) else None    # "Detailed ", 5, [] ...
    if value in DETAILS:
        return value
    try:
        import settings
        return settings.video_detail()
    except Exception:
        return DEFAULT_DETAIL


def group_steps(texts, frames, limit):
    """At most `limit` steps: neighbours joined ("a; b") when there are more. Returns
    (texts, frames): the frame of a group is the animation step where it starts."""
    if len(texts) <= limit:
        return [merge_events(t) for t in texts], list(frames)
    size = -(-len(texts) // limit)
    out_t, out_f = [], []
    for k in range(0, len(texts), size):
        out_t.append(merge_events("; ".join(texts[k:k + size])))
        out_f.append(frames[k])
    return out_t, out_f


def _list(numbers):
    numbers = [str(n) for n in numbers]
    return numbers[0] if len(numbers) == 1 else ", ".join(numbers[:-1]) + " and " + numbers[-1]


# events of the window protocols said one by one ("the sender sends packet 0; the sender
# sends packet 1; ...") and how neighbours of the same kind are said together
_EVENTS = [
    (re.compile(r"^the sender sends packet (\d+)( again)?(, but it is lost on the way)?$"),
     lambda m: ("send", m.group(2) or ""), lambda key, ns: f"the sender sends packet{'s' if len(ns) > 1 else ''} "
                                                         f"{_list(ns)}{key[1]}"),
    (re.compile(r"^the receiver gets packet (\d+) in order, delivers it and sends ACK \1$"),
     lambda m: ("ok",), lambda key, ns: (f"the receiver gets packets {_list(ns)} in order, delivers them and sends "
                                         f"ACKs {_list(ns)}") if len(ns) > 1 else
     f"the receiver gets packet {ns[0]} in order, delivers it and sends ACK {ns[0]}"),
    (re.compile(r"^the receiver gets packet (\d+) out of order: it discards it and sends ACK (\d+) again$"),
     lambda m: ("discard", m.group(2)), lambda key, ns: (f"the receiver gets packets {_list(ns)} out of order: it "
                                                         f"throws them away and sends ACK {key[1]} again each time")
     if len(ns) > 1 else f"the receiver gets packet {ns[0]} out of order: it throws it away and sends ACK {key[1]} "
                         f"again"),
    (re.compile(r"^the receiver gets packet (\d+) out of order: it keeps it in its buffer and sends ACK \1$"),
     lambda m: ("buffer",), lambda key, ns: (f"the receiver gets packets {_list(ns)} out of order: it keeps them in "
                                             f"its buffer and sends ACKs {_list(ns)}") if len(ns) > 1 else
     f"the receiver gets packet {ns[0]} out of order: it keeps it in its buffer and sends ACK {ns[0]}"),
    (re.compile(r"^ACK (\d+) reaches the sender: everything up to packet \1 is acknowledged and the window slides$"),
     lambda m: ("slide",), lambda key, ns: (f"ACKs {_list(ns)} reach the sender: everything up to packet {ns[-1]} "
                                            f"is acknowledged and the window slides") if len(ns) > 1 else
     f"ACK {ns[0]} reaches the sender: everything up to packet {ns[0]} is acknowledged and the window slides"),
    (re.compile(r"^ACK (\d+) reaches the sender: packet \1 is marked as acknowledged$"),
     lambda m: ("mark",), lambda key, ns: (f"ACKs {_list(ns)} reach the sender: packets {_list(ns)} are marked as "
                                           f"acknowledged") if len(ns) > 1 else
     f"ACK {ns[0]} reaches the sender: packet {ns[0]} is marked as acknowledged"),
    (re.compile(r"^a duplicate ACK (\d+) reaches the sender: nothing new is acknowledged, the window stays$"),
     lambda m: ("dup", m.group(1)), lambda key, ns: (f"{len(ns)} duplicate ACK {key[1]}s reach the sender: "
                                                     f"nothing new is acknowledged, the window stays") if len(ns) > 1
     else f"a duplicate ACK {key[1]} reaches the sender: nothing new is acknowledged, the window stays"),
]


_COUNTED = r"(?:packet|ack|segment|fragment|frame|datagram|row|column|round|sample|bit|byte|router|host|node|" \
           r"link|entry|letter|rail|message|block|word|interval|slot|user|object|connection)"
_ONE_NUMBER = re.compile(rf"^(.*?\b)({_COUNTED})\s+(\d+)(\b.*)$", re.I)


def _one_number(event):
    """(wording with the number taken out, the number) for an event with exactly one
    number, right after a counted noun ("the sender sends packet 3"), and no "it" after
    it (which would have to become "them"); else None."""
    if len(re.findall(r"(?<![A-Za-z\d.])\d+(?:\.\d+)?(?![A-Za-z])", event)) != 1 or \
            re.search(r"\bits?\b", event, re.I):                 # a number in a name (R1) is not counted
        return None
    m = _ONE_NUMBER.match(event)
    return ((m.group(1), m.group(2), m.group(4)), m.group(3)) if m else None


def _say_general(key, numbers):
    head, noun, tail = key[1]
    if len(numbers) == 1:
        return f"{head}{noun} {numbers[0]}{tail}"
    if head.strip().lower() in ("", "the", "a") and re.match(r"\s+[a-z]+s\b", tail):   # the subject: plural verb
        verb = tail.split()[0]
        tail = tail.replace(verb, _base_verb(verb), 1)
    return f"{head}{noun}{'' if noun.lower().endswith('s') else 's'} {_list(numbers)}{tail}"


def merge_events(text):
    """A step's events with neighbours of the same kind said together, so a beginner can
    follow: "the sender sends packets 0, 1 and 2; packet 2 is lost on the way" instead of
    three sentences. Only neighbours are joined (what an ACK makes happen stays after it);
    any other event is kept as it is."""
    events = [e.strip() for e in str(text).split("; ") if e.strip()]
    out = []                                  # [key or None, numbers, text or wording, lost]
    for event in events:
        for pattern, key_of, say in _EVENTS:
            m = pattern.match(event)
            if m:
                key = key_of(m)
                lost = [m.group(1)] if key[0] == "send" and m.group(3) else []
                if out and out[-1][0] == key:
                    out[-1][1].append(m.group(1))
                    out[-1][3] += lost
                else:
                    out.append([key, [m.group(1)], say, lost])
                break
        else:
            general = _one_number(event)
            if general and out and out[-1][0] == ("general", general[0]):
                out[-1][1].append(general[1])
            elif general:
                out.append([("general", general[0]), [general[1]], _say_general, []])
            else:
                out.append([None, [], event, []])
    said = []
    for key, numbers, say, lost in out:
        said.append(say if key is None else say(key, numbers))
        if lost:
            said.append(f"packet{'s' if len(lost) > 1 else ''} {_list(lost)} {'are' if len(lost) > 1 else 'is'} "
                        "lost on the way")
    return "; ".join(said)


# pictures that are built step by step in a video (except at Quick detail); a still
# figure or message diagram is built up the same way, following the voice
BUILT = ("anim_explainer", "anim_message_exchange", "anim_dijkstra", "anim_sliding_window", "anim_packet_flow")


def built_in_video(scene, detail):
    """The picture type a scene really gets in a video: at Normal and Detailed, a still
    course figure is built step by step ("explainer" -> "anim_explainer"), and so is a
    message diagram that the animation can draw ("sequence" -> "anim_message_exchange").
    At Quick too, a short table (its rows are its steps, at most max_steps of them) is
    built row by row, each row lit while its sentence is said, and a short message
    exchange draws each arrow with its sentence; other figures stay still."""
    quick = detail_level(detail) == "quick"
    most = DETAILS["quick"]["max_steps"]
    if scene.diagram_type == "explainer":
        try:
            import explainers  # noqa: F401
            import visual_kit
            visual = visual_kit.build(scene.explainer_kind, scene.explainer_inputs)
            rows = visual.get("all_rows") or (visual.get("details") or {}).get("rows") or []
            lit = visual.get("lit_steps")               # the whole figure from the start, one part lit a step
            if visual["steps"] > 1 and (not quick or (visual["steps"] <= most and (lit or len(rows) == visual["steps"]))):
                return "anim_explainer"
        except Exception:
            pass
    if scene.diagram_type == "sequence" and 2 <= len(scene.sequence_participants) <= 5 \
            and 2 <= len(scene.sequence_messages) <= (most if quick else 8):
        return "anim_message_exchange"
    return scene.diagram_type
POINT_WORDS = ("here", "this", "these", "look", "watch", "see", "notice")


# what each picture is, so the narration calls it right (never "this table" for a timeline)
FIGURE_NAMES = {
    "go_back_n": "a timing diagram: sender and receiver timelines with packets and ACKs as arrows",
    "selective_repeat": "a timing diagram: sender and receiver timelines with packets and ACKs as arrows",
    "stop_and_wait": "a timing diagram: sender and receiver timelines", "end_to_end_delay": "a timing diagram "
    "of one packet crossing the links", "tcp_congestion": "a line chart of cwnd per round",
    "aloha": "a line chart of efficiency", "packet_vs_circuit": "a bar chart of probabilities",
    "http_response_time": "a bar chart of response times", "encapsulation": "a diagram of the protocol layers",
    "forwarding_routing": "a diagram: one router forwarding (left) and a network with a routing path (right)",
    "hol_blocking": "a diagram of the inside of a router with input queues",
    "switching_fabrics": "a diagram of three switching fabrics side by side (memory, bus, crossbar)",
    "packet_scheduling": "a diagram of queues and the order packets leave (FIFO, priority, round robin, WFQ)",
    "ipv6_tunneling": "a diagram of six routers in a row and the datagrams under the links",
    "nat": "a diagram of a home network, a NAT router and a server, with the translation table",
    "flow_table": "a table of match-plus-action rules",
    "ip_address": "a diagram of the address bits", "router_architecture": "a diagram of the inside of a router", "switch_learning": "a diagram of a switch and its table",
    "crc": "a long division with XOR", "caesar": "a cipher figure", "vigenere": "a cipher figure",
    "playfair": "a cipher figure with the 5 by 5 grid", "rail_fence": "a cipher figure with the zigzag",
    "row_transposition": "a cipher figure with the grid", "vernam": "a cipher figure with the bits",
}
TYPE_NAMES = {"none": "bullet points", "sequence": "a message diagram", "anim_message_exchange": "a message diagram",
              "anim_dijkstra": "a network graph with the shortest paths", "anim_sliding_window": "a row of packets "
              "with the sliding window", "anim_packet_flow": "an animation of packets crossing routers",
              "packet_header": "a header diagram", "topology": "a network layout", "flowchart": "a flowchart",
              "course_slide": "a lecture slide"}


def picture_name(scene):
    """What the scene's picture is, in a few words."""
    if scene.diagram_type in ("explainer", "anim_explainer"):
        kind = scene.explainer_kind.strip().lower()
        return FIGURE_NAMES.get(kind, "a table")
    return TYPE_NAMES.get(scene.diagram_type, "a picture")


NARRATED_STEPS = 3     # a long run of steps (letters, bits, table rows): only the first 3 are told, the rest are
                       # shown quickly without words (FAST_STEP seconds each, captions only), then the result
FAST_LEAST = 2         # ...when at least this many steps would be shown quickly (else every step is told)


def fast_caption(visual, k, text):
    """A short caption for a step shown without words: the table's row ("q = 1, r = 904"), or
    the first part of the step's sentence."""
    rows, columns = visual.get("all_rows"), (visual.get("details") or {}).get("columns")
    if rows and columns and k < len(rows):
        cells = [(re.sub(r"\s*\(.*?\)", "", str(c)).split(" = ")[0].strip(), str(v).strip())
                 for c, v in zip(columns, rows[k]) if str(v).strip() not in ("", "-")]
        line = ""
        for name, value in cells:                 # whole cells only, never one cut in half
            cell = value if name.lower() in ("value", "result", "step") or not name else f"{name} = {value}"
            if line and len(line) + len(cell) + 2 > 70:
                break
            line = f"{line}, {cell}" if line else cell
    else:
        line = re.split(r";|, because\b|, so\b", str(text))[0]
    line = " ".join(line.split()).strip(" ,;:")
    if not re.match(r"[a-z]\w{0,2}(?:_?\w)?\s*[=(]|[a-z]\b", line):     # "a = 162", "r1 = 1", "x is" stay lower case
        line = line[:1].upper() + line[1:]
    return line[:90] if len(line) <= 90 else line[:line.rfind(" ", 0, 88)] + " ..."


def slide_text_lines(scene):
    """The text lines of a "course_slide" scene's slide ([] when they are not known)."""
    if scene.diagram_type != "course_slide" or not scene.slide_file.strip():
        return []
    try:
        import slide_lines
        return slide_lines.lines(scene.slide_file, scene.slide_number)
    except Exception:
        return []


_LINE_TALK = re.compile(r",?\s*(?:(?:as\s+)?(?:shown|written|seen)\s+)?(?:in|on|at|from|see)\s+(?:the\s+)?"
                        r"(?:slide'?s?\s+)?lines?\s+\d+(?:\s*(?:and|to|-)\s*\d+)?\b|\(?\blines?\s+\d+\)?(?=\s*[,.!?:;])",
                        re.I)


def unlined(sentence):
    """A sentence without the slide line it names ("...1.50 Mbps in line 12." -> "...1.50
    Mbps."): the line number is for the camera, never said."""
    out = re.sub(r"\b(look|see|glance)\s+at\s+(?:the\s+)?(?:slide'?s?\s+)?lines?\s+\d+(?:\s*(?:and|to|-)\s*\d+)?\b",
                 r"\1 here", sentence, flags=re.I)
    out = re.sub(r"\s*\(\s*(?:see\s+|on\s+|in\s+)?lines?\s+\d+[^)]{0,12}\)", "", out, flags=re.I)
    out = _LINE_TALK.sub("", out)
    if out == sentence:
        return sentence
    out = re.sub(r"\s+([,.!?;:])", r"\1", out).strip().lstrip(",;: ")
    return out[:1].upper() + out[1:]


# words about how the video is made, never said: "in line 4", "row 9", "the box", "zooming in"
INTERNAL = re.compile(r"\b(?:lines?|rows?)\s+\d+\b|\b(?:this|that|the next|each|the top|the first|the last) line\b|"
                      r"\bzoom(?:s|ed|ing)?\b|\b(?:highlight(?:ed)?|orange|red|this|that|"
                      r"the)\s+box(?:es)?\b|\bboxed\b|\bhighlighted\b", re.I)
MEANING = re.compile(r"^\s*(?:so|this means|that means|which means|in other words|the (?:take-?away|lesson|result) is|"
                     r"bottom line|in short)\b", re.I)
_CALCULATION = re.compile(r"\d\s*(?:[=*/x×+]|times|divided|over)\s*[\d.(]|=\s*\.?\d", re.I)


def internal_talk(sentence):
    """The words of a sentence about how the video is made ("line 4", "the box"), or ""."""
    m = INTERNAL.search(sentence)
    return m.group(0) if m else ""


def worked_example(scene):
    """True for a scene that works out a result with numbers: a calculated figure, or a
    lecture slide whose lines calculate (it must end by saying what the result means)."""
    kind = scene.diagram_type
    if kind in ("explainer", "anim_explainer"):
        try:
            return bool(scene_steps(scene).get("facts")) and bool(re.search(r"\d", scene.narration))
        except Exception:
            return False
    if kind == "course_slide":
        lines = slide_text_lines(scene)
        calc = sum(1 for line in lines if _CALCULATION.search(line["text"]))
        return calc >= 2 and len(re.findall(r"\d+(?:\.\d+)?", scene.narration)) >= 3
    return False


def ends_with_meaning(beats):
    """True when the last sentence says what the result means ("So the cache is faster...")."""
    return bool(beats) and bool(MEANING.search(beats[-1].sentence)) and not beats[-1].sentence.rstrip().endswith("?")


def slide_numbers(scene):
    """The numbers written on a "course_slide" scene's slide, or None when its text is
    not known (then nothing is checked)."""
    found = slide_text_lines(scene)
    if not found:
        return None
    import course_facts
    import slide_lines
    facts = course_facts.facts_for(" ".join([scene.title, *(line["text"] for line in found)]))   # worked out by code
    return [n for text in [*(line["text"] for line in found), *facts.values()] for n in slide_lines.numbers_in(text)]


def off_slide_numbers(scene, sentence):
    """The numbers a sentence of a "course_slide" scene says that its slide does not show."""
    shown = slide_numbers(scene)
    if shown is None:
        return []
    import slide_lines
    return slide_lines.unsupported(unlined(sentence), shown)


def without_internal(beats):
    """The beats without a sentence about how the video is made ("look at the box"); a
    step's own sentence is kept with those words taken out."""
    out = []
    for b in beats:
        if not internal_talk(b.sentence):
            out.append(b)
        elif b.step >= 0:
            out.append(b.model_copy(update={"sentence": unlined(b.sentence)}))
    return out or list(beats)


def on_slide_only(scene, beats):
    """A lecture slide scene without the sentences that say a number its slide does not
    show (the student sees the slide: the voice never says another number)."""
    if scene.diagram_type != "course_slide":
        return beats
    kept = [b for b in beats if not off_slide_numbers(scene, b.sentence)]
    if len(kept) < len(beats):
        print(f"  (left out {len(beats) - len(kept)} sentence(s) of '{scene.title[:30]}' with numbers that are not "
              "on its slide)", flush=True)
    return kept or beats


def scene_steps(scene, detail=None):
    """{"steps": [text of each step], "frames": [animation step where each starts] or
    None, "anchors": [names that can be pointed at], "facts": the figure's result}.
    Steps are given when the scene's picture is built step by step and every step can
    be told in words; long pictures are grouped into at most max_steps steps. A course
    figure ends with one more step: the result, and why it is right."""
    kind = scene.diagram_type
    limit = DETAILS[detail_level(detail)]["max_steps"]
    steps, frames, anchors, facts = [], None, [], ""     # never the title: an arrow to it points at nothing
    fast = []                                            # [(animation step, caption)] shown without words
    import teaching
    lesson = teaching.TYPE_LESSONS.get(kind)
    try:
        if kind == "none":
            steps = [b for b in scene.bullets[:5]]
            anchors += [f"bullet {k + 1}" for k in range(len(steps))]
        elif kind in ("sequence", "anim_message_exchange"):
            anchors += list(scene.sequence_participants)
            anchors += [f"message {k + 1}" for k in range(len(scene.sequence_messages))]
            if kind == "anim_message_exchange":
                msgs = [m.strip() for m in scene.sequence_messages]
                steps, frames = group_steps(msgs, list(range(len(msgs))), limit)
        elif kind == "anim_dijkstra":
            from animation_tools import _what_changes
            from more_tools import dijkstra_shortest_paths
            result = dijkstra_shortest_paths(scene.graph_edges, scene.graph_source)
            if "error" not in result:
                texts = _what_changes(result["steps"])
                steps, frames = group_steps(texts, list(range(len(texts))), limit)
                anchors += list(result["shortest_distances"])
        elif kind == "anim_sliding_window":
            total = max(3, min(int(scene.window_total or 8), 12))
            win = max(1, min(int(scene.window_size or 3), 6, total))
            texts = [f"the ACK for packet {r} arrives, packet {r} turns green and the window slides to "
                     f"packets {r + 1} to {min(r + win, total - 1)}" if r + 1 < total else
                     f"the ACK for the last packet, {r}, arrives: every packet is acknowledged"
                     for r in range(total)]
            steps, frames = group_steps(texts, list(range(total)), limit)
            anchors += ["window"] + [f"packet {k}" for k in range(total)]
        elif kind == "anim_packet_flow":
            anchors += list(scene.flow_nodes)
            if 2 <= len(scene.flow_nodes) <= 6:
                from animation_tools import packet_flow_events
                texts = [t for _, t in packet_flow_events(scene.flow_nodes, scene.flow_packets or 4)]
                steps, frames = group_steps(texts, list(range(len(texts))), limit)
        elif kind == "packet_header":
            anchors += [f.rsplit(":", 1)[0].strip() for f in scene.header_fields]
            lesson = teaching.header_lesson(scene.header_fields)
        elif kind in ("topology", "flowchart"):
            anchors += _graph_nodes(scene.topology_dot) + ["picture"]
        elif kind == "course_slide":
            found = slide_text_lines(scene)
            anchors += [f"line {k}" for k in range(1, len(found) + 1)] if found else ["picture"]
        elif kind in ("explainer", "anim_explainer"):
            import explainers  # noqa: F401  (registers the kinds)
            import visual_kit
            visual = visual_kit.build(scene.explainer_kind, scene.explainer_inputs)
            # a table built row by row: "row" is the row highlighted in the step being told
            anchors += ["row"] if kind == "anim_explainer" and (visual.get("details") or {}).get("rows") \
                else ["picture"]
            anchors += list(visual_kit.parts_of(visual))       # the parts the figure marks ("input ports")
            facts = str(visual.get("result") or "")
            lesson = visual.get("lesson")
            texts = visual.get("step_texts") or []
            if kind == "anim_explainer" and len(texts) == visual["steps"]:
                said = [(k, t) for k, t in enumerate(texts) if str(t).strip()]
                lit = visual.get("lit_steps") and len(said) <= limit    # its last lit part is the result
                if not lit and len(said) - NARRATED_STEPS >= FAST_LEAST:   # the first steps told, the rest quick
                    fast = [(k, fast_caption(visual, k, t)) for k, t in said[NARRATED_STEPS:]]
                    said = said[:NARRATED_STEPS]
                steps, frames = group_steps([t for _, t in said], [k for k, _ in said], limit if lit else
                                            max(1, limit - 1))
                if not lit:
                    quick = (f" (the other {len(fast)} steps are shown on screen quickly, without words: never "
                             "narrate them; say the result)") if fast else ""
                    steps.append("the result" + quick + ": " + facts + (f"; {lesson['because']}" if lesson and
                                                                         lesson.get("because") else ""))
                    frames.append(visual["steps"])       # after the last step: everything is drawn
    except Exception:
        steps, frames, fast = [], None, []
    return {"steps": steps, "frames": frames, "anchors": anchors, "facts": facts, "lesson": lesson, "fast": fast}


def _graph_nodes(dot_code):
    """The node names (and plain labels) of DOT code, from Graphviz's own layout."""
    import shlex
    import subprocess

    import binaries
    dot = binaries.find_tool("dot")
    if not dot or not dot_code.strip():
        return []
    try:
        plain = subprocess.run([dot, "-Tplain"], input=dot_code, capture_output=True, text=True,
                               timeout=15, **binaries.NO_WINDOW).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    names = []
    for line in plain.splitlines():
        if line.startswith("node "):
            try:
                parts = shlex.split(line)
            except ValueError:
                continue
            names.append(parts[1])
            if len(parts) > 6 and not parts[6].startswith("<") and parts[6] != parts[1]:
                names.append(parts[6].replace("\\n", " "))
    return list(dict.fromkeys(names))


def _plain_layout(dot_code):
    """Graphviz's own reading of DOT code (-Tplain), or ""."""
    import subprocess

    import binaries
    dot = binaries.find_tool("dot")
    if not dot or not str(dot_code).strip():
        return ""
    try:
        return subprocess.run([dot, "-Tplain"], input=dot_code, capture_output=True, text=True,
                              timeout=15, **binaries.NO_WINDOW).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


_DIRECTIONS = {"LR": "left to right", "RL": "right to left", "TB": "top to bottom", "BT": "bottom to top"}


def graph_parts(dot_code):
    """What a flowchart or network drawing really has: {"boxes": [(label, shape)],
    "arrows": [(from, to, label)], "directed": bool, "direction": "left to right"...},
    or None when it cannot be read."""
    import shlex
    plain = _plain_layout(dot_code)
    if not plain:
        return None
    labels, boxes, arrows = {}, [], []
    for line in plain.splitlines():
        try:
            parts = shlex.split(line)
        except ValueError:
            continue
        if parts and parts[0] == "node" and len(parts) > 8:
            labels[parts[1]] = parts[6].replace("\\n", " ")
            boxes.append((labels[parts[1]], parts[8]))
        elif parts and parts[0] == "edge" and len(parts) > 3:
            n = int(parts[3]) if parts[3].isdigit() else 0
            rest = parts[4 + 2 * n:]
            label = rest[0] if len(rest) >= 5 else ""            # label x y style color
            arrows.append((labels.get(parts[1], parts[1]), labels.get(parts[2], parts[2]), label.replace("\\n", " ")))
    m = re.search(r"rankdir\s*=\s*\"?(LR|RL|TB|BT)", dot_code, re.I)
    return {"boxes": boxes, "arrows": arrows, "directed": bool(re.match(r"\s*(?:strict\s+)?digraph", dot_code, re.I)),
            "direction": _DIRECTIONS[(m.group(1).upper() if m else "TB")]}


def parts_text(parts):
    """The picture's real parts, as lines for the narration prompt."""
    if not parts:
        return ""
    shapes = {"box": "box", "rect": "box", "rectangle": "box", "square": "box", "ellipse": "oval",
              "oval": "oval", "circle": "circle", "diamond": "diamond", "plaintext": "text", "none": "text"}
    boxes = "; ".join(f'"{label}" ({shapes.get(shape, shape)})' for label, shape in parts["boxes"])
    joint = " -> " if parts["directed"] else " -- "
    arrows = "; ".join(f'"{a}"{joint}"{b}"' + (f' labelled "{lab}"' if lab else "") for a, b, lab in parts["arrows"])
    kind = "ARROWS" if parts["directed"] else "LINKS"
    return (f"\n  PICTURE PARTS (exactly these, nothing else): BOXES: {boxes or '(none)'}\n"
            f"  {kind}: {arrows or '(none)'}\n  IT READS {parts['direction'].upper()}")


_SHAPE_WORDS = {"diamond": "diamond", "circle": "circle", "circles": "circle", "oval": "oval", "ovals": "oval",
                "ellipse": "oval", "cylinder": "cylinder", "hexagon": "hexagon", "triangle": "triangle"}
_VERTICAL = re.compile(r"\b(?:at|on|from|to) the (?:very )?(?:top|bottom)\b|\b(?:goes|going|flows|flowing|moves|"
                       r"moving|work|works) (?:down|up)\b|\b(?:above|below) (?:it|that|this)\b|\bdownwards?\b|"
                       r"\bupwards?\b", re.I)
_SIDEWAYS = re.compile(r"\b(?:at|on|from|to) the (?:far )?(?:left|right)\b|\bleftwards?\b|\brightwards?\b", re.I)


def picture_mismatch(scene, text):
    """A sentence that describes a flowchart or network drawing wrongly (a shape it does
    not have, or the wrong direction), as a problem for Gemini; else ""."""
    if scene.diagram_type not in ("flowchart", "topology"):
        return ""
    parts = graph_parts(scene.topology_dot)
    if not parts:
        return ""
    shapes = {{"ellipse": "oval", "circle": "circle", "oval": "oval"}.get(sh, sh) for _, sh in parts["boxes"]}
    for sentence in split_sentences(text):
        for word in re.findall(r"[a-z]+", sentence.lower()):
            if word in _SHAPE_WORDS and _SHAPE_WORDS[word] not in shapes:
                return (f"'{sentence[:80]}' talks about a {_SHAPE_WORDS[word]}, but the picture has none: describe "
                        "only the boxes and arrows in PICTURE PARTS")
        sideways = parts["direction"] in ("left to right", "right to left")
        if (sideways and _VERTICAL.search(sentence)) or (not sideways and _SIDEWAYS.search(sentence)):
            return (f"'{sentence[:80]}' gives the wrong direction: the picture reads {parts['direction']}")
    return ""


_PART_NOISE = {"bit", "bits", "field", "if", "any", "variable", "the", "of", "to", "and"}


def shown_parts(scene):
    """The named parts a picture shows, which its narration must each explain: a
    header's fields, or the parts a figure marks ("input ports"). [] for other pictures."""
    if scene.diagram_type == "packet_header":
        return [f.rsplit(":", 1)[0].strip() for f in scene.header_fields if f.strip()]
    if scene.diagram_type in ("explainer", "anim_explainer") and scene.explainer_kind:
        try:
            import explainers  # noqa: F401  (registers the kinds)
            import visual_kit
            return list(visual_kit.parts_of(visual_kit.build(scene.explainer_kind, scene.explainer_inputs)))
        except Exception:
            return []
    return []


def _part_key(name):
    """The words that name a part ("16-bit identifier": identifier; "Datagram length (bytes)": datagram, length)."""
    name = re.sub(r"\(.*?\)", " ", name)
    return [w for w in re.findall(r"[a-z]+", name.lower()) if w not in _PART_NOISE]


def unsaid_parts(scene, text):
    """The parts of the picture that the text never names: every word of a part's name
    (a short form counts: "header length" says "Head len")."""
    said = set(re.findall(r"[a-z]+", str(text).lower()))
    out = []
    for part in shown_parts(scene):
        key = _part_key(part)
        hits = sum(any(t.startswith(w[:max(3, len(w) - 2)]) or (len(t) >= 3 and w.startswith(t)) for t in said)
                   for w in key)
        if key and hits < len(key):
            out.append(part)
    return out


_KEEP_CAPS = {"TCP", "UDP", "IP", "SYN", "FIN", "ACK", "IPV4", "IPV6"}


def fill_parts(scene, beats):
    """A header scene's beats with a sentence added for every field they never explain,
    from the course's own meaning of that field, in the field's place and pointing at
    it (when Gemini still leaves fields out after asking again)."""
    if scene.diagram_type != "packet_header" or not beats:
        return beats
    missing = unsaid_parts(scene, " ".join(b.sentence for b in beats))
    if not missing:
        return beats
    import teaching
    order = shown_parts(scene)
    out = list(beats)
    for part in missing:
        meaning = teaching.field_meaning(part, scene.header_fields)
        if not meaning:
            continue
        meaning = re.sub(r"\b[A-Z]{2,}\b", lambda m: m.group() if m.group() in _KEEP_CAPS else m.group().lower(),
                         meaning)
        name = re.sub(r"\s*\(.*?\)", "", part).strip()
        new = out[0].model_copy(update={"sentence": f"The {name} field is {meaning}.", "step": -1, "mood": "calm",
                                        "point_at": part, "on_word": "", "effect": "", "board": ""})
        earlier = {p.lower() for p in order[:order.index(part)]}
        later = {p.lower() for p in order[order.index(part) + 1:]}

        def names(b, which):
            return b.point_at.lower() in which or any(p.split("(")[0].strip() in b.sentence.lower() for p in which)
        after = [k + 1 for k, b in enumerate(out) if names(b, earlier)]
        before = [k for k, b in enumerate(out) if k and names(b, later)]
        out.insert(max(after) if after else min(before) if before else len(out), new)
    return out


def problems_left(scene, beats, teach_bullets=False, detail=None, section="", whole=False):
    """How many picture parts, bullets and section topics these beats still leave out
    (fewer is better)."""
    text = " ".join(b.sentence for b in beats)
    if section:
        import video_check
        return (len(unsaid_parts(scene, text)) + len(untaught_bullets(scene, text, beats, detail))
                + len(video_check.missed_headings(scene.model_copy(update={"narration": text}), section)))
    return len(unsaid_parts(scene, text)) + (len(untaught_bullets(scene, text, beats, detail)) if teach_bullets
                                              else 0)


PART_WORDS = 9            # words to explain one part of a picture (a header field: what it is for)
BULLET_WORDS = 25         # words to teach one bullet (what it is and how it works)
STEP_WORDS = 20           # words to say one step of a worked example with its numbers (never squeezed out)
QUESTION_WORDS = 35       # words to answer a question written on a slide ("Why 3 bits??"), with its reason
TAUGHT_SENTENCES = 2      # sentences about a bullet that teach it (one passing mention does not)
TAUGHT_AT = {"quick": 1, "normal": 2, "detailed": 2, "full": 3}    # by detail level: Quick says one sentence a step


def taught_sentences(detail=None):
    return TAUGHT_AT.get(detail_level(detail), TAUGHT_SENTENCES)


def _subject(sentence, key, short):
    """True when the bullet is what the sentence is about: its words come first
    ("Fragmentation splits a datagram...", not "Identifier and flags help reassemble
    fragmented packets")."""
    first = re.findall(r"[a-z0-9]+", sentence.lower())[:5]
    return short in first or any(_same_word(w, t) for t in first for w in key)
_BULLET_NOISE = {"ip", "introduction", "overview", "basics", "basic", "format", "field", "fields", "main", "key",
                 "idea", "ideas", "how", "works", "work", "why", "what", "using", "use", "used", "role", "part",
                 "parts", "new", "simple", "example", "examples", "important", "internet", "mechanism",
                 "mechanisms", "principles", "principle", "functions", "function", "concept", "concepts", "much",
                 "many", "does", "get", "worked", "calculations", "introduction"}
_GOES_ON = re.compile(r"^\s*(?:it|its|it's|this|that|that's|they|their|these|those|so|then|here|such|there|"
                      r"which|in other words|for example|that way|this way)\b", re.I)
_PICTURE_WORDS = {"header", "headers", "field", "fields", "size", "sizes", "bit", "bits", "format", "row", "rows",
                  "datagram", "segment", "packet", "layout"}


class Budget(int):
    """A scene's words already fitted to its video's length (a chapter part's share): taken
    as it is, never raised for the picture's parts."""


def room_for(scene, most):
    """The most words a scene may say: `most`, or more when its picture has many parts to
    explain (a header of 14 fields needs about 1 minute, not 40 seconds) as well as its
    bullets to teach."""
    if not most or isinstance(most, Budget):
        return most
    asks = QUESTION_WORDS * len(slide_questions(scene))      # a question the slide asks is answered in full
    worked = 0
    if scene.diagram_type in ("explainer", "anim_explainer") and worked_example(scene):
        worked = STEP_WORDS * len(scene_steps(scene).get("steps") or [])   # every step said with its numbers
    return max(most, 30 + PART_WORDS * len(shown_parts(scene)) + BULLET_WORDS * len(scene.bullets) + worked) + asks


def _key_words(text):
    return [w for w in re.findall(r"[a-z]+", re.sub(r"\(.*?\)", " ", str(text).lower()))
            if w not in _COMMON and w not in _BULLET_NOISE and len(w) > 2]


def _same_word(w, t):
    """The same word, give or take its ending (fragmentation, fragmented; reassembly, reassemble)."""
    stem = w[:6] if len(w) >= 6 else w
    return t.startswith(stem) or (len(t) >= 4 and w.startswith(t))


def _acronym(bullet):
    """The short name of a bullet's term ("Network Address Translation": nat;
    "Classless InterDomain Routing": cidr), or ""."""
    words = re.findall(r"[A-Z][a-z]+|[A-Z]+(?![a-z])", re.sub(r"\(.*?\)", " ", bullet))
    caps = [w for w in words if w.lower() not in _COMMON]
    return "".join(w[0] for w in caps).lower() if len(caps) >= 3 else ""


def spelled_out(short, text):
    """True when the text says a short name in full ("sdn": "software defined networking")."""
    if len(short) < 3:
        return False
    return bool(re.search(r"\b" + r"\w{2,}[\s-]+".join(re.escape(c) for c in short.lower()) + r"\w{2,}",
                          text.lower()))                # whole words: "not a thing" is not NAT


def _everywhere(sentences):
    """Words in more than half of a narration's sentences (of 4 or more): saying them is no
    sign of teaching any one bullet ("network" and "address" in a scene about addresses)."""
    if len(sentences) < 4:
        return set()
    counts = {}
    for said in sentences:
        for w in said:
            counts[w] = counts.get(w, 0) + 1
    return {w for w, n in counts.items() if n * 2 > len(sentences)}


# ---------- One picture topic per scene (a chapter video) ----------
_ACRONYM_TOKEN = re.compile(r"\b(?:IPv[46]|[A-Z][A-Za-z0-9]*[A-Z][A-Za-z0-9]*)\b")
_NAME_NOISE = {"the", "a", "an", "of", "how", "does", "what", "is", "its", "get", "to", "for", "in", "on", "with"}


def picture_text(scene):
    """Every word the picture shows or its lesson teaches (its title, steps, parts, fields,
    labels, messages, rows): what the sentences of a picture scene may be about. For a
    scene without a picture: its bullets."""
    bits = []
    if scene.diagram_type == "none":
        return " ".join(scene.bullets)
    info = scene_steps(scene, "detailed")
    bits += list(info["steps"]) + list(info["anchors"]) + [info["facts"]]
    lesson = info.get("lesson") or {}
    if scene.diagram_type in ("explainer", "anim_explainer") and scene.explainer_kind:
        try:
            import explainers  # noqa: F401  (registers the kinds)
            import visual_kit
            visual = visual_kit.build(scene.explainer_kind, scene.explainer_inputs)
            details = visual.get("details") or {}
            bits += [str(visual.get("title") or ""), str(visual.get("note") or "")]
            bits += list(visual.get("step_texts") or []) + [str(c) for c in details.get("columns") or []]
            bits += visual_kit.texts_of(visual)                # the words written on it ("control plane: ...")
            bits += [str(cell) for row in details.get("rows") or [] for cell in row]
            lesson = visual.get("lesson") or lesson
        except Exception:
            pass
    bits += [str(lesson.get(k) or "") for k in ("why", "read", "because", "formula")] + list(lesson.get("terms") or [])
    for name, value in scene.model_dump().items():          # the picture's own labels, messages, fields
        if name in ("title", "narration", "bullets", "beats", "diagram_type", "step_frames"):
            continue
        bits += [value] if isinstance(value, str) else [str(v) for v in value] if isinstance(value, list) else []
    return " ".join(str(b) for b in bits if b)


def topic_marks(section):
    """The names that say a sentence is about a section's topic: its acronyms (DHCP, IPv6)
    and its named terms of 2 to 4 words ("generalized forwarding", "match plus action")."""
    text = str(section)
    marks = {m.group(0) for m in _ACRONYM_TOKEN.finditer(text)}
    for piece in re.split(r"[:;(),?]|\band\b|\bvs\.?|\bversus\b|\bplus\b(?=\s+\w+\s*$)", text):
        words = [w for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]*", piece) if w.lower() not in _NAME_NOISE]
        if 2 <= len(words) <= 4 and not any(_ACRONYM_TOKEN.fullmatch(w) for w in words):
            marks.add(" ".join(w.lower() for w in words))
    return marks


def _mark_pattern(mark):
    if " " not in mark:                                    # an acronym: as written (NATs too)
        return re.compile(rf"(?<![A-Za-z0-9]){re.escape(mark)}s?(?![A-Za-z0-9])")
    words = [re.escape(w[:max(4, len(w) - 2)]) + r"[a-z]*" for w in mark.split()]
    return re.compile(r"\b" + r"[\s\-]+".join(words) + r"\b", re.I)


def off_picture(scene, text, section, others):
    """[(sentence, the topic it names)]: the sentences of a chapter scene that are about
    ANOTHER scene's topic (they name it: "DHCP", "generalized forwarding") when neither
    its picture nor its own section shows that. A name in most sections ("IP") says
    nothing. others: the other sections of the chapter (all its parts)."""
    if not others or not text.strip():
        return []
    own = picture_text(scene) + " " + str(section) + " " + scene.title
    count = {}
    for sec in list(others) + [section]:
        for m in topic_marks(sec):
            count[m] = count.get(m, 0) + 1
    common = max(2, len(others) // 3 + 1)                   # in that many sections: no one topic's name
    foreign = []
    for sec in others:
        for m in sorted(topic_marks(sec), key=len, reverse=True):
            pattern = _mark_pattern(m)
            if count.get(m, 0) < common and not pattern.search(own) and m not in dict(foreign):
                foreign.append((m, pattern))
    found = []
    for sentence in split_sentences(text):
        name = next((m for m, pattern in foreign if pattern.search(sentence)), None)
        if name:
            found.append((sentence, name))
    return found


def drop_off_picture(scene, beats, section, others):
    """The beats without the sentences about another scene's topic (off_picture). A step
    or a pointer of a left-out sentence moves to the next sentence; at least one is kept."""
    bad = {s for s, _ in off_picture(scene, " ".join(b.sentence for b in beats), section, others)}
    if not bad or all(b.sentence in bad for b in beats):
        return beats
    kept, carry = [], None
    for b in beats:
        if b.sentence in bad:
            if b.step >= 0 or b.point_at:
                carry = carry or b
            continue
        if carry is not None and b.step < 0 and not b.point_at:
            b = b.model_copy(update={"step": carry.step, "point_at": carry.point_at})
        carry = None
        kept.append(b)
    return kept


def section_headings(section):
    """The headings of a chapter section ("Title: heading; heading")."""
    return section.split(": ", 1)[1].split("; ") if ": " in str(section) else []


def missed_section(scene, text, section, whole=False):
    """A problem when the text leaves out its section's headings: more than half of them
    (all must be taught when whole: no length limit); else ""."""
    if not section:
        return ""
    import video_check
    missed = video_check.missed_headings(scene.model_copy(update={"narration": text}), section)
    if missed and (whole or len(missed) * 2 > len(section_headings(section))):
        return ("this scene leaves out its section's topics: " + "; ".join(missed[:6])
                + ". Teach them with the picture (a sentence or two each)")
    return ""


def untaught_bullets(scene, text, beats=None, detail=None):
    """The bullets the text never teaches. A bullet is a claim to explain: "Identifier
    and flags help reassemble fragmented packets" does not teach fragmentation.
    - A bullet scene told in beats: bullet k is taught by step k's sentences (its own
      and the ones after it, until the next step): at least TAUGHT_SENTENCES.
    - Otherwise: at least TAUGHT_SENTENCES sentences are about it, and each of its
      topics ("fragmentation and reassembly": both) is said. A sentence is about it when
      it says its short name (NAT) or its main words (both of a longer one), or goes on
      about it ("It happens in nanoseconds...").
    - A picture whose parts are all explained teaches the bullets about it ("Source and
      destination addresses" on a header that names both)."""
    if beats and scene.diagram_type == "none":
        per_step, current = {}, None
        for b in beats:
            current = b.step if b.step >= 0 else current
            if current is not None:
                per_step[current] = per_step.get(current, 0) + 1
        need = taught_sentences(detail)
        return [bullet for k, bullet in enumerate(scene.bullets[:5]) if per_step.get(k, 0) < need]
    raw = split_sentences(text)
    sentences = [set(re.findall(r"[a-z0-9]+", s.lower())) for s in raw]
    everywhere = _everywhere(sentences)
    parts = shown_parts(scene)
    whole_picture = bool(parts) and not unsaid_parts(scene, text)
    part_words = {re.sub(r"s$", "", w) for p in parts for w in re.findall(r"[a-z]+", p.lower())} | \
        {re.sub(r"s$", "", w) for w in _PICTURE_WORDS}
    out = []
    for bullet in scene.bullets:
        topics = []
        for piece in re.split(r"\s+and\s+|,\s*|\s+vs\.?\s+|\s+versus\s+", bullet):
            key = _key_words(piece)
            key = [w for w in key if w not in everywhere] or key    # "network" in every sentence proves nothing
            if key:
                topics.append((key, _acronym(piece) or _acronym(bullet) or "-"))
        if not topics:
            continue
        if whole_picture and all(re.sub(r"s$", "", w) in part_words for key, _ in topics for w in key):
            continue                          # about the picture, which is explained part by part

        def about(said, key, short):
            need = len(key) if short != "-" else min(2, len(key))     # a named term: its short name or all of it
            return short in said or sum(any(_same_word(w, t) for t in said) for w in key) >= need
        per_topic = []
        for key, short in topics:
            row, going = [], False
            for said, sentence in zip(sentences, raw):
                going = about(said, key, short) or (going and bool(_GOES_ON.match(sentence)))
                row.append(going)
            per_topic.append(row)
        sentences_about = sum(any(col) for col in zip(*per_topic)) if sentences else 0
        need = max(taught_sentences(detail), len(topics) if taught_sentences(detail) == 1 else 0)
        if need == 1:                         # one sentence: the bullet must be its subject
            sentences_about = sum(any(_subject(sentence, key, short) and about(said, key, short)
                                      for key, short in topics) for said, sentence in zip(sentences, raw))
        if sentences_about < need or not all(any(row) for row in per_topic):
            out.append(bullet)
    return out


BEATS_PROMPT = """You wrote this educational video script about "{topic}". Now write the
narration again as BEATS, so that what is on screen follows the voice: every beat is
ONE spoken sentence. The picture of a scene is built step by step, and each step WAITS
on screen until its sentences have been said, so the student never sees a step that
is not explained.

For each scene below you get its STEPS (what appears on screen, in order, numbered
from 0, with every number already calculated) and its ANCHORS (the parts of the
picture that can be pointed at).
- Explain EVERY step, in step order: {per_step}. The first sentence of a step has
  "step" set to that step's number; its other sentences have "step": -1 (they keep
  the same step on screen). Never skip a step and never explain two steps in one
  sentence (a step that already joins several, "a; b", is said in one go). Never
  read the step numbers aloud ("Step 0 shows..."): say what appears.
- THE VIEWER KNOWS NOTHING about this subject: teach like a patient teacher who could
  turn a complete beginner into an engineer. Never use a word, symbol or letter before
  saying what it means in everyday words. Always say WHY (the problem being solved,
  why each operation is done) and HOW (the operation, with its numbers). An everyday
  comparison helps ("like a prime number", "like change from a shop").
- A scene with a LESSON is taught BEFORE step 0, in sentences with "step": -1: {teach}.
  The last step (the result) says the result AND why the method gives the right
  answer (its WHY IT WORKS line), so the student understands, not just sees.
- Every step says what the numbers MEAN. Never read a row as a list of "name equals
  value" pairs ("i equals 0, r equals 550, x equals 0"): say "550 goes into 1759 3
  times with 109 left over", and why.
- A scene has at most {max_beats} sentences (and at most {teach_max} of them before step 0).
- Every sentence has at most {long} words (the caption shows two lines): one idea per
  sentence; split a longer one in two.{first_second}
- Never tell the student how to read the picture ("each arrow is one message", "the
  parties are the columns", "time goes down", "read it from top to bottom", "each row
  is one fragment"): use that time to say what each step DOES and why.
- A scene without steps gets {no_steps} sentences, all with "step": -1, that walk
  through the picture part by part (point at its ANCHORS one after the other).
- Use the numbers of the steps exactly; never invent other numbers.
- Write every number in digits, as in the steps (1970, 1066, 109, 0.37, 2^8), never in
  words ("nineteen seventy", "one oh nine"): the captions show them and the voice
  reads digits correctly.
- A scene with FACTS shows a calculated figure: walk the student through it with
  those numbers (what goes in, the formula, the result), never vaguely ("maths helps").
- Call a picture what its PICTURE line says it is (the table, the timing diagram, the
  chart...); never say "explainer", and never call it a table unless it is one.
- Same voice as before: a warm teacher, short sentences, contractions, talk to the
  student. Each sentence ends with . ! or ? and has no other full stop inside.
- "mood" is one of: {moods}. Use "happy" to welcome, "thinking" for a question,
  "surprised" for something unexpected, "nervous" for a common mistake, "proud" for
  a result or the summary, otherwise "calm".
- "point_at" is one of the scene's ANCHORS when the sentence talks about that part
  ("look here, at the sequence number"), else "". "row" is the table row highlighted
  in that step: point at it while telling that step. At most one pointer per sentence,
  and at most one pointer every two sentences.
- A scene with PICTURE PARTS: describe only those boxes, arrows and labels, in the
  direction it reads; never a shape (a diamond, a circle) or a direction (the top, the
  left) that the picture does not have.
- Teach the subject, never the slide: never say "bullet", "point", "the second bullet
  appears", "on screen" or "this shows"; say the idea itself ("Some applications need
  every byte to arrive, others prefer speed"). Never say the same point twice.
- A header scene says what each field is FOR (its LESSON), not only its size.
- A scene without steps that has a LESSON explains each part WHILE pointing at it (one
  pass through the picture), never once in words and then again while pointing.
- Never invent a reason. When a step has no why of its own, say what it means for the
  whole (a loss is not "to test recovery"; it just happens on a real network).
- A protocol run (Go-Back-N, Selective Repeat...) first says the example's setup (its
  window, its packets, which one is lost), then follows it, then says what the result
  means.
- Point only at what is on screen: a bullet appears with its step, so a sentence that
  points at "bullet 2" IS the sentence of step 1. A bullet slide shows its first bullet
  by its second sentence: never talk over an empty slide.
- "board" is always "" (the picture is on screen from the first second).
- "on_word" is the word of the sentence at which the pointer appears (for example
  "here", "this", "look"), or "".
- "effect" is how the step or the pointed part is shown, or "": entrance
  {entrance}; emphasis {emphasis}; exit {exit}; "motion_path" (a packet moves to the
  pointed part); pointer styles {pointers}. Leave it "" most of the time.
- Never say how the video is made: no "line 4", "row 9", "the box", "zooming in".
- A sentence that points at a part with numbers or addresses SAYS them ("Organization 1
  gets 200.23.18.0/23"): never only "this block", "this address" or "this one".
- A question or call-out written on a slide ("Why 3 bits??", "how many?") is pointed at
  and ANSWERED in that sentence or the next, with its reason and numbers.
- Words a child of about 12 understands: short sentences, everyday words, every term
  explained the first time with an everyday comparison.
- Pace for a beginner: binary ONE octet per sentence, saying the place values that add up
  ("200 is 128 plus 64 plus 8, so 11001000"); a calculation one operation per sentence.
- A scene that works out a result with numbers ENDS with one sentence that says what the
  result means, starting with "So" ("So the cache is faster than the 154 Mbps link, and
  much cheaper.").
- No markdown, symbols, emojis or brackets in the sentences.

THE SCENES:
{scenes}

Answer with every scene, by its number."""


LONG_SENTENCE = 20     # words in one sentence at most: its caption fits on two lines
FIRST_SECOND = """
- A picture built step by step is on screen, empty, from the first second: say at most
  ONE short sentence before step 0 (what the scene is about), then start the steps; teach
  the terms inside the steps."""


def long_sentences(beats):
    """The sentences longer than about LONG_SENTENCE words."""
    return [b.sentence for b in beats if len(b.sentence.split()) > LONG_SENTENCE + 2]


def before_steps(beats):
    """How many sentences come before the first step."""
    return next((k for k, b in enumerate(beats) if b.step >= 0), len(beats))


_CUTS = [(re.compile(r";\s+"), "", 0), (re.compile(r",\s+which\s+"), "This ", 1),
         (re.compile(r",\s+so\s+(?!that\b)"), "So ", 1), (re.compile(r",\s+but\s+"), "But ", 1),
         (re.compile(r",\s+because\s+"), "That is because ", 2), (re.compile(r",\s+and\s+then\s+"), "Then ", 1),
         (re.compile(r",\s+and\s+"), "", 2), (re.compile(r":\s+"), "", 3), (re.compile(r",\s+while\s+"), "Meanwhile, ", 3)]


def split_long(sentence, most=LONG_SENTENCE):
    """A sentence longer than `most` words cut into short ones where it can be cut cleanly
    ("X; Y", "X, which Y" -> "X. This Y", "X, and Y" -> "X. Y"), near its middle; a sentence
    with no clean cut stays whole (its caption is still cut to two lines)."""
    def count(text):                         # words as the caption shows them (an address is one)
        return len(text.split())
    if count(sentence) <= most + 2:
        return [sentence]
    best = None
    for pattern, start, cost in _CUTS:
        for m in pattern.finditer(sentence):
            left, right = sentence[:m.start()].strip(), sentence[m.end():].strip()
            if count(left) < 5 or count(right) < 5:
                continue
            if pattern.pattern.startswith(",\\s+and") and "," in left and count(left[left.rfind(",") + 1:]) <= 4:
                continue                       # "A, B, and C": a list, not two sentences
            score = max(count(left), count(right)) + 4 * cost
            if best is None or score < best[0]:
                right = start + (right if start else right[:1].upper() + right[1:])
                best = (score, left.rstrip(",;:") + ".", right)
    if not best:
        return [sentence]
    return split_long(best[1], most) + split_long(best[2], most)


def taught_before(scenes, detail=None):
    """For each scene, what the scenes before it teach: {"terms": set, "must": set}
    (a term taught once is only recalled later, never taught again)."""
    out, terms, must = [], set(), set()
    for scene in scenes:
        out.append({"terms": set(terms), "must": set(must)})
        lesson = scene_steps(scene, detail).get("lesson") or {}
        terms |= set(lesson.get("terms") or [])
        must |= set(lesson.get("must") or [])
    return out


ROLE_NOTES = {
    "intro": ("\n  THE VIDEO'S FIRST SCENE: ONE opening question (step -1; the only question that opens the video), "
              "then ONE sentence for each bullet (with its step) that explains it in everyday words: what each of its "
              "terms means and what it does (\"a proxy is a server to your browser and a client to the origin "
              "server\"). Nothing else."),
    "summary": ("\n  THE VIDEO'S SUMMARY: exactly ONE sentence for each bullet (with its step), then ONE closing "
                "sentence; about 20 to 25 seconds in all. Never repeat a sentence, and never ask the opening question "
                "again."),
}


def beats_prompt(topic, scenes, detail=None, known=None, most_words=None, teach_bullets=False, section="",
                 whole=False, others=None, role="", opening=""):
    level = DETAILS[detail_level(detail)]
    parts = []
    for i, scene in enumerate(scenes, start=1):
        info = scene_steps(scene, detail)
        steps = "\n".join(f"    {k}: {s}" for k, s in enumerate(info["steps"])) or "    (no steps)"
        facts = f"\n  FACTS: {info['facts']}" if info["facts"] else ""
        import teaching
        lesson = teaching.lesson_text(info.get("lesson"), (known or {}).get("terms"))
        example = _example_values(scene)
        if example and info["steps"]:
            import visual_kit
            what = (visual_kit.KINDS.get(scene.explainer_kind.strip().lower()) or {}).get("inputs", "")
            lesson += (f"\n    EXAMPLE (say it before the first step, and what each value means): "
                       f"{', '.join(example)}" + (f"  (inputs: {what.split(', e.g.')[0]})" if what else ""))
        facts += f"\n  LESSON (teach this first):\n{lesson}" if lesson else ""
        if scene.diagram_type in ("flowchart", "topology"):
            facts += parts_text(graph_parts(scene.topology_dot))
        lines = slide_text_lines(scene)
        if lines:
            import slide_lines
            facts += ("\n  SLIDE LINES (the lecture slide's own text; walk through the lines this scene is about, in "
                      "order; EVERY sentence about the slide has point_at \"line k\" for the line it explains: the "
                      "video zooms in on that line and boxes it; never SAY \"line 3\" aloud; say ONLY numbers "
                      "written on these lines, exactly, and never work out other ones):\n"
                      + "\n".join("    " + t for t in slide_lines.as_text(lines).split("\n")))
        if section:
            facts += (f"\n  THIS SCENE'S SECTION OF THE CHAPTER (teach {'every one' if whole else 'its main'} "
                      f"topics with the picture, a sentence or two each): "
                      f"{'; '.join(section_headings(section))}")
        if others and teach_bullets:
            names = sorted({m for sec in others for m in topic_marks(sec)} - topic_marks(section))
            facts += ("\n  ONE TOPIC: every sentence is about what the picture shows. Other scenes teach "
                      f"{'; '.join(names[:14])}: never talk about them here")
        if teach_bullets and scene.bullets:
            n = taught_sentences(detail)
            facts += ("\n  TEACH EVERY BULLET (the student sees them; each one gets "
                      + (f"at least {n} sentences: what it is, how it works, with an example" if n > 1 else
                         "its own sentence that is ABOUT it, with it as the subject: what it is and how it works")
                      + f"; one passing mention is not enough): {'; '.join(scene.bullets)}")
        facts += ROLE_NOTES.get(role, "")
        if opening and role != "intro":
            facts += (f"\n  THE VIDEO OPENS WITH (another scene says it): \"{' '.join(opening.split())[:400]}\" Never "
                      "ask its question again or repeat its sentences: start with this scene's own subject")
        shown = shown_parts(scene)
        if shown:
            facts += (f"\n  EXPLAIN EVERY PART the picture shows, none left out (one short sentence each, two small "
                      f"ones may share a sentence): {'; '.join(shown)}")
        parts.append(f"Scene {i}: {scene.title} [{scene.diagram_type}]\n  PICTURE: {picture_name(scene)}\n"
                     f"  Current narration: {scene.narration}\n"
                     f"  STEPS:\n{steps}\n  ANCHORS: {', '.join(info['anchors']) or '(none)'}{facts}")
    if most_words:
        most_words = max(room_for(sc, most_words) for sc in scenes)
        parts.append(f"LENGTH: each scene says at most {most_words} words in all: one short "
                     "sentence per step, no sentence that repeats or only sounds important.")
    prompt = BEATS_PROMPT
    if detail_level(detail) == "full":            # Full details: no limit on sentences
        prompt = prompt.replace("- A scene has at most {max_beats} sentences (and at most {teach_max} of them before "
                                "step 0).", "- A scene has as many sentences as it needs: there is no limit.")
    return prompt.format(topic=topic, scenes="\n\n".join(parts),
                               max_beats=max([most_beats(sc, detail) for sc in scenes] or [level["max_beats"]]),
                               per_step=level["per_step"], no_steps=level["no_steps"], teach=level["teach"],
                               teach_max=level["teach_max"], long=LONG_SENTENCE,
                               first_second=FIRST_SECOND if detail_level(detail) == "quick" else "",
                               moods=", ".join(MOODS), entrance=", ".join(ENTRANCE),
                               emphasis=", ".join(EMPHASIS), exit=", ".join(EXIT), pointers=", ".join(POINTERS))


# at least this many sentences per step (on average), when strict
MIN_PER_STEP = {"quick": 0.0, "normal": 1.2, "detailed": 1.7, "full": 2.5}
_STEP_TALK = re.compile(r"\bsteps?\s+\d+\b", re.I)    # "Step 0 shows...", "now step 0 appears"


_PAIR = r"[\w'()^]{1,14} (?:equals|=|is) -?[\w.^]+"
_SEP = r"(?:,\s*(?:and\s+)?|\s+and\s+)"
_DUMP = re.compile(rf"\b{_PAIR}(?:{_SEP}{_PAIR}){{2,}}(?![\w ]*(?:minus|plus|times|divided))", re.I)  # "i equals 0, r equals 550, x equals 0"
TEACH_FIRST = {"quick": 0, "normal": 2, "detailed": 3, "full": 5}   # sentences before step 0 when there is a lesson


def _example_values(scene):
    """The values a figure scene is given (its explainer inputs), or []."""
    if scene.diagram_type not in ("explainer", "anim_explainer"):
        return []
    return [str(v).strip() for v in scene.explainer_inputs if str(v).strip()][:6]


def _says(text, value):
    """True when the narration says this input: all its numbers, or its words."""
    numbers = _numbers(value)
    if numbers:
        return all(re.search(rf"(?<![\d.]){re.escape(n)}(?![\d.])", text) for n in numbers)
    words = re.findall(r"[a-z]+", value.lower())
    return bool(words) and all(w in text.lower() for w in words)


def _vague_steps(steps, beats):
    """The steps whose sentences say none of the numbers of what they show (a step whose
    text has numbers; the result at the end is not counted)."""
    said, current = {}, None
    for b in beats:
        if b.step >= 0:
            current = b.step
        if current is not None:
            said[current] = said.get(current, "") + " " + b.sentence
    out = []
    for k, text in enumerate(steps):
        if str(text).startswith("the result: ") or k not in said:
            continue
        numbers = set(_numbers(text))
        if numbers and not numbers & set(_numbers(said[k])):
            out.append(k)
    return out


_ASKS = re.compile(r"\?|^\s*(?:why|how|what|which|when|where)\b", re.I)


def slide_questions(scene):
    """[(line name, text)] of the questions and call-outs written on a slide ("Why 3
    bits??", "how many?"): the narration answers each while it is lit."""
    if scene.diagram_type != "course_slide":
        return []
    lines = [line["text"] for line in slide_text_lines(scene)]
    out = []
    for k, text in enumerate(lines, start=1):
        if k <= 2 or FOOTER.match(text) or not _ASKS.search(text) or not 2 <= len(text.split()) <= 14:
            continue                          # the title, a broken-off word ("addr?"), a paragraph
        if re.match(r"\s*Q\s*:", text) or any(re.match(r"\s*A\s*:", t) for t in lines[k:k + 2]) or \
                re.match(r"\s*Q\s*:", lines[k - 2] if k >= 2 else ""):
            continue                          # a question the slide answers itself (Q: ... A: ...)
        out.append((f"line {k}", text))
    return out


def unanswered_questions(scene, beats):
    """The slide's questions (slide_questions) that no sentence answers while pointing at
    them: answered means a sentence that points at it (or the one after it) is not itself a
    question and says something more than the question's own words."""
    out = []
    for name, text in slide_questions(scene):
        asked = set(_stems(text))
        answered = False
        for k, b in enumerate(beats):
            if b.point_at != name:
                continue
            for said in beats[k:k + 2]:
                more = set(_stems(said.sentence)) - asked
                if not said.sentence.rstrip().endswith("?") and len(more) >= 3:
                    answered = True
        if not answered:
            out.append((name, text))
    return out


def thin(scene, beats, detail=None, known=None, most_words=None, teach_bullets=False, section="", whole=False,
         others=None, role=""):
    """Why beats do not teach well enough ("" when they do): too few sentences for the
    steps, step numbers read aloud ("Step 0 shows..."), a table row read as a list of
    values ("i equals 0, r equals 550"), a figure's key terms never said, or no
    teaching before the first step."""
    level = detail_level(detail)
    info = scene_steps(scene, level)
    n_steps = len(info["steps"])
    if any(_STEP_TALK.search(b.sentence) for b in beats):
        return "never say 'step 0', 'step 1': say what happens, in the subject's own words"
    reading = [b.sentence for b in beats if is_reading(b.sentence)]
    if reading:
        return (f"'{reading[0][:80]}' tells how to read the picture: never do that; say what this step does "
                "and why instead")
    talk = [b.sentence for b in beats if _SLIDE_TALK.search(b.sentence)]
    if talk:
        return (f"'{talk[0][:80]}' talks about the slide (bullets, points, the screen) instead of teaching: say "
                "the idea itself, as a teacher would")
    wrong = picture_mismatch(scene, " ".join(b.sentence for b in beats))
    if wrong:
        return wrong
    parts = dict(_parts(scene))
    vague = [b for b in beats if b.point_at in parts and vague_value(b.sentence, parts[b.point_at])]
    if vague:
        return (f"'{vague[0].sentence[:80]}' only points at '{parts[vague[0].point_at][:60]}': say its values (the "
                "numbers or addresses on it, \"Organization 1 gets 200.23.18.0/23\"), never only \"this block\" "
                "or \"this address\"")
    import plain_words
    hard = plain_words.too_hard(" ".join(b.sentence for b in beats))
    if hard:
        return (f"too hard for a beginner (a child of about 12): {hard}. Explain every term in everyday words, "
                "with an everyday comparison")
    read = [b.sentence for b in beats if reads_footer(scene, b.sentence)]
    if read:
        return (f"'{read[0][:80]}' reads the slide's footer (its chapter and page): never; teach the idea instead")
    crowded = [b.sentence for b in beats if len(_BINARY.findall(b.sentence)) > 1]
    if crowded:
        return (f"'{crowded[0][:80]}' says several octets of bits at once: too fast for a beginner. Say ONE octet "
                "per sentence, with the place values that add up (\"200 is 128 plus 64 plus 8, so 11001000\")")
    unanswered = unanswered_questions(scene, beats)
    if unanswered:
        return (f"the slide asks '{unanswered[0][1][:70]}': point at it (point_at \"{unanswered[0][0]}\") and ANSWER it "
                "in that sentence or the next, with the reason and its numbers (\"Why 3 bits? Because 2^3 = 8 "
                "organizations\")")
    if role not in ("intro", "summary") and worked_example(scene) and not ends_with_meaning(beats):
        return ("this scene works out a result: its LAST sentence must say what the result means, starting with "
                "\"So\" (\"So the cache is faster than the faster link, and much cheaper.\")")
    off = [(b.sentence, off_slide_numbers(scene, b.sentence)) for b in beats]
    off = [(sentence, numbers) for sentence, numbers in off if numbers]
    if off:
        return (f"'{off[0][0][:80]}' says {', '.join(off[0][1])}, which the slide does not show: say only the numbers "
                "written on the slide's lines (the same value rounded is fine: 97.4% as 97 percent); never work out "
                "other numbers")
    if scene.diagram_type == "course_slide" and slide_text_lines(scene) and \
            sum(1 for b in beats if b.point_at.lower().startswith("line ")) < max(1, len(beats) // 2):
        return ("most sentences do not name the slide line they explain: give every sentence about the slide its "
                "point_at \"line k\" (the video zooms in on that line)")
    away = off_picture(scene, " ".join(b.sentence for b in beats), section, others) if teach_bullets else []
    if away:
        return (f"'{away[0][0][:80]}' is about {away[0][1]}, which this scene's picture does not show (another "
                "scene teaches it): leave it out; every sentence is about what is on screen")
    long = long_sentences(beats)
    if long:
        return (f"'{long[0][:90]}' has {len(long[0].split())} words: at most {LONG_SENTENCE} a sentence (its caption "
                "shows two lines). Split it into two short sentences, one idea each")
    if level == "quick" and n_steps and scene.diagram_type in BUILT and before_steps(beats) > 1:
        return (f"{before_steps(beats)} sentences before the first step: the picture waits empty meanwhile. Say "
                "at most ONE short sentence before step 0, then start the steps")
    said = sum(spoken_words(b.sentence) for b in beats)
    most_words = room_for(scene, most_words)
    if most_words and said > most_words * 1.2:
        return (f"{said} spoken words is too long for this video: at most {most_words} (an address counts as it is "
                "said: 200 dot 23 dot 16 dot 0 slash 21). One short sentence per step, the key fact only: the "
                "picture shows the rest")
    missed = unsaid_parts(scene, " ".join(b.sentence for b in beats))
    if missed:
        return ("these parts of the picture are never explained: " + "; ".join(missed[:8])
                + ". Explain every part it shows, one short sentence each")
    left_out = missed_section(scene, " ".join(b.sentence for b in beats), section, whole)
    if left_out:
        return left_out
    untaught = untaught_bullets(scene, " ".join(b.sentence for b in beats), beats, level) if teach_bullets else []
    if untaught:
        n = taught_sentences(level)
        return ("these bullets are shown but never taught: " + "; ".join(f"'{b}'" for b in untaught)
                + (f". Teach each in at least {n} sentences: what it is and how it works" if n > 1 else
                   ". Give each its own sentence that is ABOUT it (it is the subject): what it is and how it works"))
    dumps = [b.sentence for b in beats if _DUMP.search(b.sentence)]
    if dumps:
        return (f"'{dumps[0][:80]}' reads the table's values as a list: say what the numbers mean and why, "
                "like a teacher (\"550 goes into 1759 3 times, with 109 left over\")")
    internal = [(b.sentence, internal_talk(b.sentence)) for b in beats if internal_talk(b.sentence)]
    if internal:
        return (f"'{internal[0][0][:80]}' says '{internal[0][1]}': line and row numbers, boxes and zooming are how "
                "the video is made, never say them; say the idea itself")
    if n_steps and len(beats) < MIN_PER_STEP[level] * n_steps and role not in ("intro", "summary"):
        return (f"{len(beats)} sentences for {n_steps} steps is too little: "
                f"{DETAILS[level]['per_step'].lower()}")
    vague = _vague_steps(info["steps"], beats)
    if n_steps >= 3 and len(vague) > max(1, n_steps // 4):
        return ("these steps are told without their numbers, too vaguely for a beginner to follow: "
                + "; ".join(f"'{info['steps'][k][:70]}'" for k in vague[:3])
                + ". Say what happens in each with its numbers")
    lesson = info.get("lesson")
    example = _example_values(scene)
    if example and n_steps and level != "quick":
        first = next((k for k, b in enumerate(beats) if b.step >= 0), len(beats))
        before = " ".join(b.sentence for b in beats[:first])
        if sum(_says(before, value) for value in example) < max(1, (len(example) + 1) // 2):
            return ("the example is never set up: before the first step, say what goes in ("
                    + ", ".join(example) + ") and what each value means")
    if lesson and level != "quick":
        said = " ".join(b.sentence for b in beats).lower()
        earlier = (known or {}).get("must") or set()           # taught in an earlier scene: recalled is enough
        names = dict(zip(lesson.get("must") or [], lesson.get("must_names") or []))
        missing = [m for m in lesson.get("must") or [] if m not in earlier and not re.search(m, said, re.I)]
        if missing:
            return ("a beginner would not understand it: these are never explained: "
                    + ", ".join(names.get(m) or m.split("|")[0].strip("\\b") for m in missing)
                    + ". Teach the LESSON's terms" + (" before step 0" if n_steps else ""))
        first = next((k for k, b in enumerate(beats) if b.step >= 0), len(beats))
        if n_steps and lesson.get("must") and first < TEACH_FIRST[level]:
            return (f"only {first} sentence(s) before the first step: first teach the LESSON "
                    f"({DETAILS[level]['teach']}), then the steps")
    return ""


_UNITS = {w: k for k, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve "
                                         "thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * k for k, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split(), 0)
         if w != "_"}
_NUMBER_WORD = "|".join(sorted([*_UNITS, *_TENS, "hundred", "thousand"], key=len, reverse=True))
_NUMBER_RUN = re.compile(rf"\b(?:{_NUMBER_WORD})(?:(?:[\s-]+|(?<=hundred) and |(?<=thousand) and )(?:{_NUMBER_WORD}))*\b",
                         re.I)                 # "and" only in "two hundred and five", never "seven and three"
_MATH_BEFORE = {"plus", "minus", "times", "by", "equals", "as", "over", "becomes", "gives", "giving", "to",
                "than", "mod", "modulo", "remainder", "is"}
_MATH_AFTER = {"plus", "minus", "times", "divided", "equals", "mod", "modulo", "left", "bit", "bits"}
_TABLE_NAME = re.compile(r"\b([rtq]) (one|two|three)\b", re.I)       # "r two" -> r2, as the table shows it


def _number(words):
    total, part = 0, 0
    for w in words:
        if w in _UNITS:
            part += _UNITS[w]
        elif w in _TENS:
            part += _TENS[w]
        elif w == "hundred":
            part = (part or 1) * 100
        elif w == "thousand":
            total, part = total + (part or 1) * 1000, 0
    return total + part


def in_digits(sentence):
    """Number words written as digits ("two hundred fifty six" -> 256), as the captions
    and the voice need them. A lone "one" stays a word ("one way to see it")."""
    def swap(m):
        words = [w for w in re.split(r"[\s-]+", m.group(0).lower()) if w and w != "and"]
        if words == ["one"]:                     # a number only beside a math word: "one plus one", "t2 as one"
            before = re.findall(r"[a-z0-9]+", sentence[:m.start()].lower())[-1:]
            after = re.findall(r"[a-z]+", sentence[m.end():].lower())[:1]
            rest = sentence[m.end():].lstrip()
            ends = not rest or rest[0] in ".,!?;:"
            if not (set(before) & _MATH_BEFORE and (before != ["is"] or ends) or set(after) & _MATH_AFTER or
                    (before and before[0].isdigit())):
                return m.group(0)
        return str(_number(words))
    sentence = _TABLE_NAME.sub(lambda m: m.group(1) + str(_UNITS[m.group(2).lower()]), sentence)
    return _NUMBER_RUN.sub(swap, sentence)


_ACRONYM = re.compile(r"\b(?:Aes|Rsa|Des|Tcp|Udp|Xor|Crc|Dns|Http|Mtu|Rtt|Gf|Ip|Mac|Lan|Ack|Syn|Fin|Gcd|Crt)\b")


def clean_beats(scene, beats, detail=None):
    """The beats made usable, or None when they cannot be trusted (then the scene keeps
    its narration and is made as before). Unknown moods, anchors, words and effects are
    cleared instead of rejecting the beats. A few steps without their own sentence are
    accepted (they play inside the sentence before them); most of them are not."""
    import fact_check
    info = scene_steps(scene, detail)
    n_steps, anchors = len(info["steps"]), {a.lower(): a for a in info["anchors"]}
    if not beats or len(beats) > most_beats(scene, detail) + 4:
        return None
    import video_check
    lesson = info.get("lesson") or {}
    math_text = " ".join([*map(str, info["steps"]), str(info.get("facts") or ""), lesson.get("formula", ""),
                          *(lesson.get("terms") or []), *(lesson.get("board") or [])])
    out = []
    for beat in beats:
        sentence = video_check.plain_words(" ".join(str(beat.sentence).split()))
        sentence = _NUMBERED.sub("", sentence)       # "0: the first fragment..." is never read aloud
        lead = re.match(r"(\d{1,2})\s+(?=[a-z])(?!(?:goes|go|fits?|times|divided|plus|minus|mod|modulo|is|are|was|"
                        r"squared|cubed|and|or|to|of|x|bits?|bytes?|equals|leaves|left|over|into|by)\b)", sentence)   # "0 starts the process", "3 flips all bits": the
        if lead and int(beat.step) >= 0 and int(lead.group(1)) in (int(beat.step), int(beat.step) + 1):
            sentence = sentence[lead.end():]                 # step's number, never said
        sentence = sentence[:1].upper() + sentence[1:]
        if not sentence:
            continue                                 # an empty beat: left out
        if sentence[-1] not in ".!?":
            sentence += "."
        sentence = _ACRONYM.sub(lambda m: m.group(0).upper(), sentence)     # "Aes" -> "AES"
        sentence = in_digits(sentence)                  # "seventeen mod five" -> "17 mod 5" (captions show it)
        sentence = unslide(sentence)                     # never "the second bullet appears" read aloud
        sentence = unlined(sentence)                     # never "in line 12": the camera shows the line
        sentence = _math_case(sentence, math_text)      # "M(x) is irreducible" -> "m(x) is irreducible"
        step = int(beat.step) if 0 <= int(beat.step) < n_steps else -1
        point = anchors.get(str(beat.point_at).strip().lower(), "")
        note = board_note(getattr(beat, "board", ""))
        word = str(beat.on_word).strip() if point else ""
        if word and _norm(word) not in {_norm(w) for w in sentence.split()}:
            word = ""
        mood = beat.mood if beat.mood in MOODS else "calm"
        # two sentences in one beat: each becomes a beat (the step starts with the first); a
        # sentence too long for a two-line caption is cut in two where it reads well
        boxed = scene.diagram_type in ("packet_header", "explainer", "anim_explainer", "course_slide")   # its box stays on
        parts = [short for whole in split_sentences(sentence) for short in split_long(whole)]
        for k, part in enumerate(parts):
            first = k == 0
            out.append(_Beat()(
                sentence=part, step=step if first else -1, point_at=point if first or boxed else "",
                on_word=word if first and _norm(word) in {_norm(w) for w in part.split()} else "",
                mood=mood, effect=(beat.effect if beat.effect in EFFECTS else "") if first else "",
                board=note if first else ""))
    wrong = {sentence for sentence, _ in fact_check.mistakes("\n".join(b.sentence for b in out))}
    out = [b for b in out if b.sentence not in wrong and not fact_check.mistakes(b.sentence)]
    out = [b for b in out if not (b.step < 0 and is_filler(b.sentence))]   # says nothing: left out
    out = without_reading(out)                       # never "each arrow is one message": what it does instead
    if detail_level(detail) == "quick" and n_steps and scene.diagram_type in BUILT and before_steps(out) > 1:
        out = out[:1] + out[before_steps(out):]          # the built picture never waits long, empty
    out = _shown_first(scene, out, n_steps, bool(info.get("lesson")))
    if scene.diagram_type == "none" or not n_steps:   # an idea slide or a still picture that says the same
        out = _said_once(out)                        # point twice says it once (in a figure built step by step,
                                                     # the same rule said for a new row is that row's explanation)
    seen = -1
    for k, b in enumerate(out):                      # the same step number again: that step goes on
        if 0 <= b.step <= seen:
            if b.step == seen:
                out[k] = b.model_copy(update={"step": -1})
        seen = max(seen, out[k].step)
    steps_seen = [b.step for b in out if b.step >= 0]   # a sentence with a known mistake is left out
    if not out or steps_seen != sorted(set(steps_seen)):
        return None                                  # nothing left, or steps twice or going back
    if n_steps and (not steps_seen or len(steps_seen) < max(1, (n_steps * 3 + 3) // 4)):
        return None                                  # most steps must have their sentence
    return out


# Sentences that sound like teaching but say nothing a student can use
FILLER = re.compile(
    r"\b(?:the )?backbone of (?:the )?(?:internet|modern|network|communication|everything)|"
    r"\b(?:plays?|playing) (?:a |an )?(?:crucial|vital|key|important|huge|big|central|pivotal|essential) role\b|"
    r"\b(?:is|are) (?:absolutely |really |super |so )?(?:crucial|essential|vital|fundamental|important) (?:to|for) "
    r"(?:the )?(?:internet|modern|today|everything|how the internet|our)\b|"
    r"\blet(?:'?s| us) (?:dive|jump|get started|begin|explore|take a (?:closer )?look)\b(?! at)|"
    r"\blet(?:'?s| us) (?:see|find out|look at) what (?:we(?:'ll| will)?|you(?:'ll| will)?) (?:learn|cover|see)\b|"
    r"^\s*(?:now,? )?let(?:'?s| us) (?:look at|examine|check|go through) (?:the|this|each) (?:picture|diagram|figure|"
    r"table|chart|part)s?(?: of (?:the|this) (?:picture|diagram|figure|table))?(?: to see how it works| row by row| "
    r"one by one)?\s*[.!]?$|"
    r"\b(?:are you|get) ready\b|\bbuckle up\b|\bin today'?s (?:digital |connected |modern )?world\b|"
    r"\bisn'?t (?:that|it) (?:amazing|cool|fascinating|neat|incredible)\b|\bpretty (?:amazing|cool|neat)\b|"
    r"\bthe magic (?:of|behind|happens)\b|\bstay tuned\b|\bwithout (?:it|them|this), the internet would\b|"
    r"\b(?:let'?s|we'?ll) (?:wrap up|recap) (?:what we'?ve|everything)\b(?=[^.!?]*[.!?]?$)|"
    r"\byou(?:'ve| have)? now (?:understand|know|see|learned|mastered)\b|\bnow you (?:understand|know)\b|"
    r"\bacross the (?:entire |whole )?(?:globe|world|planet)\b|\b(?:the )?(?:entire|whole) "
    r"(?:globe|planet)\b|\bin today's (?:\w+ )?world\b|\bthe digital age\b|\bbackbone of (?:the )?"
    r"(?:modern )?(?:internet|communication|the web)|\bmagic of\b|\bpower of (?:the )?internet\b|"
    r"\bseamless(?:ly)?\b|\bincredible journey\b|\bfascinating world\b",
    re.I)


_NUMBERED = re.compile(r"^\s*(?:step\s*)?\d{1,2}\s*[:)]\s*|^\s*\d{1,2}\s+(?=\d)", re.I)  # a step number before a
                                                                        # sentence: "0: the first...", "0 729 divided by"


def spoken_words(text):
    """How many words the voice really says: an address is said in parts ("200 dot 23 dot
    16 dot 0 slash 21", 9 words), bits in groups, abbreviations in full."""
    import tts
    return len(re.findall(r"[A-Za-z0-9']+", tts.say_in_full(text)[0]))


def most_beats(scene, detail=None):
    """The most sentences a scene may have: its detail level's limit, or more when its
    picture has many parts to explain one by one (a header of 14 fields needs a sentence
    for each, plus its bullets and a short lesson)."""
    level = DETAILS[detail_level(detail)]
    return max(level["max_beats"], len(shown_parts(scene)) + len(scene.bullets) + level["teach_max"])


# A sentence that tells how to read the picture ("each arrow is one message", "the
# parties are the columns", "time goes down") instead of what happens in it
_DRAWN = r"(?:arrows?|columns?|rows?|boxe?s?|circles?|lines?|colou?rs?|bands?|lanes?|bars?|cells?|dots?|shapes?)"
READING = re.compile(
    rf"\b(?:each|every) {_DRAWN}\b(?: (?:of|in|on) (?:the|this) (?:picture|diagram|figure|table|chart|drawing))?"
    rf" (?:is|are|stands? for|represents?|means?) (?:one|a|an)\b|"
    rf"\b(?:the )?(?:parties|participants|devices|hosts|senders?|receivers?) are (?:the )?{_DRAWN}\b|"
    r"\btime (?:goes|runs|flows|moves|passes|increases) (?:down|downwards?|from (?:the )?top|to the right|left to right)\b|"
    r"\bread (?:the |this |each |it |them )?(?:arrows?|picture|diagram|figure|table|chart|rows?|columns?)?\s*"
    r"(?:from )?(?:the )?(?:top to (?:the )?bottom|left to right|bottom to top)\b|"
    # what a flowchart's shapes mean, the same in every flowchart: "diamonds show a decision", "the oval ends the flow"
    r"\b(?:diamonds?|ovals?|rectangles?|rounded boxes|boxe?s?|parallelograms?|ellipses?)\b[^.!?]{0,30}?\b(?:shows?|marks?|"
    r"means?|stands? for|represents?|is|are|ends?|starts?|begins?|holds?|contains?|asks?)\b[^.!?]{0,20}?\b(?:an? )?"
    r"(?:decisions?|questions?|choices?|yes.or.no|steps?|actions?|something done|start|end|the flow|process(?:es)?|"
    r"inputs?|outputs?)\b|"
    r"\barrows? (?:show|shows|give|gives|mark|marks|point|points) (?:the )?(?:flow|direction|order|next step)\b",
    re.I)


def is_reading(sentence):
    """A sentence about how to read the picture, not about the subject."""
    return bool(READING.search(sentence))


def without_reading(beats):
    """The beats without sentences that say how to read the picture; a step that started
    with one starts with the next sentence instead (or its own sentence stays, when it is
    the step's only one: a step is never left unsaid)."""
    beats, out = list(beats), []
    for k, beat in enumerate(beats):
        if not is_reading(beat.sentence):
            out.append(beat)
            continue
        nxt = beats[k + 1] if k + 1 < len(beats) else None
        if beat.step >= 0 and not (nxt is not None and nxt.step < 0 and not is_reading(nxt.sentence)):
            out.append(beat)                          # the step's only sentence: kept
        elif beat.step >= 0:
            beats[k + 1] = nxt.model_copy(update={"step": beat.step, "effect": nxt.effect or beat.effect})
    return out


def is_filler(sentence):
    """A sentence that only sounds important ("this is the backbone of the internet")
    and says nothing a student can use: no number, no term, nothing to learn."""
    if not FILLER.search(sentence):
        return False
    rest = FILLER.sub(" ", sentence)
    return len(re.findall(r"[a-z]{4,}", rest.lower())) < 6 and not re.search(r"\d", rest)


INTRO_SENTENCES = 2
WELCOME = re.compile(r"^\s*(?:hi|hello|hey)?[\s,!]*welcome\b", re.I)


def no_second_welcome(beats):
    """A scene after the first never welcomes the student again."""
    return [b for b in beats if not (b.step < 0 and WELCOME.search(b.sentence))] or beats


def trim_to(beats, most):
    """Beats that say more than about `most` words: the longest sentences that show no
    step and point at nothing (and are not the first) are left out until it fits."""
    def size(bs):
        return sum(len(re.findall(r"[A-Za-z0-9']+", b.sentence)) for b in bs)
    beats = list(beats)
    while size(beats) > most * 1.2:
        extra = [k for k, b in enumerate(beats) if k and b.step < 0 and not b.point_at]   # never a part's own line
        if not extra:
            break
        beats.pop(max(extra, key=lambda k: len(beats[k].sentence)))
    return beats


OPENING_QUESTION = re.compile(r"^\s*(?:so,?\s+)?(?:have you ever|ever wondered|did you ever|do you ever|have you noticed|"
                              r"why do some\b|what if\b|imagine\b)", re.I)


def short_intro(beats, bullets=()):
    """The first scene of a video: ONE opening sentence (the question that starts the
    video), then for each bullet the first sentence of its step (it explains that bullet
    as it appears); nothing more. Without bullets: at most INTRO_SENTENCES sentences."""
    beats = [b for b in beats if not is_filler(b.sentence)] or list(beats)
    if not bullets or not any(0 <= b.step < len(bullets) for b in beats):
        kept = beats[:INTRO_SENTENCES]
        return [b.model_copy(update={"step": -1, "point_at": "", "on_word": "", "board": ""}) for b in kept]
    opening = [b for b in beats[:before_steps(beats)]][:1]
    told = {}
    for b in beats:
        if 0 <= b.step < len(bullets) and b.step not in told:
            told[b.step] = b
    kept = [b.model_copy(update={"step": -1, "point_at": "", "on_word": "", "board": ""}) for b in opening]
    return kept + [told[k].model_copy(update={"board": ""}) for k in sorted(told)]


def short_summary(beats, bullets=()):
    """The last scene of a video: one sentence for each bullet (the first sentence of its
    step) and one closing sentence (the last one after the steps), about 20 to 25 seconds;
    no sentence said twice. Without bullet steps: at most 4 sentences."""
    beats = _said_once([b for b in beats if not is_filler(b.sentence)] or list(beats))
    told = {}
    for b in beats:
        if 0 <= b.step < len(bullets) and b.step not in told:
            told[b.step] = b
    if not told:
        return beats[:4]
    last_step = max(k for k, b in enumerate(beats) if b.step >= 0)
    closing = [b for b in beats[last_step + 1:] if b.step < 0][-1:]
    out = [told[k] for k in sorted(told)]
    return out + [c.model_copy(update={"point_at": "", "on_word": ""}) for c in closing
                  if not _repeats(c.sentence, [b.sentence for b in out])]


# ---------- a sentence about a figure is said while the figure is on screen ----------
_COUNTED = re.compile(r"(?<![\w.])((?:\d{1,3}\.){3}\d{1,3}(?:/\d{1,2})?|\d+(?:\.\d+)?)(?:\s+([A-Za-z]+))?")


def shown_text(scene):
    """What a scene shows in words: its slide's lines, its figure's steps and result, its
    network's labels, or its bullets."""
    parts = [scene.title, *scene.bullets]
    try:
        if scene.diagram_type == "course_slide":
            parts += [line["text"] for line in slide_text_lines(scene)]
        elif scene.diagram_type != "none":
            info = scene_steps(scene)
            parts += list(info.get("steps") or []) + [str(info.get("facts") or "")] + \
                [a for a in info.get("anchors") or [] if a != "picture"]
    except Exception:
        pass
    if scene.topology_dot:
        parts += re.findall(r'label\s*=\s*"([^"]*)"', scene.topology_dot)
    return re.sub(r"\s*/\s*", "/", " ".join(parts))


def claims(sentence):
    """[(value, noun or "")] a sentence states: addresses, and numbers 2 or more with the
    word they count ("3 routers", "6 subnets"); lone 0 and 1 say too little."""
    out = []
    for value, noun in _COUNTED.findall(re.sub(r"\s*/\s*", "/", sentence)):
        if "." in value or float(value) >= 2:
            out.append((value, (noun or "").lower()))
    return out


def shows_claims(found, text):
    """True when a picture's text shows every value (with its noun, when the noun is on the
    picture at all)."""
    stems = set(_stems(text))
    for value, noun in found:
        if not re.search(rf"(?<![\w.]){re.escape(value)}(?![\d])", text):
            return False
        if noun and _stems(noun) and _stems(noun)[0] in stems and not re.search(
                rf"(?<![\w.]){re.escape(value)}\s*\w*\s*{re.escape(noun[:4])}", text, re.I):
            return False
    return True


def misplaced(scenes):
    """[(sentence, from scene, to scene)]: a sentence whose numbers its own scene does not
    show, while exactly one other scene's picture shows them all (said there instead). The
    summary keeps its sentences (it recaps)."""
    texts = [shown_text(s) for s in scenes]
    out = []
    for k, scene in enumerate(scenes[:-1] if len(scenes) > 2 else scenes):
        for sentence in split_sentences(scene.narration):
            found = claims(sentence)
            if not found or any(shows_claims([c], texts[k]) for c in found):
                continue
            homes = [j for j, s in enumerate(scenes) if j != k and s.diagram_type != "none"
                     and shows_claims(found, texts[j])]
            if len(homes) == 1:
                out.append((sentence, k, homes[0]))
    return out


IDEA_MOST = 2              # times one idea is said in a video at most (the summary not counted)
# closing filler: grand words that teach nothing ("you now understand how IP organizes
# communication across the entire globe")


def said_too_often(sentence, earlier):
    """True when the idea of a sentence was already said IDEA_MOST times (earlier: the
    sentences of the scenes before)."""
    return sum(1 for e in earlier if same_idea(sentence, e)) >= IDEA_MOST


_EMPTY_POINTER = re.compile(r"^\s*(?:and\s+)?(?:now\s+)?(?:look(?:\s+at)?|see|examine|check|notice|observe|here is|"
                            r"and)\b", re.I)


def reads_footer(scene, sentence):
    """True when a sentence reads the slide's footer ("Network Layer Data Plane 4-50")."""
    for line in slide_text_lines(scene):
        f = line["text"]
        if not FOOTER.match(f):
            continue
        page = re.search(r"\d+\s*-\s*\d+", f)
        if page and re.search(re.escape(page.group(0)).replace(r"\ ", r"\s*"), sentence):
            return True
        if len(_idea_words(f)) >= 2 and set(_idea_words(f)) <= set(_idea_words(sentence)) and \
                re.search(r"\b(?:chapter|topic|section|sits|falls|lecture|slide|textbook)\b", sentence, re.I):
            return True
    return False


def without_empty_talk(scene, beats):
    """The beats without a sentence that reads the slide's footer, or that only points at a
    label without teaching ("Look at host.", "Examine part."): used when every rewrite
    failed, so the video never says them. A step's first sentence is kept."""
    out = [b for b in beats if b.step >= 0 or not (
        reads_footer(scene, b.sentence) or
        (_EMPTY_POINTER.match(b.sentence) and len(re.findall(r"[A-Za-z0-9.]+", b.sentence)) <= 4))]
    return out or list(beats)


def keep_said(beats, narration, patterns):
    """The beats still saying what the scene's script said for each pattern (a must-cover
    sub-topic's "said" patterns, key_facts.json): a script sentence that matched a pattern
    the beats no longer match is put back, before the closing "So ..." sentence (or at the
    end). Nothing changes when the beats say them all."""
    out = list(beats)
    said = " ".join(b.sentence for b in out)
    for pattern in patterns:
        if re.search(pattern, said, re.I) or not re.search(pattern, narration, re.I):
            continue
        sentence = next((x for x in split_sentences(narration) if re.search(pattern, x, re.I)), None)
        if not sentence:
            continue
        at = len(out) - 1 if out and re.match(r"\s*So\b", out[-1].sentence) else len(out)
        out.insert(at, _Beat()(sentence=sentence, step=-1, mood="calm", point_at="", on_word="", effect=""))
        said += " " + sentence
    return out


def keep_terms(beats, terms):
    """The beats with each [term, explanation] of the scene still said: when the rewrite
    into beats dropped an explanation, it is put back right after the first sentence that
    uses the term (a term the beats no longer use needs none)."""
    out = list(beats)
    for term, why in terms:
        where = re.compile(rf"(?<![\w/]){re.escape(term)}(?![\w])", re.I)
        first = next((j for j, b in enumerate(out) if where.search(b.sentence)), None)
        if first is None or any(same_idea(why, b.sentence) or why.rstrip(".") in b.sentence for b in out):
            continue
        out.insert(first + 1, _Beat()(sentence=why, step=-1, mood="calm", point_at="", on_word="", effect=""))
    return out


def not_said_before(beats, earlier, first=False, summary=False):
    """A scene's beats without what an earlier scene already said (earlier: their
    sentences) or an idea already said IDEA_MOST times (not in the summary), without
    filler (is_filler), and, after the first scene, without a second opening
    question ("Have you ever wondered...": the video asks it once, at its start). A
    step's first sentence is kept (a step is never left unsaid)."""
    out, carry = [], None
    for k, b in enumerate(beats):
        again = _repeats(b.sentence, earlier) or (not summary and said_too_often(b.sentence, earlier))
        opener = not first and bool(OPENING_QUESTION.search(b.sentence))
        if again or opener or is_filler(b.sentence):
            if b.step < 0:
                continue
            nxt = beats[k + 1] if k + 1 < len(beats) else None
            if nxt is not None and nxt.step < 0:          # a step's first sentence: its step moves to the next one
                carry = b.step
                continue
        if carry is not None and b.step < 0:
            b = b.model_copy(update={"step": carry})
        carry = None
        out.append(b)
    return out or list(beats)


def _Beat():
    from video_tools import Beat
    return Beat


_MATH_START = re.compile(r"^([A-Z])(\(x\)|\s*=|\s*≡|\s+(?:is|and|times|divided|mod)\b)")


def _math_case(sentence, math_text):
    """A sentence that starts with a one-letter name the figure writes in lower case gets it
    back in lower case: m(x) and M(x), or a and A, are different things in maths."""
    m = _MATH_START.match(sentence)
    if not m or m.group(1) == "I":
        return sentence
    up, low = m.group(1), m.group(1).lower()
    form = r"\(x\)" if m.group(2) == "(x)" else r"(?:\s*=|\s*≡|\s+(?:is|and|times)\b)"
    if re.search(rf"(?<![A-Za-z(]){low}{form}", math_text) and not re.search(rf"(?<![A-Za-z(]){up}{form}", math_text):
        return low + sentence[1:]
    return sentence


def board_note(note, most=60):
    """A note for the board: one whole phrase of at most `most` characters, or "" (a
    note is never cut in the middle). Written as given; only a plain first word gets a
    capital ("mod = remainder" -> "Mod = remainder"; "m(x)", "x ≡ a", "cwnd" stay)."""
    note = " ".join(str(note or "").split()).strip(" .;,")
    if not note or len(note) > most:
        return ""
    first = note.split(" ")[0]
    if re.fullmatch(r"[a-z]{3,}", first) and first not in ("cwnd", "ssthresh", "mod"):
        note = note[0].upper() + note[1:]
    return note


_BULLET = re.compile(r"^bullet (\d+)$", re.I)


def _shown_first(scene, beats, n_steps, has_lesson):
    """Never point at what is not on screen yet, and never talk long over an empty slide.
    A sentence pointing at the next bullet before its step makes that bullet appear (the
    later sentence of that step becomes an extra one); a pointer at a later bullet is
    dropped. A bullet slide without a lesson shows its first bullet by its 2nd sentence."""
    if scene.diagram_type != "none" or not n_steps:
        return beats
    out, shown, moved = [], -1, set()
    owners = {b.step for b in beats if b.step >= 0}
    for b in beats:
        if b.step >= 0:
            if b.step in moved:                         # its bullet was already shown, earlier
                b = b.model_copy(update={"step": -1})
            else:
                shown = max(shown, b.step)
        m = _BULLET.match(b.point_at or "")
        if m and b.step < 0:
            k = int(m.group(1)) - 1
            if k == shown + 1 and k < n_steps and k in owners:
                b, shown = b.model_copy(update={"step": k}), k
                moved.add(k)
            elif k > shown:
                b = b.model_copy(update={"point_at": "", "on_word": "", "effect": ""})
        out.append(b)
    first = next((k for k, b in enumerate(out) if b.step >= 0), None)
    if not has_lesson and first is not None and first > 1 and out[first].step == 0:
        out[1] = out[1].model_copy(update={"step": 0})
        out[first] = out[first].model_copy(update={"step": -1})
    return out


BOARD_MOST = 6         # notes on one board (Gemini's fill the gaps up to it; the lesson's are always kept)


def board_notes(scene, beats, lesson):
    """What the board shows while the lesson is taught, before the figure: [(beat index,
    note)] for the sentences before step 0, from their "board" notes, or else the lesson's
    terms the sentence says. The board stays until a sentence talks about the picture."""
    if not lesson:
        return [], 0
    first = next((k for k, b in enumerate(beats) if b.step >= 0), len(beats))
    end = first
    for k in range(first):
        if _ABOUT_PICTURE.search(beats[k].sentence):
            end = k
            break
    board = [(note, set(_stems(note))) for note in lesson.get("board") or [] if note]
    said = [set(_stems(beats[k].sentence)) for k in range(end)]
    chosen, taken = {}, set()
    for k in range(end):                      # 1. the lesson's own checked lines, where a sentence says one
        fits = [(len(said[k] & words) / len(words), n) for n, words in board if n not in taken and words]
        share, note = max(fits, default=(0, ""))
        if share >= 0.6:
            chosen[k] = note
            taken.add(note)

    def repeats(note, k):
        words = set(_stems(note))
        return any(len(words & set(_stems(other))) >= max(1, (len(words) + 1) // 2)
                   for j, other in chosen.items() if j != k)

    for k in range(end):                      # 2. Gemini's notes in the gaps: with content, about this very
        own = beats[k].board                  #    sentence (not the next one), saying something new
        if k in chosen or not own or len(chosen) >= BOARD_MOST:
            continue
        words = set(_stems(own))
        here = len(said[k] & words)
        nxt = len(said[k + 1] & words) if k + 1 < end else 0
        if (len(words) >= 3 or "=" in own) and here and here >= nxt and not repeats(own, k):
            chosen[k] = own
    notes = sorted(chosen.items())
    return notes, end


_ABOUT_PICTURE = re.compile(r"\b(?:table|row|rows|column|columns|picture|figure|diagram|chart|on screen|look at)\b",
                            re.I)
_COMMON = set("the a an of to and is in it so we our this that for with as are be by on or at its it's you "
              "your here there then when what which where how why can will one two if no not do up".split())


def _stems(text):
    """Words without a plural or verb ending (cost, costs; divides, divide)."""
    return [_SAME.get(w, w) for w in (re.sub(r"(?:ing|es|ed|s)$", "", w) for w in _words(text))]


_SAME = {"modulo": "mod", "modular": "mod", "fraction": "divide", "division": "divide", "dividing": "divide",
         "multiplication": "multiply", "multiplying": "multiply", "addition": "add", "subtraction": "subtract"}


def _words(text):
    return [w for w in re.findall(r"[a-z0-9^]+", str(text).lower()) if w not in _COMMON and len(w) > 1]


_SAID_STEP = re.compile(r"^\s*(?:in\s+|at\s+)?step\s+\d+\s*[,:]?\s*", re.I)


_SEE_VERB = re.compile(r"^(?:shows|illustrates|captures|displays|depicts|presents|reveals|has|sees)\s+", re.I)


def _base_verb(verb):
    """finishes -> finish, follows -> follow, carries -> carry."""
    v = verb.lower()
    irregular = {"is": "are", "has": "have", "was": "were", "does": "do", "goes": "go"}
    if v in irregular:
        return irregular[v]
    if re.search(r"(?:ss|sh|ch|x|z)es$", v):
        return v[:-2]
    if v.endswith("ies"):
        return v[:-3] + "y"
    return v[:-1] if v.endswith("s") and not v.endswith("ss") else v


def unnumbered(beats):
    """Beats that read the step numbers aloud ("Step 0 shows the sender...") said
    without them ("Here we see the sender..."): for a thin answer that is used anyway."""
    out, k = [], 0
    for b in beats:
        sentence = b.sentence
        if _SAID_STEP.match(sentence):
            rest = _SAID_STEP.sub("", sentence)
            lead = ("Here we see ", "Now we see ")[k % 2]
            k += 1
            if _SEE_VERB.match(rest):                       # "Step 1 has the sender push packet 3"
                sentence = lead + _SEE_VERB.sub("", rest)
            elif re.match(r"[a-z]+s\b", rest) and not re.match(r"(?:this|its|is|was|as|us|thus)\b", rest):
                verb, tail = rest.split(" ", 1) if " " in rest else (rest, "")
                sentence = f"Now we {_base_verb(verb)} {tail}".strip()      # "Step 7 finishes the transfer"
            else:
                sentence = rest[:1].upper() + rest[1:]
        sentence = re.sub(r"\bsteps?\s+\d+\b", "this step", sentence, flags=re.I)   # "now step 0 appears"
        out.append(b.model_copy(update={"sentence": sentence}))
    return out


# talking about the slide instead of the subject ("the second bullet appears", "on screen")
_ORDINAL = r"(?:first|second|third|fourth|fifth|next|last|final)"
_SLIDE_TALK = re.compile(rf"\b(?:{_ORDINAL}\s+(?:bullet|point)s?\b|bullets?\b|bullet points?|on\s+(?:the\s+|your\s+)?"
                         rf"screen|appears on|slide\b)", re.I)
_SLIDE_FIXES = [
    # "Let us look at the first bullet on screen showing X" / "the second bullet appears providing X"
    (re.compile(rf"(?:(?:let us|let's)\s+look\s+at\s+|look\s+(?:here\s+)?at\s+|we\s+(?:see|have)\s+)?the\s+"
                rf"{_ORDINAL}\s+(?:bullet|point)(?:\s+on\s+(?:the\s+|your\s+)?screen)?(?:\s+(?:appears|says|is))?"
                rf",?\s+(?:showing|providing|about|with|which\s+(?:says|is about|provides|shows|is))\s+", re.I),
     "we look at "),
    # "... in the third bullet" / "... on the screen"
    (re.compile(rf"\s+(?:in|on|from)\s+the\s+{_ORDINAL}\s+(?:bullet|point)(?:\s+on\s+(?:the\s+)?screen)?", re.I), ""),
    (re.compile(r"\s+(?:on|to)\s+(?:the\s+|your\s+)?screen\b", re.I), ""),
    # "The finished figure shows X" / "the finished figure, where X"
    (re.compile(r"\bthe\s+finished\s+(?:figure|picture|table)\b", re.I), "the result"),
]


def unslide(sentence):
    """A sentence that talks about the slide said about the subject instead ("Next, the
    second bullet appears providing reliable transfer." -> "Next, we look at reliable
    transfer."). What cannot be repaired is left for thin() to send back."""
    before = sentence
    for pattern, new in _SLIDE_FIXES:
        sentence = pattern.sub(new, sentence)
    if sentence == before:
        return sentence
    sentence = re.sub(r"\s+([,.!?])", r"\1", sentence).strip()
    return sentence[:1].upper() + sentence[1:]


def _said_once(beats):
    """The beats without a sentence that repeats an earlier one (an extra one, never a
    step's first); its pointer moves to the sentence that is kept, if that has none."""
    kept = []
    for b in beats:
        if b.step < 0:
            twin = next((k for k, e in enumerate(kept) if _repeats(b.sentence, [e.sentence])), None)
            if twin is not None:
                if b.point_at and not kept[twin].point_at:
                    kept[twin] = kept[twin].model_copy(update={"point_at": b.point_at, "on_word": "",
                                                               "effect": b.effect})
                continue
        kept.append(b)
    return kept


def _numbers(text):
    return re.findall(r"\d+(?:\.\d+)?", str(text))


def _in_order(part, whole):
    it = iter(whole)
    return all(any(x == y for y in it) for x in part)


def _repeats(sentence, earlier):
    """True when a sentence says again what an earlier one of the scene said: at least 4
    meaningful words and 60% of them the same, and the same numbers (in the same order)
    — "1066 divided by 904" is not "1970 divided by 1066" said again."""
    words = set(_stems(sentence))
    if len(words) < 4:
        return False
    numbers = _numbers(sentence)
    for e in earlier:
        same = len(words & set(_stems(e)))
        if same >= 4 and same >= 0.6 * min(len(words), len(set(_stems(e)))) and _in_order(numbers, _numbers(e)):
            return True
    return False


# ---------- the time-warp: animation steps start with their sentences ----------

def warp(anchors, natural, end):
    """A function real_time -> animation_time. anchors: [(real_s, anim_s)] going up in
    both, for example "step 2 (at 3.8 s in the animation) starts when its sentence
    starts (at 6.1 s of the voice)". Between two anchors the animation moves at its own
    speed and then holds until the next sentence; when a sentence is shorter than its
    step, the step plays faster. After the last anchor it plays to its end (natural)."""
    points = [(0.0, 0.0)]
    for r, a in anchors:                 # going up in both, never past the animation's end
        a = min(max(0.0, a), natural)
        if (r > 0 or a > 0) and r >= points[-1][0] and a >= points[-1][1]:
            points.append((r, a))
    points.append((max(end, points[-1][0] + (natural - points[-1][1])), natural))

    def at(t):
        for (r0, a0), (r1, a1) in zip(points, points[1:]):
            if t < r1:
                if a1 <= a0:
                    return a0
                span_real, span_anim = r1 - r0, a1 - a0
                if span_anim <= span_real:            # natural speed, then hold just before the next step
                    return min(a0 + (t - r0), max(a0, a1 - 1e-3))
                return a0 + (t - r0) * span_anim / span_real
        return natural
    return at


def step_anchors(beats, times, step_times, frames=None):
    """[(sentence start, step start)] of every beat that starts a step; None if they do not fit.
    frames: the animation step where each of the scene's steps starts (scene_steps), when
    they are not simply 0, 1, 2..."""
    if not times or len(times) != len(beats) or not step_times:
        return None
    if frames:
        if max(frames) >= len(step_times):
            return None
        step_times = [step_times[f] for f in frames]
    pairs = [(times[k][1], step_times[b.step]) for k, b in enumerate(beats)
             if 0 <= b.step < len(step_times)]
    if not pairs or any(r1 <= r0 or a1 <= a0 for (r0, a0), (r1, a1) in zip(pairs, pairs[1:])):
        return None
    return pairs


# ---------- the same idea twice in a scene ----------
# words that say the same thing in a claim ("expensive" and "costly", "delay" and "wait")
_IDEA = {"costly": "cost", "expensiv": "cost", "expensive": "cost", "pricey": "cost", "money": "cost",
         "cheap": "cheap", "cheaper": "cheap", "wait": "delay", "latency": "delay", "slow": "delay",
         "faster": "fast", "quick": "fast", "quicker": "fast", "speed": "fast", "speedup": "fast",
         "upgrad": "upgrade", "buy": "upgrade", "queu": "queue", "line": "queue", "pile": "queue",
         "minute": "minute", "second": "second", "sec": "second", "utilization": "util", "usage": "util",
         "use": "util", "high": "big", "heavy": "big", "large": "big", "huge": "big"}
_IDEA_SKIP = {"so", "that", "this", "our", "your", "really", "just", "now", "also", "very", "much", "more", "less",
              "let", "us", "we", "you", "it", "its", "becaus", "because", "which", "every", "single", "all"}


def _idea_words(sentence):
    return {_IDEA.get(w, w) for w in _stems(sentence) if w not in _IDEA_SKIP and not re.fullmatch(r"[\d.]+", w)}


def _idea_numbers(sentence):
    return {float(n) for n in re.findall(r"(?<![\d.])(?:\d*\.\d+|\d+)", sentence)}


def same_idea(sentence, earlier):
    """True when a sentence says again what an earlier one says: most of its claim words
    are the same (synonyms count: "expensive", "costly"), or it has the same numbers and
    shares at least 2 claim words ("cuts the delay to 2 seconds", "turns minutes into 2
    seconds")."""
    a, b = _idea_words(sentence), _idea_words(earlier)
    if len(a) < 3 or len(b) < 3:
        return False
    shared = len(a & b)
    na, nb = _idea_numbers(sentence), _idea_numbers(earlier)
    if na and nb and not (na & nb):                     # other numbers: another fact ("304", then "200 OK")
        return False
    if shared >= 3 and shared >= 0.6 * len(a):          # it adds almost nothing new
        return True
    if shared >= 3 and shared >= 0.6 * min(len(a), len(b)) and shared >= 0.4 * max(len(a), len(b)):
        return True                                     # the other one says it all, and a little more
    if na and na == nb and shared >= 2:
        return True
    return bool(na and nb) and (na <= nb or nb <= na) and shared >= 3   # the same numbers, a few more


def covers(longer, shorter):
    """True when a sentence says all a shorter one says, and more (its claim words and numbers)."""
    return (_idea_words(shorter) <= _idea_words(longer) | {"drop", "cut", "fall", "reduc"}
            and _idea_numbers(shorter) <= _idea_numbers(longer)
            and len(_idea_words(longer)) > len(_idea_words(shorter)))


# The same idea twice. Four places, one rule (same_idea), two stages and two scopes:
#   the script (sentences): once_each in a scene; video_script.without_repeats across the
#   video (also: an idea at most IDEA_MOST times, no filler);
#   the beats (sentences with steps): ideas_once in a scene; not_said_before across the
#   scenes before it. A step's first sentence and a closing "So ..." are always kept.

def _twin(sentence, earlier, last=False):
    """The index of the earlier sentence a sentence repeats, or None (a closing "So ..."
    sentence, last=True, repeats nothing: it says what the result means)."""
    if last and re.match(r"\s*So\b", sentence):
        return None
    return next((k for k, e in enumerate(earlier) if same_idea(sentence, e)), None)


def once_each(sentences):
    """The sentences without one that repeats an earlier one's idea: the first is kept,
    in its place, but said with the later words when they say all it says and more
    ("about 2 seconds" then "about 2 seconds, but it is expensive": the key fact stays)."""
    kept = []
    for n, sentence in enumerate(sentences):
        twin = _twin(sentence, kept, last=n == len(sentences) - 1)
        if twin is None:
            kept.append(sentence)
        elif covers(sentence, kept[twin]):
            kept[twin] = sentence
    return kept


def ideas_once(beats):
    """once_each for a scene's beats: a step's first sentence is always kept (a step is
    never left unsaid); a repeat that says more gives its words to the first one."""
    kept = []
    for n, b in enumerate(beats):
        twin = _twin(b.sentence, [e.sentence for e in kept], last=n == len(beats) - 1)
        if twin is None or b.step >= 0:
            kept.append(b)
        elif covers(b.sentence, kept[twin].sentence):
            kept[twin] = kept[twin].model_copy(update={"sentence": b.sentence})
    return kept


def part_said(scene, sentence):
    """The part of a slide or network that shows a number the sentence says ("97 percent":
    the line or node "access link utilization = 1.50/1.54 = 97.4%"), or "" (the one with
    most of its numbers; small counts do not count)."""
    import slide_lines
    said = [float(n) for n in re.findall(r"(?<![\d.])(?:\d*\.\d+|\d+)", sentence)]
    said = [n for n in said if n > slide_lines.SMALL or not n.is_integer()]
    if not said:
        return ""
    if scene.diagram_type == "course_slide":
        parts = [(f"line {k}", line["text"]) for k, line in enumerate(slide_text_lines(scene), start=1)]
    elif scene.diagram_type in ("topology", "flowchart"):
        parts = [(name, name) for name in scene_steps(scene).get("anchors") or [] if name != "picture"]
    else:
        return ""
    best, most = "", 0
    for name, text in parts:
        shown = slide_lines.numbers_in(text)
        hits = sum(1 for n in said if not slide_lines.unsupported(f"{n:g}", shown))
        if hits > most:
            best, most = name, hits
    return best


# an IP address said in a sentence ("223.1.1.1", "200.23.16.0/23")
_ADDRESS = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?:\s?/\d{1,2})?(?![\w.]*\d)")
# a value only pointed at ("this block", "this address", "the one shown"): the voice must read the value
_VAGUE = re.compile(r"\b(?:this|that|the)\s+(?:(?:ip|ipv4)\s+)?(ip|address|block|network|subnet|prefix|range|"
                    r"one|value|number|slice)(?:\s+(?:shown|here|highlighted))?\b|\bthe\s+(ip|address|block|"
                    r"network|subnet|prefix|range|one|value|number)\s+shown\b", re.I)


# a slide's footer ("Network Layer: Data Plane 4-48", "Transport Layer 3-12", a page number): never taught
FOOTER = re.compile(r"^\s*(?:[A-Za-z][\w ,:&/'-]*\s)?\d{1,2}\s*-\s*\d{1,3}\s*$|^\s*\d{1,3}\s*$")


def _parts(scene):
    """[(name, text)] of the parts of a slide or network that can be lit (not a slide's footer)."""
    if scene.diagram_type == "course_slide":
        return [(f"line {k}", line["text"]) for k, line in enumerate(slide_text_lines(scene), start=1)
                if not FOOTER.match(line["text"])]
    if scene.diagram_type in ("topology", "flowchart"):
        return [(name, name) for name in scene_steps(scene).get("anchors") or [] if name != "picture"]
    return []


def _shown_in(address, parts):
    """The part whose text shows the address: with its prefix first ("200.23.16.0/23", not
    the line of "200.23.16.0/20"), then the bare address."""
    def has(text, wanted):
        return re.search(rf"(?<![\w.]){re.escape(wanted)}(?![\w.]*\d)", re.sub(r"\s*/\s*", "/", str(text)))
    for wanted in dict.fromkeys([address, address.split("/")[0]]):
        for name, text in parts:
            if has(text, wanted):
                return name
    return ""


def this_address(scene, sentence):
    """(sentence, part): the part of the slide or network that shows the IP address a
    sentence says is lit, while the voice READS the address (never only "this IP": the
    student hears the value it points at). (sentence, "") when it says no address shown
    there; two different addresses: the first one is lit."""
    parts = _parts(scene)
    for m in _ADDRESS.finditer(sentence):
        name = _shown_in(re.sub(r"\s+", "", m.group(0)), parts)
        if name:
            return sentence, name
    return sentence, ""


def has_value(text):
    """True when a text shows a number or an address worth reading (not a lone small count)."""
    return bool(_ADDRESS.search(str(text)) or re.search(r"\d", re.sub(r"\b(?:line|step|row)\s*\d+", "", str(text))))


def _values(text):
    """The addresses a text shows, else its numbers (not a "line 3" or "step 2" label)."""
    text = re.sub(r"\s*/\s*", "/", str(text))
    found = [m.group(0) for m in _ADDRESS.finditer(text)]
    return found or re.findall(r"\d+(?:\.\d+)?", re.sub(r"\b(?:line|step|row)\s*\d+", "", text))


def vague_value(sentence, part_text):
    """True when a sentence only points at the values of the part it lights ("Organization 1
    gets this block") instead of saying them: it says "this block" (or the like) and none
    of the addresses (or numbers) the part shows."""
    shown = _values(part_text)
    if not _VAGUE.search(sentence) or not shown:
        return False
    said = re.sub(r"\s*/\s*", "/", sentence)
    if _ADDRESS.search(str(part_text)):
        return not any(a.split("/")[0] in said for a in shown)
    return not any(re.search(rf"(?<![\d.]){re.escape(n)}(?![\d])", said) for n in shown)


def say_values(scene, beat):
    """The beat with "this block" / "this address" (and the like) replaced by the address
    its lit part shows ("the block 200.23.18.0/23"), so the voice reads the value. The beat
    itself when there is nothing to put in."""
    text = dict(_parts(scene)).get(beat.point_at, "")
    if not vague_value(beat.sentence, text):
        return beat
    found = _ADDRESS.search(re.sub(r"\s*/\s*", "/", text))
    if not found:
        return beat
    m = _VAGUE.search(beat.sentence)
    noun = (m.group(1) or m.group(2) or "address").lower()
    noun = "address" if noun in ("ip", "one", "value", "number") else noun
    words = f"the {noun} {found.group(0)}"
    if not beat.sentence[:m.start()].strip():
        words = words[0].upper() + words[1:]
    return beat.model_copy(update={"sentence": beat.sentence[:m.start()] + words + beat.sentence[m.end():]})


def parts_said(scene, beats):
    """The beats of a slide or network scene with the part each sentence's numbers are on
    lit when the sentence names none (the camera and the box then follow it). An IP
    address said there lights its part, and is read out (this_address); a sentence that
    only says "this block" of a lit part with an address says the address (say_values)."""
    if scene.diagram_type not in ("course_slide", "topology", "flowchart"):
        return beats
    out = []
    for b in beats:
        _, part = this_address(scene, b.sentence)
        if part:
            out.append(b.model_copy(update={"point_at": part, "on_word": ""}))
            continue
        if not b.point_at or b.point_at.lower() == "picture":
            part = part_said(scene, b.sentence)
            if part:
                b = b.model_copy(update={"point_at": part, "on_word": ""})
        out.append(say_values(scene, b))
    return out
