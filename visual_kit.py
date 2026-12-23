"""Shared drawing kit for the course "explainers": step tables, cipher pictures,
timing diagrams and charts, as still pictures or animations.

A visual is a dict:
    title     the heading
    steps     how many steps the animation shows
    per_step  seconds per step in the animation
    draw      draw(d, theme, cur): everything when cur is None (the still picture and
              the end of the animation), otherwise steps 0..cur with step cur highlighted
              (cur = -1: nothing yet)
    result    one line that says what the picture shows (given back to the AI)
    details   optional, extra data for the AI (for example the rows of a table)
    step_texts  optional, what each step shows, in words (one per step; "" for a step
              where nothing worth saying happens). The videos narrate the figure from
              these, one step at a time (video_beats.scene_steps).

Every explainer kind registers itself with register(); the numbers it shows come from
the course's calculators, never from the AI.
"""
import contextlib
import math
import re
import threading
from pathlib import Path

from PIL import ImageChops, ImageDraw

import animation_tools as at
import device_icons
import diagram_tools
import looks
import recipes
import rich_text as rich

W, H = at.W, at.H

# The two colour sets every drawing uses (th["accent"], th is DARK...). canvas() fills
# them with the chosen look's colours (looks.PICTURE) before each picture or frame.
LIGHT = dict(looks.PICTURE["classic"]["light"])
DARK = dict(looks.PICTURE["classic"]["dark"])


def use_look(look=None):
    look = look or looks.current()
    LIGHT.clear()
    LIGHT.update(looks.picture_palette("light", look))
    DARK.clear()
    DARK.update(looks.picture_palette("dark", look))
    return look
MAX_ROWS = 14

# Bare pictures (for the videos): no title and no corner icon, and the empty margins cut
# off, because a video scene shows its own title and has little room for the picture.
class _PerThread:
    """One value for each thread, used like a one-item list (value[0]): the scenes of a
    video are drawn at the same time, and one scene's drawing state is not another's."""

    def __init__(self, default):
        self._local, self._default = threading.local(), default

    def __getitem__(self, index):
        return getattr(self._local, "value", self._default)

    def __setitem__(self, index, value):
        self._local.value = value


_BARE = _PerThread(False)


@contextlib.contextmanager
def bare():
    """Inside it, save_still draws bare pictures."""
    _BARE[0] = True
    try:
        yield
    finally:
        _BARE[0] = False


def content_box(img, light, pad=18):
    """The box of what is drawn on a picture (the parts that differ from the empty
    background), with a margin; the whole picture when nothing is drawn."""
    empty = looks.background(looks.current(), light).convert("RGB").resize(img.size)
    mask = ImageChops.difference(img.convert("RGB"), empty).convert("L").point(lambda v: 255 if v > 28 else 0)
    box = mask.getbbox()
    if not box:
        return (0, 0, img.width, img.height)
    x1, y1, x2, y2 = box
    return (max(0, x1 - pad), max(0, y1 - pad), min(img.width, x2 + pad), min(img.height, y2 + pad))


def _trim(img, light, pad=18):
    """The picture cut to what is drawn on it."""
    return img.crop(content_box(img, light, pad))


def bare_theme():
    """The colours of a bare animation frame: those of the still pictures (light or dark)."""
    return DARK if looks.still_theme() == "dark" else LIGHT


# ---------- drawing helpers ----------

def canvas(title, th):
    """A frame in the look chosen in Settings: its colours, background and title."""
    look = use_look()
    light = th is LIGHT
    img = looks.background(look, light).copy()
    d = ImageDraw.Draw(img)
    if not _BARE[0]:
        looks.title(d, title, look, light)
    return img, d


def box(d, x, y, w, h, th, fill=None, outline=None, width=2, radius=8):
    """A box in the look's style (flat, glossy, neon or candy)."""
    at.gloss_rect(d, [x, y, x + w, y + h], radius, fill or th["cell"], outline or th["line"], width,
                  light=th is LIGHT)


def center(d, x, y, text, size, th, color=None, bold=False):
    """Centred text; math such as 2^k * q is drawn as real math (see rich_text.py)."""
    if _TEXTS[0] is not None:
        _TEXTS[0].append(str(text))
    rich.draw(d, (x, y), text, size, color or th["text"], bold, "mm")


def left(d, x, y, text, size, th, color=None, bold=False):
    if _TEXTS[0] is not None:
        _TEXTS[0].append(str(text))
    rich.draw(d, (x, y), text, size, color or th["text"], bold, "lm")


def fit_line(d, x, y, text, th, size=30, color=None, bold=True, max_w=W - 160):
    """One centred line, made smaller until it fits."""
    while size > 14 and rich.width(d, text, size, bold) > max_w:
        size -= 1
    center(d, x, y, text, size, th, color, bold)


def visible(cur, j):
    return cur is None or j <= cur


def arrow(d, x1, y1, x2, y2, color, width=3, head=14):
    d.line([(x1, y1), (x2, y2)], fill=color, width=width)
    ang = math.atan2(y2 - y1, x2 - x1)
    for side in (-1, 1):
        a = ang + math.pi + side * 0.45
        d.line([(x2, y2), (x2 + head * math.cos(a), y2 + head * math.sin(a))], fill=color, width=width)


def cross(d, x, y, color, size=12, width=4):
    d.line([(x - size, y - size), (x + size, y + size)], fill=color, width=width)
    d.line([(x - size, y + size), (x + size, y - size)], fill=color, width=width)


# ---------- tables ----------

VIDEO_MIN_TEXT = 23   # table text in a video picture (px before the card scales it, about 0.8): 18 px or more


def _cell_width(d, cell, size, bold=False):
    return max(rich.width(d, line, size, bold) for line in str(cell).split("\n"))


def _two_lines(cell):
    """A long cell over two lines, broken at the " + " or the space nearest its middle."""
    s = str(cell)
    joiner = " + " if " + " in s else " "
    parts = s.split(joiner)
    if len(s) <= 8 or len(parts) < 2:
        return s
    k = min(range(1, len(parts)), key=lambda k: abs(len(joiner.join(parts[:k])) - len(joiner.join(parts[k:]))))
    return joiner.join(parts[:k]) + joiner.rstrip() + "\n" + joiner.join(parts[k:])


def _fit_table(d, columns, rows, max_w, row_h, lines=1):
    size = max(11, int(min(30, row_h * 0.52 if lines == 1 else row_h / 2.5)))   # many rows: small text, never none
    while True:
        pad = size * 0.8
        widths = [max([rich.width(d, h, size, True)] + [_cell_width(d, r[c] if c < len(r) else "", size)
                                                         for r in rows]) + 2 * pad
                  for c, h in enumerate(columns)]
        if sum(widths) <= max_w or size <= 11:
            return size, widths
        size -= 1


def draw_table(d, th, columns, rows, cur, marks, top, bottom, cell_marks=None, x_left=None, max_w=W - 140,
               fit_rows=None):
    """A table whose rows appear one by one. marks: {row: 'good'/'bad'/...} colours a
    whole row; cell_marks: {(row, col): colour key} colours one cell. The table is
    centred, unless x_left gives its left edge."""
    cell_marks = cell_marks or {}
    n = len(rows)
    row_h = min(54, (bottom - top) / (n + 1))
    size, widths = _fit_table(d, columns, fit_rows or rows, max_w, row_h)   # fit_rows: the same widths every frame
    if _BARE[0] and size < VIDEO_MIN_TEXT:       # in a video: long cells over two lines, not tiny text
        tall = (bottom - top) / (n + 1)          # all the height there is
        wide = [[_two_lines(c) for c in r] for r in (fit_rows or rows)]
        two_size, two_widths = _fit_table(d, columns, wide, max_w, tall, lines=2)
        if two_size > size:
            rows = [[_two_lines(c) for c in r] for r in rows]
            row_h, size, widths = tall, two_size, two_widths
    TABLE_SIZE[0] = size
    _ROW_BOXES[0] = {}
    x0 = (W - sum(widths)) / 2 if x_left is None else x_left
    d.rounded_rectangle([x0, top, x0 + sum(widths), top + row_h * (n + 1)], radius=10,
                        fill=th["cell"], outline=th["line"], width=2)
    at.gloss_rect(d, [x0, top, x0 + sum(widths), top + row_h], 10, th["head"], light=th is LIGHT)
    x = x0
    for c, head in enumerate(columns):
        center(d, x + widths[c] / 2, top + row_h / 2, head, size, th, th["accent"], True)
        x += widths[c]
    for i, row in enumerate(rows):
        y = top + (i + 1) * row_h
        d.line([(x0, y), (x0 + sum(widths), y)], fill=th["line"], width=1)
        if not visible(cur, i):
            continue
        _ROW_BOXES[0][i] = (x0, y, x0 + sum(widths), y + row_h)
        if cur == i:
            d.rectangle([x0 + 2, y + 1, x0 + sum(widths) - 2, y + row_h - 1], fill=th["mark"])
            _ROW_SEEN[0] = (x0, y, x0 + sum(widths), y + row_h)      # where the highlighted row is
        x = x0
        for c, cell in enumerate(row):
            key = cell_marks.get((i, c), marks.get(i))
            color = th.get(key, th["text"]) if key else th["text"]
            lines = str(cell).split("\n")
            for k, line in enumerate(lines):
                dy = (k - (len(lines) - 1) / 2) * size * 1.15
                center(d, x + widths[c] / 2, y + row_h / 2 + dy, line, size, th, color, key is not None)
            x += widths[c]
    return top + row_h * (n + 1)


_ROW_SEEN = _PerThread(None)   # the box of the row a table highlights in the frame being drawn
_ROW_BOXES = _PerThread(None)  # {row: box} of the rows the last table drew (in the frame being drawn)
HIGHLIGHT = (251, 146, 60)     # the videos' highlight orange (video_fx.ORANGE)


def row_box(i):
    """Where row i of the table just drawn is, or None (not drawn, or no table)."""
    return (_ROW_BOXES[0] or {}).get(i)


def outline(d, box, color=HIGHLIGHT, width=4, pad=3):
    """A highlight drawn by the figure itself around a part (a winning row, a fragment)."""
    x1, y1, x2, y2 = box
    d.rounded_rectangle([x1 - pad, y1 - pad, x2 + pad, y2 + pad], radius=6, outline=color, width=width)
_PARTS = _PerThread(None)      # while a figure is drawn for its anchors: {name: box} of the parts it marks
_TEXTS = _PerThread(None)      # while a figure is drawn for its words: the texts it writes


def part(name, box):
    """A drawing marks one of its parts ("input ports"), so a video can point at it."""
    if _PARTS[0] is not None:
        _PARTS[0][name] = tuple(float(v) for v in box)


def texts_of(visual):
    """Every text a figure writes, in all its steps (what a narration may talk about)."""
    from PIL import Image as _Image, ImageDraw as _Draw
    _TEXTS[0] = []
    try:
        for cur in [None, *range(int(visual.get("steps") or 0))]:
            visual["draw"](_Draw.Draw(_Image.new("RGB", (W, H))), DARK, cur)
        return list(dict.fromkeys(_TEXTS[0]))
    except Exception:
        return list(dict.fromkeys(_TEXTS[0] or []))
    finally:
        _TEXTS[0] = None


def parts_of(visual):
    """{name: box} of the parts a figure marks, from drawing it once (finished)."""
    from PIL import Image as _Image, ImageDraw as _Draw
    _PARTS[0] = {}
    try:
        img = _Image.new("RGB", (W, H))
        visual["draw"](_Draw.Draw(img), DARK, None)
        return dict(_PARTS[0])
    except Exception:
        return {}
    finally:
        _PARTS[0] = None
TABLE_SIZE = [0]     # the text size of the last table drawn (checks)


def short_rows(rows):
    """Very long tables: the first rows, a gap, and the last row."""
    if len(rows) <= MAX_ROWS:
        return rows
    return rows[:MAX_ROWS - 2] + [["..."] * len(rows[0])] + rows[-1:]


VIDEO_ROWS = 7     # rows of a table shown at once in a video (bare pictures)
STILL_ROWS = 12    # and in a still picture: longer tables scroll there too


def table_visual(title, columns, rows, result, note="", marks=None, per_step=1.4, cell_marks=None):
    """The common case: a note, a table that fills row by row, and the result."""
    marks = marks or {}

    def draw(d, th, cur):
        top = 135
        for k, line in enumerate(note.split("\n") if note else []):     # a note can have several lines
            fit_line(d, W / 2, 140 + 32 * k, line, th, 24, th["muted"], bold=False)
            top = 170 + 32 * k
        cells = cell_marks or {}
        limit = VIDEO_ROWS if _BARE[0] else STILL_ROWS
        if len(rows) > limit:
            # in a video: the newest rows only, so the text stays big; the table scrolls
            # down with the voice, and "..." stands for the rows above
            last = len(rows) - 1 if cur is None else max(cur, 0)
            start = max(0, min(last - (limit - 1), len(rows) - limit))
            if start:
                start += 1
                shown = [["..."] * len(columns)] + rows[start:start + limit - 1]
                off = start - 1
            else:
                shown, off = rows[:limit], 0
            now = None if cur is None else (cur - off if cur >= 0 else -1)
            keep = range(1 if off else 0, len(shown))           # not the "..." row
            row_marks = {k - off: v for k, v in marks.items() if k - off in keep}
            cells = {(r - off, c): v for (r, c), v in cells.items() if r - off in keep}
            bottom = draw_table(d, th, columns, shown, now, row_marks if cur is None else {}, top, 620,
                                cells if cur is None else {}, fit_rows=rows)
        else:
            bottom = draw_table(d, th, columns, rows, cur, marks if cur is None else {}, top, 620,
                                cell_marks if cur is None else {})
        if cur is None:
            fit_line(d, W / 2, min(bottom + 45, H - 40), result, th, 30, th["accent"])
    return dict(title=title, steps=len(rows), per_step=per_step, draw=draw, result=result, note=note,
                details={"columns": columns, "rows": rows[:MAX_ROWS]}, all_rows=rows,
                step_texts=[row_text(columns, r) for r in rows])


def row_text(columns, row):
    """A table row in words: "q = 1, r1 = 1970, r2 = 1066" (empty cells left out)."""
    parts = []
    for head, cell in zip(columns, row):
        cell, head = str(cell).strip(), str(head).strip()
        if not cell or cell == "...":
            continue
        cell = re.sub(r"\binf\b|∞", "infinity", cell)    # said aloud as a word, not "inf"
        parts.append(f"{head} = {cell}" if head and head != "#" else cell)
    return ", ".join(parts)


# ---------- charts ----------

def chart_axes(d, th, box_xy, x_max, y_max, x_label, y_label, x_ticks=None, y_ticks=None):
    """Axes inside box_xy = (x0, y0, x1, y1); returns a function (x, y) -> pixel."""
    x0, y0, x1, y1 = box_xy
    d.line([(x0, y1), (x1, y1)], fill=th["muted"], width=2)
    d.line([(x0, y0), (x0, y1)], fill=th["muted"], width=2)

    def px(x, y):
        return x0 + (x1 - x0) * x / x_max, y1 - (y1 - y0) * y / y_max

    for t in (x_ticks or []):
        x, _ = px(t, 0)
        d.line([(x, y1), (x, y1 + 6)], fill=th["muted"], width=2)
        center(d, x, y1 + 20, _num(t), 18, th, th["muted"])
    for t in (y_ticks or []):
        _, y = px(0, t)
        d.line([(x0 - 6, y), (x0, y)], fill=th["muted"], width=2)
        d.line([(x0, y), (x1, y)], fill=th["line"], width=1)
        d.text((x0 - 10, y), _num(t), font=at.font(18), fill=th["muted"], anchor="rm")
    center(d, (x0 + x1) / 2, y1 + 50, x_label, 20, th, th["muted"], True)
    d.text((x0, y0 - 18), y_label, font=at.font(20, True), fill=th["muted"], anchor="ls")
    return px


def _num(v):
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def nice_ticks(top, count=5):
    step = top / count
    mag = 10 ** math.floor(math.log10(step)) if step > 0 else 1
    step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= step), default=step)
    ticks, t = [], 0.0
    while t <= top + 1e-9:
        ticks.append(round(t, 10))
        t += step
    return ticks


# ---------- saving ----------

def _corner_icon(d, visual, theme):
    if visual.get("icon") and not _BARE[0]:
        device_icons.paste_icon(d, visual["icon"], W - 105, 72, 76, theme)


def draw_to(kind, inputs, path):
    """Draw a figure straight into a PNG file, without the chat's messages (course_guide.py)."""
    visual = build(kind, inputs)
    th = DARK if looks.still_theme() == "dark" else LIGHT
    img, d = canvas(visual["title"], th)
    _corner_icon(d, visual, "dark" if th is DARK else "light")
    visual["draw"](d, th, None)
    img.save(path)


def save_still(visual, name):
    th = DARK if looks.still_theme() == "dark" else LIGHT      # Cybercore pictures are dark
    img, d = canvas(visual["title"], th)
    _corner_icon(d, visual, "dark" if th is DARK else "light")
    _PARTS[0] = {}
    try:
        visual["draw"](d, th, None)
        marked = dict(_PARTS[0])
    finally:
        _PARTS[0] = None
    if _BARE[0]:
        cut = content_box(img, th is LIGHT)
        img = img.crop(cut)
        marked = {k: (b[0] - cut[0], b[1] - cut[1], b[2] - cut[0], b[3] - cut[1]) for k, b in marked.items()}
    Path("diagrams").mkdir(exist_ok=True)
    png = Path("diagrams") / f"{recipes.file_name('diagrams', diagram_tools._clean_name(name), '.png')}.png"
    img.save(png)
    diagram_tools._open_image(png)
    result = {"saved_to": str(png), "result": visual["result"],
              "message": "Picture drawn and shown to the student. Explain it step by step."}
    result.update(visual.get("details", {}))
    if marked:
        result["anchors"] = marked
    return result


def save_animation(visual, name):
    start, steps, per = 0.8, visual["steps"], visual["per_step"]

    rows = {}                                         # (bare?, step) -> box of the highlighted row
    drawn = {}                                        # (bare?, step) -> {name: box} of the parts drawn then

    def step_at(t):
        k = math.floor((t - start) / per)
        return None if k >= steps else max(k, -1)

    def frame(t):
        th = bare_theme() if _BARE[0] else DARK       # in a video card: the colours of the stills
        img, d = canvas(visual["title"], th)
        _corner_icon(d, visual, "dark" if th is DARK else "light")
        k = math.floor((t - start) / per)
        _ROW_SEEN[0] = None
        _PARTS[0] = {}
        try:
            visual["draw"](d, th, step_at(t))
            drawn[(bool(_BARE[0]), step_at(t))] = dict(_PARTS[0])
        finally:
            _PARTS[0] = None
        rows[(_BARE[0], k)] = _ROW_SEEN[0]
        return img

    def part_at(name):
        """A part's box at time t: None while it is not drawn yet (a pointer waits for it)."""
        def box(t):
            key = (bool(_BARE[0]), step_at(t))
            if key not in drawn:
                frame(t)
            return drawn.get(key, {}).get(name)
        return box

    def row_at(t):
        """The row highlighted at time t (it follows the steps), or None (no table, or no
        row highlighted now): then nothing is pointed at."""
        k = math.floor((t - start) / per)
        if not 0 <= k < steps:
            return None
        if (_BARE[0], k) not in rows:
            frame(t)
        return rows.get((_BARE[0], k))
    # one time more than there are steps: when the finished figure (with its result) appears
    result = at._finish(name, frame, start + steps * per + 2.5, [start + k * per for k in range(steps + 1)],
                        {"picture": (40, 110, W - 40, H - 30), "row": row_at,
                         **{name: part_at(name) for name in parts_of(visual)}})
    if "error" not in result:
        result["result"] = visual["result"]
    return result


# ---------- the registry of explainer kinds ----------

KINDS = {}   # name -> {"course", "about", "inputs", "make", "icon"}


def register(name, course, about, inputs, make, icon=None):
    """make(inputs: list[str]) -> visual. inputs explains what to give (and that an
    empty list uses the slides' example). icon: the device_icons icon shown in the
    corner of the picture."""
    KINDS[name] = {"course": course, "about": about, "inputs": inputs, "make": make, "icon": icon}


def build(kind, inputs):
    key = str(kind).strip().lower().replace(" ", "_").replace("-", "_")
    entry = KINDS.get(key)
    if entry is None:
        raise ValueError(f"unknown kind '{kind}'. Kinds: " + ", ".join(KINDS))
    clean = [str(x).strip() for x in (inputs or []) if str(x).strip()]
    visual = entry["make"](clean)
    visual.setdefault("icon", entry["icon"])
    import teaching
    return teaching.apply(key, visual)     # what a beginner must hear first, and steps said with their meaning


def kinds_text(course=None):
    lines = []
    for name, e in KINDS.items():
        if course and e["course"] != course:
            continue
        lines.append(f"- '{name}': {e['about']} inputs: {e['inputs']}")
    return "\n".join(lines)
