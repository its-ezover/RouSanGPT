"""Effects and pointers drawn on video frames (plan steps C3 and C4).

Everything here works on one finished frame (a 1280 x 720 picture) and a box: the
part of the picture to show, stress or point at. An effect lasts about EFFECT seconds,
then the frame holds still (still frames cost almost nothing to encode).

- reveal(): an item (a bullet) appears or leaves: fade, fly, wipe, grow, typewriter,
  draw. It is made from the picture before and after the item, so only the item moves.
- emphasis(): pulse, color, box, underline around a part.
- pointer(): arrow, laser dot, circle that draws itself, spotlight, magnifier, callout
  bubble, check or cross stamp.
- packet(): a packet icon moving along a curved path (motion path).
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import animation_tools

W, H = 1280, 720
EFFECT = 0.6               # seconds an effect moves
ARROW = 0.4                # seconds an arrow takes to fly to its target
FADE_OUT = 0.3

ORANGE = (251, 146, 60)
NAVY = (30, 58, 95)
RED = (239, 68, 68)
GREEN = (34, 197, 94)
YELLOW = (250, 204, 21)

LOOK_POINTER = {"minimal": "arrow", "classic": "arrow", "aero": "circle", "cybercore": "laser", "y2k": "spotlight"}


def ease(p):
    p = max(0.0, min(1.0, p))
    return 1 - (1 - p) ** 3


def _box(box, pad=0):
    x1, y1, x2, y2 = box
    return (max(0, int(min(x1, x2)) - pad), max(0, int(min(y1, y2)) - pad),
            min(W, int(math.ceil(max(x1, x2))) + pad), min(H, int(math.ceil(max(y1, y2))) + pad))


def _center(box):
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


# ---------- C3: an item appears or leaves ----------

def reveal(before, after, box, effect, p, leaving=False):
    """The frame while the item in `box` appears (p from 0 to 1): `before` is the picture
    without it, `after` with it. leaving=True plays it backwards (fade_out, fly_out)."""
    if leaving:
        p = 1 - p
    if p >= 1:
        return after
    if p <= 0:
        return before
    x1, y1, x2, y2 = _box(box, 4)
    if x2 - x1 < 2 or y2 - y1 < 2:
        return after
    b, a = before.crop((x1, y1, x2, y2)), after.crop((x1, y1, x2, y2))
    # the item's own pixels (with their soft edges): what differs between the two pictures
    mask = ImageChops.difference(b, a).convert("L").point(lambda v: 255 if v > 12 else v * 20)
    mask = mask.filter(ImageFilter.MaxFilter(3))
    w, h = a.size
    q = ease(p)
    part = b.copy()
    effect = effect.replace("_out", "_in") if leaving else effect
    if effect in ("wipe", "typewriter", "draw"):
        shown = math.floor(p * 24) / 24 if effect == "typewriter" else q
        left, _, right, _ = mask.getbbox() or (0, 0, w, h)       # the item itself, not its whole row
        edge = int(left + (right - left) * shown)
        cut = Image.new("L", (w, h), 0)
        ImageDraw.Draw(cut).rectangle([0, 0, edge, h], fill=255)
        part.paste(a, (0, 0), ImageChops.multiply(mask, cut))
        if effect == "draw":
            ImageDraw.Draw(part).line([(left, h - 3), (edge, h - 3)], fill=ORANGE, width=4)
    elif effect == "fly_in":
        dx = int((1 - q) * min(420, w)) * (1 if leaving else -1)
        part.paste(a, (dx, 0), mask.point(lambda v: int(v * min(1.0, p * 2))))
    elif effect == "grow":
        s = 0.3 + 0.7 * q
        sw, sh = max(1, int(w * s)), max(1, int(h * s))
        part.paste(a.resize((sw, sh)), (0, (h - sh) // 2), mask.resize((sw, sh)).point(lambda v: int(v * q)))
    else:                                                  # fade_in, and anything unknown
        part = Image.composite(a, b, mask.point(lambda v: int(v * q)))
    out = before.copy()
    out.paste(part, (x1, y1))
    return out


# ---------- C3: emphasis ----------

def _layer():
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return layer, ImageDraw.Draw(layer)


def _put(img, layer, alpha=1.0):
    if alpha < 1:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    out = img.convert("RGBA")
    out.alpha_composite(layer)
    return out.convert("RGB")


def _perimeter(box, q):
    """The points of the box outline, from its top-left corner, up to the fraction q."""
    x1, y1, x2, y2 = box
    corners = [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)]
    total = 2 * ((x2 - x1) + (y2 - y1))
    left, points = total * q, [corners[0]]
    for a, b in zip(corners, corners[1:]):
        length = math.dist(a, b)
        if left >= length:
            points.append(b)
            left -= length
        else:
            f = left / length if length else 0
            points.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
            break
    return points


def hug(box):
    """(padding, line width) of a box drawn around a part: 8 and 6 px around a big part;
    around a thin one (a header row of 24 px) the line sits just outside its edges, so
    it never covers half of the row above or below."""
    small = min(abs(box[2] - box[0]), abs(box[3] - box[1]))
    width = max(3, min(6, int(small * 0.12) + 1))
    return max(width // 2 + 1, min(8, int(small * 0.12))), width


def emphasis(img, effect, box, p, alpha=1.0):
    """Stress the part in box. p: seconds since it started / EFFECT (so 1 = done)."""
    pad, width = hug(box)
    x1, y1, x2, y2 = _box(box, pad)
    layer, d = _layer()
    q = ease(p)
    if effect == "pulse":
        if p >= 1:
            return img
        grow = 4 + 14 * math.sin(math.pi * p)
        d.rounded_rectangle([x1 - grow, y1 - grow, x2 + grow, y2 + grow], radius=14,
                            outline=ORANGE + (int(255 * (1 - p)),), width=6)
    elif effect == "color":
        d.rounded_rectangle([x1, y1, x2, y2], radius=10, fill=YELLOW + (int(80 * q),))
    elif effect == "box":
        points = _perimeter((x1, y1, x2, y2), q)
        if len(points) > 1:
            d.line(points, fill=ORANGE + (255,), width=width, joint="curve")
    elif effect == "underline":
        d.line([(x1, y2 + 2), (x1 + (x2 - x1) * q, y2 + 2)], fill=ORANGE + (255,), width=width)
    else:
        return img
    return _put(img, layer, alpha)


# ---------- C4: pointers ----------

def default_source(box):
    """Where an arrow comes from when there is no mascot: from below, away from the edge."""
    cx, cy = _center(box)
    x1, y1, x2, y2 = box
    if x2 - x1 > 3 * (y2 - y1):              # a wide, short part (a table row): from the side, crossing no text
        if x2 < W - 170:
            return x2 + 150, cy
        if x1 > 170:
            return x1 - 150, cy
    sx = cx + 230 if cx < W * 0.6 else cx - 230
    sy = cy + 170 if cy < H * 0.6 else cy - 170
    return max(40, min(W - 40, sx)), max(40, min(H - 40, sy))


def _edge_point(box, source, gap=10):
    """Where the line from source to the box's centre meets the box (plus a gap)."""
    x1, y1, x2, y2 = box[0] - gap, box[1] - gap, box[2] + gap, box[3] + gap
    cx, cy = _center(box)
    dx, dy = source[0] - cx, source[1] - cy
    if dx == 0 and dy == 0:
        return cx, cy
    ts = [t for t in ((x2 - cx) / dx if dx > 0 else (x1 - cx) / dx if dx < 0 else math.inf,
                      (y2 - cy) / dy if dy > 0 else (y1 - cy) / dy if dy < 0 else math.inf) if t > 0]
    t = min(ts + [1.0])
    x, y = cx + dx * t, cy + dy * t
    # the middle of the side it comes in by: an arrow never ends at a corner of a big box
    if abs(x - x1) < 1 or abs(x - x2) < 1:
        return x, cy
    if abs(y - y1) < 1 or abs(y - y2) < 1:
        return cx, y
    return x, y


def bullet_arrow(box):
    """(start, tip) of an arrow at a bullet: the tip at the middle of the right side of the
    WHOLE bullet (all its lines), coming in from the right; from above on the right when
    there is no room beside it."""
    x1, y1, x2, y2 = box
    cy = (y1 + y2) / 2
    tip = (x2 + 12, cy)
    if x2 + 170 <= W - 30:
        return (x2 + 160, cy), tip
    return (min(W - 40, x2 + 70), max(40, y1 - 120)), tip


def inside(inner, outer, pad=2):
    """Whether box inner lies within box outer."""
    return (outer[0] - pad <= inner[0] and outer[1] - pad <= inner[1] and inner[2] <= outer[2] + pad
            and inner[3] <= outer[3] + pad)


def arrow_or_circle(box, start, labels, tip=None):
    """"arrow" when the straight arrow from start to box crosses none of the other labels
    (their boxes), else "circle": a circle around the part crosses nothing out."""
    others = [b for b in labels if b and not inside(box, b) and not inside(b, box)]
    return "circle" if _crosses(start, tip or _edge_point(box, start), others) else "arrow"


def _crosses(start, end, boxes, pad=6):
    """Whether the straight line from start to end goes through one of the boxes."""
    for k in range(1, 40):
        x = start[0] + (end[0] - start[0]) * k / 40
        y = start[1] + (end[1] - start[1]) * k / 40
        if any(b[0] - pad <= x <= b[2] + pad and b[1] - pad <= y <= b[3] + pad for b in boxes):
            return True
    return False


def arrow_path(box, start, avoid=()):
    """The points of an arrow from start to box: straight, or, when that would cross
    other text (avoid: their boxes), up beside the text first and then in to the end of
    the box, so no words are crossed out."""
    end = _edge_point(box, start)
    others = [_box(b) for b in avoid if b and _box(b) != _box(box)]
    if not _crosses(start, end, others):
        return [start, end]
    cy = (box[1] + box[3]) / 2
    clear = max([box[2]] + [b[2] for b in others if b[1] < max(start[1], cy) and b[3] > min(start[1], cy)])
    bend = (min(W - 40, clear + 45), cy)
    return [start, bend, (box[2] + 12, cy)]


def _arrow(d, start, end, width=10, outline=NAVY, fill=ORANGE, alpha=255):
    ang = math.atan2(end[1] - start[1], end[0] - start[0])
    head = 30
    base = (end[0] - head * 0.8 * math.cos(ang), end[1] - head * 0.8 * math.sin(ang))
    tri = [end, (end[0] - head * math.cos(ang - 0.45), end[1] - head * math.sin(ang - 0.45)),
           (end[0] - head * math.cos(ang + 0.45), end[1] - head * math.sin(ang + 0.45))]
    d.line([start, base], fill=outline + (alpha,), width=width + 7)
    d.polygon([(end[0] + 4 * math.cos(ang), end[1] + 4 * math.sin(ang))] + tri[1:], fill=outline + (alpha,))
    d.line([start, base], fill=fill + (alpha,), width=width)
    d.polygon(tri, fill=fill + (alpha,))


SPOT_SHADE = 0.55         # how dark everything outside the spotlight gets (black, 55 %)
SPOT_PAD = 10


def spotlight(img, box, strength=1.0):
    """Everything OUTSIDE box darkened (black at SPOT_SHADE), with a sharp rounded hole
    over box: the part itself is shown exactly as it is (no white, no blur)."""
    x1, y1, x2, y2 = box
    shade = Image.new("L", (W, H), int(255 * SPOT_SHADE * max(0.0, min(1.0, strength))))
    hole = [max(0, x1 - SPOT_PAD), max(0, y1 - SPOT_PAD), min(W - 1, x2 + SPOT_PAD), min(H - 1, y2 + SPOT_PAD)]
    ImageDraw.Draw(shade).rounded_rectangle(hole, radius=14, fill=0)
    return Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img.convert("RGB"), shade)


def pointer(img, style, box, seconds, alpha=1.0, source=None, label="", light=False, avoid=(), tip=None):
    """Point at box. seconds: time since the pointer appeared. source: where an arrow
    starts (the mascot's hand, plan D2). light: the Light video quality (no magnifier).
    avoid: boxes of other text the arrow must not cross (it bends around them).
    tip: where a straight arrow ends (the middle of a bullet's right side), else the box's edge."""
    box = _box(box)
    cx, cy = _center(box)
    if style == "magnifier" and light:
        style = "circle"
    if style == "spotlight":
        return spotlight(img, box, alpha * ease(seconds / EFFECT))
    if style == "magnifier":
        r, zoom = 95, 1.7
        q = ease(seconds / EFFECT)
        src = img.crop((int(cx - r / zoom), int(cy - r / zoom), int(cx + r / zoom), int(cy + r / zoom)))
        lens = src.resize((2 * r, 2 * r), Image.Resampling.BICUBIC)
        mask = Image.new("L", (2 * r, 2 * r), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, 2 * r - 1, 2 * r - 1], fill=int(255 * alpha * q))
        out = img.copy()
        out.paste(lens, (int(cx - r), int(cy - r)), mask)
        layer, d = _layer()
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=NAVY + (255,), width=7)
        d.line([(cx + r * 0.7, cy + r * 0.7), (cx + r * 1.25, cy + r * 1.25)], fill=NAVY + (255,), width=14)
        return _put(out, layer, alpha * q)
    layer, d = _layer()
    a = int(255 * alpha)
    if style == "laser":
        x, y = cx + 4 * math.sin(seconds * 9), cy + 3 * math.cos(seconds * 7)
        for r, op in ((26, 40), (17, 80), (10, 255)):
            d.ellipse([x - r, y - r, x + r, y + r], fill=RED + (int(op * alpha),))
    elif style == "circle":
        q = ease(seconds / EFFECT)
        pad = 16
        d.arc([box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad], -90, -90 + 360 * q,
              fill=RED + (a,), width=7)
    elif style == "callout":
        q = ease(seconds / EFFECT)
        text = label or "here"
        f = animation_tools.font(24, True)
        tw = d.textlength(text, font=f)
        bx = max(10, min(W - tw - 50, cx - tw / 2 - 20))
        by = box[1] - 78 if box[1] > 110 else box[3] + 22
        tip_y = box[1] - 4 if by < box[1] else box[3] + 4
        bubble = [bx, by, bx + tw + 40, by + 52]
        d.rounded_rectangle(bubble, radius=16, fill=(255, 255, 255, int(a * q)), outline=NAVY + (int(a * q),),
                            width=4)
        base_y = bubble[3] if by < box[1] else bubble[1]
        d.polygon([(cx - 12, base_y), (cx + 12, base_y), (cx, tip_y)], fill=NAVY + (int(a * q),))
        d.text((bx + 20 + tw / 2, by + 26), text, font=f, fill=NAVY + (int(a * q),), anchor="mm")
    elif style in ("check", "cross"):
        q = ease(seconds / (EFFECT * 0.7))
        s = 34 * (0.4 + 0.6 * q) * (1 + 0.15 * math.sin(math.pi * min(1.0, seconds / EFFECT)))
        x, y = min(W - 50, box[2] + 10), max(50, box[1])
        color = GREEN if style == "check" else RED
        d.ellipse([x - s - 8, y - s - 8, x + s + 8, y + s + 8], fill=(255, 255, 255, a), outline=color + (a,), width=5)
        if style == "check":
            d.line([(x - s * 0.55, y), (x - s * 0.1, y + s * 0.45), (x + s * 0.6, y - s * 0.5)], fill=color + (a,),
                   width=9, joint="curve")
        else:
            d.line([(x - s * 0.5, y - s * 0.5), (x + s * 0.5, y + s * 0.5)], fill=color + (a,), width=9)
            d.line([(x - s * 0.5, y + s * 0.5), (x + s * 0.5, y - s * 0.5)], fill=color + (a,), width=9)
    else:                                                    # arrow, the default
        start = source or default_source(box)
        path = [start, tip] if tip else arrow_path(box, start, avoid)
        lengths = [math.dist(p, q) for p, q in zip(path, path[1:])]
        grown = ease(seconds / ARROW) * sum(lengths)          # the arrow grows along its path
        for k, (p, q) in enumerate(zip(path, path[1:])):
            part = min(1.0, grown / lengths[k]) if lengths[k] else 1.0
            tip = (p[0] + (q[0] - p[0]) * part, p[1] + (q[1] - p[1]) * part)
            last = k == len(lengths) - 1 or part < 1.0
            if last:
                if math.dist(p, tip) > 12:
                    _arrow(d, p, tip, alpha=a)
                break
            d.line([p, q], fill=NAVY + (a,), width=17)       # the bend: same line, no head
            d.line([p, q], fill=ORANGE + (a,), width=10)
            d.ellipse([q[0] - 8, q[1] - 8, q[0] + 8, q[1] + 8], fill=ORANGE + (a,))
            grown -= lengths[k]
    return _put(img, layer)


# ---------- C3: motion path ----------

def packet(img, start, end, p, label="pkt"):
    """A packet icon on a curved path from start to end (p from 0 to 1)."""
    if p <= 0 or p >= 1:
        return img
    q = ease(p)
    mid = ((start[0] + end[0]) / 2, min(start[1], end[1]) - 120)
    x = (1 - q) ** 2 * start[0] + 2 * (1 - q) * q * mid[0] + q * q * end[0]
    y = (1 - q) ** 2 * start[1] + 2 * (1 - q) * q * mid[1] + q * q * end[1]
    layer, d = _layer()
    d.rounded_rectangle([x - 34, y - 22, x + 34, y + 22], radius=8, fill=ORANGE + (255,), outline=NAVY + (255,),
                        width=4)
    d.line([(x - 30, y - 18), (x, y + 2), (x + 30, y - 18)], fill=NAVY + (255,), width=3)
    d.text((x, y + 12), label, font=animation_tools.font(14, True), fill=NAVY + (255,), anchor="mm")
    return _put(img, layer)
