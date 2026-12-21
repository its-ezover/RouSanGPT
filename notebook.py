"""The notebook: when the narrator starts working something out, a notebook page comes in
next to the slide, and each calculation is written on it while it is said, like a teacher
solving the problem on paper ("1.50 Mbps ÷ 1.54 Mbps = 0.97 = 97%").

    lines = notebook.calculations(scene.beats)       [(beat index, "9 ^ 3 = 729")]
    frame_fn = notebook.with_notebook(scene, times, frame_fn, card)

A sentence is a calculation when, with its words read as math ("divided by" ÷, "times" ×,
"to the power" ^, "which is" =, "dividing 729 by 55 leaves a remainder of 14" 729 mod 55 =
14), it has a run of numbers joined by an operator. Its line is written on the page from
when the sentence starts until it ends; the page stays until the scene ends, and the slide
(or figure) moves to the left to make room for it. Without a calculation nothing changes.
"""
import re

from PIL import Image, ImageDraw

SLIDE_IN = 0.6           # seconds the page takes to come in (and the slide to move over)
LEAD = 0.3               # the page is in place this long before the first line is written
NOT_BEFORE = 0.5         # seconds into the scene: the page never comes before (the Predict card's picture)
WRITE_MOST = 2.2         # seconds a line takes to be written, at most (else: while it is said)
PAGE_SHARE = 0.40        # of the frame's width
MARGIN = 26              # px around the page and the slide
ROW = 44                 # px between the page's ruled lines (at 720p)
TEXT_PX = 25
LINES_SHOWN = 7          # the last lines; older ones scroll off the top
LINE_CHARS = 30          # a longer line is cut where an "=" is, and goes on the next row
PAPER, RULE, MARGIN_RED, INK, NOW = (252, 249, 238), (200, 216, 236), (232, 140, 140), (28, 52, 132), (255, 241, 168)

# ---------- 1. Which sentences calculate, and their lines ----------
_NUM = r"\d+(?:\.\d+)?%?"
_REMAINDER = re.compile(rf"\bdividing ({_NUM}) by ({_NUM}) leaves a remainder of ({_NUM})", re.I)
_WORDS = [                                  # (spoken words, math), in this order
    (r"\bis equal to\b|\bequals\b", "="), (r"\bleaves a remainder of\b", "≡"),
    (r"\bdivided by\b", "÷"), (r"\bmultiplied by\b|\btimes\b", "×"), (r"\bplus\b", "+"), (r"\bminus\b", "−"),
    (r"\bto the power of\b|\bto the power\b|\bto the\b(?=\s+\d)", "^"), (r"\bsquared\b", "^ 2"),
    (r"\bmodulo\b|\bmod\b", "mod"),
    (r"\bwhich is\b|\bthat is\b|\bgives (?:a |an |the )?[a-z]+ of\b|\bgives\b|\bleaves\b|\bis\b|\bare\b", "="),
    (r"(?<=%) of\b", "×"),                  # "60% of 1.50 Mbps"
    (r"\ba few milliseconds\b|\bmilliseconds\b", "~ms"),
    (r"\bpercent\b", "%"), (r"\bseconds?\b", "s"), (r"\bkilobits\b", "kb"), (r"\babout\b", "≈"),
]
_UNITS = {"Mbps", "Gbps", "kb", "s", "ms", "bits", "addresses", "hosts"}
_VARS = re.compile(r"^(?:[xyndecmpqk]|~ms|phi\(n\)|gcd\(\d+,\d+\))$")
_OPS = {"÷", "×", "+", "−", "^", "mod"}
_LABELS = {"utilization", "delay", "traffic", "n", "d", "c", "m", "e", "phi(n)", "acknum", "seq"}


def _math(sentence):
    """The sentence with its spoken math written as math."""
    text = _REMAINDER.sub(r"\1 mod \2 = \3", sentence)
    text = re.sub(r"gcd\((\d+),\s*(\d+)\)", r"gcd(\1,\2)", text)
    for pattern, math in _WORDS:
        text = re.sub(pattern, f" {math} ", text, flags=re.I)
    text = re.sub(r"(\d)\s*-\s*(\d)", r"\1 − \2", text)
    text = re.sub(r"([=+×÷^−≡])", r" \1 ", text)
    return re.sub(r"[,;:]", " ", text)


def _term(token):
    return bool(re.fullmatch(_NUM, token.lstrip("−")) or _VARS.match(token))


def lines_of(sentence):
    """The calculations a sentence says, as lines ("1.50 Mbps ÷ 1.54 Mbps = 0.97 = 97%"):
    each run of numbers (with their units, "minus 13" as −13) joined by operators, with
    at least one of ÷ × + − ^ mod and at least 3 numbers. [] when it says none."""
    tokens = [t.strip(".?!()") if not _VARS.match(t) else t for t in _math(sentence).split()]
    for k in range(len(tokens) - 1):          # "minus 13" where a number is expected: −13
        if tokens[k] == "−" and re.fullmatch(_NUM, tokens[k + 1]) and \
                (k == 0 or not _term(tokens[k - 1]) and tokens[k - 1] not in _UNITS):
            tokens[k], tokens[k + 1] = "", "−" + tokens[k + 1]
    tokens = [t for t in tokens if t]
    out, k = [], 0
    while k < len(tokens):
        if not _term(tokens[k]):
            k += 1
            continue
        run, j, need_term = [], k, True
        while j < len(tokens):
            t = tokens[j]
            if need_term and t == "≈" and j + 1 < len(tokens) and _term(tokens[j + 1]):
                run.append("≈")
                j += 1
                continue
            if need_term and _term(t):
                run.append(t)
                if j + 1 < len(tokens) and tokens[j + 1] in _UNITS:
                    run[-1] += " " + tokens[j + 1]
                    j += 1
                need_term = False
            elif not need_term and (t in _OPS or t in ("=", "≡")):
                run.append(t)
                need_term = True
            else:
                break
            j += 1
        if need_term and run:
            run.pop()                         # a run never ends on an operator
        numbers = [t for t in run if re.match(r"−?\d", t)]
        if any(t in _OPS for t in run) and len(numbers) >= 3:
            label = tokens[k - 2] if k >= 2 and tokens[k - 1] == "=" else ""
            line = " ".join(run).replace(" ^ ", "^").replace("≈ ", "≈")
            if is_true(line):
                out.append(f"{label} = {line}" if label.lower() in _LABELS else line)
        k = j if j > k else k + 1
    return out


def _value(side):
    """What one side of a line is worth, or None when it has letters or is too big to work out."""
    text = re.sub(r"(?<=\d) (?:Mbps|Gbps|kb|s|ms|bits|addresses|hosts)\b", "", side.replace("≈", "")).strip()
    text = re.sub(r"(\d+(?:\.\d+)?)%", r"(\1*0.01)", text)
    big = re.fullmatch(r"(\d+)\^(\d+) mod (\d+)", text)
    if big:
        return pow(*(int(v) for v in big.groups())) if int(big[3]) else None
    if any(int(v) > 400 for v in re.findall(r"\^(\d+)", text)):
        return None
    text = re.sub(r"(?<![\d.])0+(?=\d)", "", text)
    for sign, code in (("÷", "/"), ("×", "*"), ("−", "-"), ("^", "**"), (" mod ", " % ")):
        text = text.replace(sign, code)
    if not text or re.search(r"[^\d.\s()*/+%-]", text):
        return None
    try:
        return float(eval(text, {"__builtins__": {}}))        # (only digits and operators are left)
    except (SyntaxError, ArithmeticError, TypeError, ValueError):
        return None


def is_true(line):
    """True for a line worth writing: something is worked out in it, and every side that can be
    computed gives the same number (rounding allowed). "the inverse of 550 modulo 1759 is 355" was
    once written as "550 mod 1759 = 355", which is false; a formula said aloud works nothing out."""
    if "≡" in line:
        return True
    values = [v for v in map(_value, line.split(" = ")) if v is not None]
    return len(values) > 1 and all(abs(v - values[0]) <= max(0.02 * abs(values[0]), 0.006) for v in values)


def line_of(sentence):
    """The longest calculation a sentence says, or "" (lines_of)."""
    return max(lines_of(sentence), key=len, default="")


_RESULT_LABELS = "|".join(re.escape(w) for w in sorted(_LABELS - {"n", "d", "c", "m", "e"}, key=len, reverse=True))
_RESULT = re.compile(rf"\b({_RESULT_LABELS}) = (≈ ?)?"
                     rf"({_NUM}(?: (?:Mbps|Gbps|s|ms))?)", re.I)


def result_of(sentence):
    """The result a sentence gives right after a calculation ("the total delay is about
    1.2 seconds": "delay = ≈1.2 s"), or ""."""
    m = _RESULT.search(" ".join(_math(sentence).split()))
    return f"{m.group(1)} = {(m.group(2) or '').strip()}{m.group(3)}" if m else ""


def calculations(beats):
    """[(beat index, line)] of the sentences that work something out (the same line once),
    and of a result said right after one."""
    out, seen = [], set()
    for k, beat in enumerate(beats or []):
        lines = lines_of(beat.sentence)
        if not lines and out and out[-1][0] == k - 1:
            lines = [result_of(beat.sentence)]
        for line in lines:
            if line and line not in seen:
                seen.add(line)
                out.append((k, line))
    return out


# ---------- 2. The page ----------
_RAISED = str.maketrans("0123456789−", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _rows(lines):
    """Each line cut into rows that fit the page (a cut goes before an "=")."""
    rows = []
    for k, line in enumerate(lines):
        line = re.sub(r"\^(−?\d+)", lambda m: m[1].translate(_RAISED), line)        # 9^3: a raised 3
        while len(line) > LINE_CHARS:
            cut = line.rfind(" = ", 0, LINE_CHARS)
            if cut <= 0:
                cut = line.rfind(" ", 0, LINE_CHARS)
            if cut <= 0:
                break
            rows.append((k, line[:cut]))
            line = "  " + line[cut:].strip()
        rows.append((k, line))
    return rows


def page(size, lines, writing=1.0, title="Working it out"):
    """The notebook page (an RGB picture of size) with its lines; the last one written up
    to the share `writing` of it (0 to 1), with the pen at its tip."""
    import animation_tools
    w, h = size
    img = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(img)
    top = int(ROW * 1.4)
    for y in range(top, h - 6, ROW):
        d.line([(10, y), (w - 10, y)], fill=RULE, width=1)
    d.line([(44, 6), (44, h - 6)], fill=MARGIN_RED, width=2)
    for y in range(ROW // 2, h, ROW * 2):               # the holes of a ring binder
        d.ellipse([12, y - 6, 24, y + 6], fill=(225, 222, 210))
    d.text((56, top - ROW + 8), title, fill=(120, 120, 140), font=animation_tools.font(18, True))
    font = animation_tools.font(TEXT_PX)
    rows = _rows(lines)
    room = max(1, (h - top) // ROW)
    rows = rows[-min(room, LINES_SHOWN):]
    last = len(lines) - 1
    for r, (k, text) in enumerate(rows):
        y = top + r * ROW
        if k == last:
            d.rectangle([48, y + 4, w - 12, y + ROW - 4], fill=NOW)      # the line being written now
            mine = [t for kk, t in rows if kk == last]
            before = sum(len(t) for t in mine[:mine.index(text)]) if text in mine else 0
            total = sum(len(t) for t in mine) or 1
            shown = max(0, min(len(text), int(round(writing * total)) - before))
            part = text[:shown]
        else:
            part = text
        d.text((56, y + (ROW - TEXT_PX) // 2 - 2), part, fill=INK, font=font)
        if k == last and 0 < writing < 1 and part and len(part) < len(text):
            x = 56 + d.textlength(part, font=font)
            d.line([(x + 2, y + ROW - 8), (x + 14, y + 6)], fill=(60, 60, 60), width=4)     # the pen
    d.rectangle([0, 0, w - 1, h - 1], outline=(210, 204, 186), width=2)
    return img


# ---------- 3. The frame: the slide moves left, the page comes in ----------
def layout(frame_size, card, page_bottom=None):
    """(slide box, page box) of a frame with the notebook: the card's picture fits in the
    slide box (to the left), the page is to its right, between the card's top and
    page_bottom (above the mascot, when it is on)."""
    w, _ = frame_size
    x0, top, x1, bottom = card
    page_w = int(w * PAGE_SHARE)
    px1 = w - MARGIN
    px0 = px1 - page_w
    return (MARGIN, top, px0 - MARGIN, bottom), (px0, top, px1, page_bottom or bottom)


def _fit(box, size):
    """The box of a picture of size shrunk to fit in box (centred), and its scale."""
    bw, bh = box[2] - box[0], box[3] - box[1]
    s = min(bw / size[0], bh / size[1], 1.0)
    w, h = int(size[0] * s), int(size[1] * s)
    x, y = box[0] + (bw - w) // 2, box[1] + (bh - h) // 2
    return (x, y, x + w, y + h), s


def compose(frame, card, lines, writing, q, page_bottom=None, still=False):
    """The frame with the notebook: q (0 to 1) how far the page has come in. still: only the page
    comes in, what is on the frame stays where it is."""
    frame = frame.convert("RGB")
    if q <= 0 or not lines:
        return frame
    x0, top, x1, bottom = [int(v) for v in card]
    slide_box, page_box = layout(frame.size, card, page_bottom)
    out = frame.copy()
    if not still:
        content = frame.crop((x0, top, x1, bottom))
        target, _ = _fit(slide_box, content.size)
        full = (x0, top, x1, bottom)
        now = tuple(int(a + (b - a) * q) for a, b in zip(full, target))
        strip = frame.crop((0, top, max(1, x0 // 2), bottom))       # the background beside the card
        out.paste(strip.resize((frame.size[0], bottom - top)), (0, top))
        out.paste(content.resize((max(1, now[2] - now[0]), max(1, now[3] - now[1])), Image.Resampling.LANCZOS),
                  (now[0], now[1]))
    pw, ph = page_box[2] - page_box[0], page_box[3] - page_box[1]
    sheet = page((pw, ph), lines, writing)
    shift = int((1 - q) * (frame.size[0] - page_box[0]))
    out.paste(sheet, (page_box[0] + shift, page_box[1]))
    return out


def moved(point, card, q, frame_size, page_bottom=None):
    """Where a point of the card is once the slide has moved over (for the mascot's hand)."""
    if point is None or q <= 0:
        return point
    x0, top, x1, bottom = card
    target, s = _fit(layout(frame_size, card, page_bottom)[0], (x1 - x0, bottom - top))
    sx = (target[2] - target[0]) / max(1, x1 - x0)
    sy = (target[3] - target[1]) / max(1, bottom - top)
    x = x0 + (point[0] - x0) * (1 + (sx - 1) * q) + (target[0] - x0) * q
    y = top + (point[1] - top) * (1 + (sy - 1) * q) + (target[1] - top) * q
    return x, y


def with_notebook(beats, times, frame_fn, card, page_bottom=None, still=False):
    """frame_fn with the notebook from the first calculation on (unchanged without one).
    times: [(sentence, start, end)] of the beats. Returns (frame_fn, q(t)): q tells how
    far the page has come in at t (0: not there)."""
    lines = calculations(beats)
    if not lines or not times:
        return frame_fn, (lambda t: 0.0)

    def key(text):
        return re.sub(r"\W+", " ", str(text).lower()).strip()
    by_text = {}
    for said, start, end in times:            # (pauses and quick steps can add timings: matched by text)
        by_text.setdefault(key(said), (start, end))
    timed = []
    for k, line in lines:
        when = by_text.get(key(beats[k].sentence)) or (times[k][1:3] if len(times) == len(beats) else None)
        if when:
            mine = [ln for kk, ln in lines if kk == k]          # several steps in one sentence: one after
            part = (when[1] - when[0]) / len(mine)               # the other while it is said
            start = when[0] + mine.index(line) * part
            timed.append((max(0.0, start), max(start + 0.4, start + part), line))
    if not timed:
        return frame_fn, (lambda t: 0.0)
    timed.sort()
    comes = max(NOT_BEFORE, timed[0][0] - SLIDE_IN - LEAD)

    def q_at(t):
        return 0.0 if t < comes else min(1.0, (t - comes) / SLIDE_IN) ** 0.5

    last = {}

    def frame(t):
        img = frame_fn(t)
        q = q_at(t)
        if q <= 0:
            return img
        written = [line for start, _, line in timed if start <= t] or [timed[0][2]]
        start, end, _ = timed[len(written) - 1] if any(s <= t for s, _, _ in timed) else (t + 1, t + 2, "")
        writing = 0.0 if t < start else min(1.0, (t - start) / max(0.4, min(WRITE_MOST, end - start)))
        key = (id(img), round(q, 3), len(written), round(writing * 60))
        if last.get("key") != key:            # a held picture and a still page: the same frame again
            last["key"], last["img"] = key, compose(img, card, written, writing, q, page_bottom, still)
        return last["img"]
    return frame, q_at
