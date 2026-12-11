"""RouSanGPT placeholder mascot: a little router-robot with a graduation cap.

Draws every part of the mascot as a separate transparent PNG (600 x 600), so the
video code can stack them: arm, body, face (eyes), brows, mouth, effects.
Run once:  python mascot_art.py  [output folder, default: assets/mascot]
Only Pillow is needed. The app itself just loads the PNGs (it never runs this).
Replace these PNGs with your own drawings later: keep the same names and size.
"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SIZE = 600          # final canvas size
S = 4               # draw 4x bigger, then shrink: smooth edges

# ---------- colors (change these for another look) ----------
OUT = (30, 58, 95, 255)          # navy outline
BODY = (234, 246, 251, 255)      # body white-blue
SHADE = (198, 224, 239, 255)     # darker body parts
VISOR = (18, 38, 64, 255)        # the dark screen face
GLOW = (56, 232, 255, 255)       # glowing eyes and mouth
GLOW_DARK = (14, 150, 220, 255)
LIGHT = (200, 250, 255, 255)     # brows and eye lids
PUPIL = (10, 28, 50, 255)
ACCENT = (56, 189, 248, 255)     # antenna lights, ear bolts
CAP = (31, 41, 55, 255)
CAP_EDGE = (75, 85, 99, 255)
GOLD = (250, 204, 21, 255)
LED = (74, 222, 128, 255)
PINK = (251, 113, 133, 255)
WHITE = (255, 255, 255, 255)
ORANGE = (251, 146, 60, 255)
SWEAT = (147, 210, 255, 255)

# where things are (in the 600 x 600 canvas)
EYE_L, EYE_R = (250, 335), (350, 335)
MOUTH = (300, 396)
SHOULDER = (162, 398)
POSES = {                          # left arm: shoulder -> hand, and the finger tip
    "arm_rest": ((156, 398), (124, 470), None),
    "point_left": ((162, 398), (70, 372), (30, 362)),
    "point_up_left": ((166, 392), (96, 270), (76, 234)),
}


# ---------- small drawing helpers (all coordinates in 600-space) ----------

def p(v):
    return int(round(v * S))


def new_layer():
    img = Image.new("RGBA", (SIZE * S, SIZE * S), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def box(x1, y1, x2, y2):
    return [p(x1), p(y1), p(x2), p(y2)]


def circle(d, cx, cy, r, fill, outline=None, width=0):
    d.ellipse(box(cx - r, cy - r, cx + r, cy + r), fill=fill, outline=outline, width=p(width))


def ellipse(d, cx, cy, w, h, fill, outline=None, width=0):
    d.ellipse(box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), fill=fill,
              outline=outline, width=p(width))


def capsule(d, a, b, width, color):
    """A thick line with round ends."""
    d.line([p(a[0]), p(a[1]), p(b[0]), p(b[1])], fill=color, width=p(width))
    circle(d, a[0], a[1], width / 2, color)
    circle(d, b[0], b[1], width / 2, color)


def outlined_capsule(d, a, b, width, fill, edge=6):
    capsule(d, a, b, width + 2 * edge, OUT)
    capsule(d, a, b, width, fill)


def arc_line(d, cx, cy, w, h, start, end, color, width):
    d.arc(box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), start, end, fill=color, width=p(width))


def star(d, cx, cy, r, color, inner=0.28):
    pts = []
    for i in range(8):
        rad = r if i % 2 == 0 else r * inner
        a = math.pi / 4 * i - math.pi / 2
        pts.append((p(cx + rad * math.cos(a)), p(cy + rad * math.sin(a))))
    d.polygon(pts, fill=color)


def finish(img):
    return img.resize((SIZE, SIZE), Image.Resampling.LANCZOS)


def font(size):
    for name in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf"):
        try:
            return ImageFont.truetype(name, p(size))
        except OSError:
            pass
    return ImageFont.load_default()


# ---------- body ----------

def draw_body():
    img, d = new_layer()
    # feet
    for x in (240, 360):
        ellipse(d, x, 552, 76, 46, SHADE, OUT, 6)
    # right arm (resting, behind the body)
    outlined_capsule(d, (444, 398), (476, 470), 34, BODY)
    circle(d, 478, 476, 22, BODY, OUT, 6)
    # antennas (behind the cap)
    for base, tip in (((214, 240), (176, 150)), ((386, 240), (424, 150))):
        capsule(d, base, tip, 16, OUT)
        capsule(d, base, tip, 6, SHADE)
        circle(d, tip[0], tip[1], 18, ACCENT, OUT, 6)
        circle(d, tip[0] - 6, tip[1] - 6, 5, WHITE)
    # the body: a rounded router box
    d.rounded_rectangle(box(160, 228, 440, 540), radius=p(72), fill=BODY, outline=OUT, width=p(8))
    # shine on the left side
    shine, sd = new_layer()
    sd.rounded_rectangle(box(176, 262, 194, 430), radius=p(9), fill=(255, 255, 255, 150))
    img.alpha_composite(shine)
    # base panel with network ports and their lights
    d.rounded_rectangle(box(184, 452, 416, 524), radius=p(26), fill=SHADE, outline=OUT, width=p(5))
    start = 300 - (4 * 34 + 3 * 14) / 2
    for i in range(4):
        x = start + i * 48
        d.rounded_rectangle(box(x, 482, x + 34, 510), radius=p(5), fill=OUT)
        d.rectangle(box(x + 9, 478, x + 25, 484), fill=OUT)
        circle(d, x + 17, 468, 5, LED if i % 2 == 0 else GOLD)
    # ear bolts
    for x in (160, 440):
        circle(d, x, 330, 17, ACCENT, OUT, 6)
    # the screen face
    d.rounded_rectangle(box(188, 262, 412, 430), radius=p(44), fill=VISOR, outline=OUT, width=p(6))
    gloss, gd = new_layer()
    gd.rounded_rectangle(box(206, 274, 300, 284), radius=p(5), fill=(255, 255, 255, 45))
    img.alpha_composite(gloss)
    # graduation cap
    d.rounded_rectangle(box(232, 196, 368, 246), radius=p(14), fill=CAP, outline=CAP_EDGE, width=p(4))
    board = [(165, 200), (300, 160), (435, 200), (300, 240)]
    d.polygon([(p(x), p(y)) for x, y in board], fill=CAP, outline=CAP_EDGE, width=p(4))
    d.line([p(200), p(200), p(300), p(170), p(400), p(200)], fill=CAP_EDGE, width=p(2))
    # tassel
    d.line([p(300), p(199), p(436), p(202), p(454), p(246)], fill=GOLD, width=p(6), joint="curve")
    d.polygon([(p(444), p(242)), (p(464), p(242)), (p(470), p(280)), (p(438), p(280))],
              fill=GOLD, outline=OUT, width=p(3))
    circle(d, 300, 199, 9, GOLD)
    return finish(img)


def draw_arm(name):
    shoulder, hand, tip = POSES[name]
    img, d = new_layer()
    outlined_capsule(d, shoulder, hand, 34, BODY)
    if tip:   # a pointing finger
        outlined_capsule(d, hand, tip, 12, BODY, edge=5)
    circle(d, hand[0], hand[1], 22, BODY, OUT, 6)
    return finish(img)


# ---------- eyes (face_*), brows, blink ----------

def anime_eye(d, cx, cy, w=52, h=66, look=(0, 0), pupil=1.0, star_shine=False):
    ellipse(d, cx, cy, w + 8, h + 8, (56, 232, 255, 70))           # soft glow
    ellipse(d, cx, cy, w, h, GLOW)
    ellipse(d, cx + look[0], cy + 8 + look[1], w * 0.78, h * 0.62, GLOW_DARK)
    ellipse(d, cx + look[0], cy + 6 + look[1], w * 0.42 * pupil, h * 0.44 * pupil, PUPIL)
    arc_line(d, cx, cy, w + 4, h + 4, 200, 340, LIGHT, 6)            # top lid
    if star_shine:
        star(d, cx - w * 0.16 + look[0], cy - h * 0.16 + look[1], 15, WHITE)
        star(d, cx + w * 0.2 + look[0], cy + h * 0.22 + look[1], 7, WHITE)
    else:
        circle(d, cx - w * 0.18 + look[0], cy - h * 0.18 + look[1], 10, WHITE)
        circle(d, cx + w * 0.18 + look[0], cy + h * 0.2 + look[1], 5, WHITE)


def draw_face(mood):
    img, d = new_layer()
    if mood == "calm":
        for c in (EYE_L, EYE_R):
            anime_eye(d, *c)
    elif mood == "happy":                       # ^ ^ eyes
        for cx, cy in (EYE_L, EYE_R):
            arc_line(d, cx, cy + 12, 56, 52, 200, 340, GLOW, 10)
    elif mood == "thinking":                    # looking up, one eye squinting
        anime_eye(d, *EYE_L, look=(4, -8))
        cx, cy = EYE_R
        ellipse(d, cx, cy + 6, 54, 30, GLOW)
        ellipse(d, cx + 4, cy + 4, 22, 20, PUPIL)
        circle(d, cx - 6, cy, 5, WHITE)
        d.line([p(cx - 30), p(cy - 6), p(cx + 30), p(cy - 10)], fill=LIGHT, width=p(6))
    elif mood == "surprised":                   # big eyes, tiny pupils
        for c in (EYE_L, EYE_R):
            anime_eye(d, *c, w=60, h=76, pupil=0.45)
    elif mood == "nervous":                     # smaller eyes looking away
        for c in (EYE_L, EYE_R):
            anime_eye(d, *c, w=46, h=58, look=(-6, 4))
    elif mood == "proud":                       # sparkly star eyes
        for c in (EYE_L, EYE_R):
            anime_eye(d, *c, star_shine=True)
    return finish(img)


BROWS = {   # (left start, left end, right start, right end)
    "calm": ((226, 292), (272, 288), (328, 288), (374, 292)),
    "happy": ((226, 284), (272, 278), (328, 278), (374, 284)),
    "thinking": ((228, 292), (272, 292), (326, 280), (374, 268)),
    "surprised": ((226, 276), (272, 268), (328, 268), (374, 276)),
    "nervous": ((226, 298), (270, 284), (330, 284), (374, 298)),
    "proud": ((226, 282), (272, 290), (328, 290), (374, 282)),
}


def draw_brows(mood):
    img, d = new_layer()
    l1, l2, r1, r2 = BROWS[mood]
    capsule(d, l1, l2, 7, LIGHT)
    capsule(d, r1, r2, 7, LIGHT)
    return finish(img)


def draw_eyes_closed():
    img, d = new_layer()
    for cx, cy in (EYE_L, EYE_R):
        arc_line(d, cx, cy - 4, 52, 30, 20, 160, GLOW, 9)
    return finish(img)


# ---------- mouths ----------

def draw_mouth(kind):
    img, d = new_layer()
    cx, cy = MOUTH
    if kind == "closed":
        arc_line(d, cx, cy - 10, 52, 28, 20, 160, GLOW, 8)
    elif kind == "half":
        d.chord(box(cx - 24, cy - 16, cx + 24, cy + 16), 0, 180, fill=GLOW)
        d.chord(box(cx - 16, cy - 8, cx + 16, cy + 8), 0, 180, fill=PUPIL)
        d.chord(box(cx - 9, cy + 1, cx + 9, cy + 9), 180, 360, fill=PINK)
    else:   # open
        ellipse(d, cx, cy + 2, 54, 44, GLOW)
        ellipse(d, cx, cy + 3, 40, 32, PUPIL)
        d.chord(box(cx - 15, cy + 2, cx + 15, cy + 24), 180, 360, fill=PINK)
    return finish(img)


# ---------- effects ----------

def draw_fx(kind):
    img, d = new_layer()
    if kind == "sparkles":
        for cx, cy, r in ((476, 300, 30), (520, 240, 18), (110, 180, 22), (90, 270, 13)):
            star(d, cx, cy, r + 4, OUT)
            star(d, cx, cy, r, GOLD)
    elif kind in ("exclaim", "question"):
        text, color, x = ("!", ORANGE, 95) if kind == "exclaim" else ("?", ACCENT, 480)
        d.text((p(x), p(105)), text, font=font(120), fill=color, anchor="mm",
               stroke_width=p(6), stroke_fill=OUT)
    elif kind == "sweat":
        cx, cy = 458, 262
        d.polygon([(p(cx), p(cy - 34)), (p(cx - 17), p(cy)), (p(cx + 17), p(cy))], fill=OUT)
        circle(d, cx, cy + 4, 21, OUT)
        d.polygon([(p(cx), p(cy - 28)), (p(cx - 13), p(cy)), (p(cx + 13), p(cy))], fill=SWEAT)
        circle(d, cx, cy + 4, 16, SWEAT)
        circle(d, cx - 5, cy + 2, 4, WHITE)
    elif kind == "blush":
        for cx in (238, 362):
            ellipse(d, cx, 374, 42, 14, (251, 113, 133, 170))
        img = img.filter(ImageFilter.GaussianBlur(p(2)))
        d = ImageDraw.Draw(img)
        for cx in (238, 362):
            for k in (-10, 0, 10):
                capsule(d, (cx + k - 2, 370), (cx + k + 3, 378), 3, (255, 200, 210, 220))
    elif kind == "shock":                        # anime surprise lines
        for a in (200, 215, 230, 310, 325, 340):
            r = math.radians(a)
            a1 = (300 + 250 * math.cos(r), 330 + 250 * math.sin(r))
            a2 = (300 + 292 * math.cos(r), 330 + 292 * math.sin(r))
            capsule(d, a1, a2, 8, OUT)
    elif kind == "antenna_glow":
        for cx, cy in ((176, 150), (424, 150)):
            circle(d, cx, cy, 36, (56, 189, 248, 140))
        img = img.filter(ImageFilter.GaussianBlur(p(8)))
    return finish(img)


MOODS = ["calm", "happy", "thinking", "surprised", "nervous", "proud"]
FX = ["sparkles", "exclaim", "question", "sweat", "blush", "shock", "antenna_glow"]
MOOD_FX = {"calm": [], "happy": ["fx_sparkles"], "thinking": ["fx_question"],
           "surprised": ["fx_exclaim", "fx_shock"], "nervous": ["fx_sweat"],
           "proud": ["fx_sparkles", "fx_blush"]}


def info():
    return {
        "canvas": SIZE,
        "note": "Placeholder mascot. Replace the PNGs with your own drawings (same names, same size).",
        "layer_order": ["arm", "body", "face", "brows", "mouth", "fx"],
        "arms": list(POSES),
        "moods": {m: {"face": f"face_{m}", "brows": f"brows_{m}", "fx": MOOD_FX[m]} for m in MOODS},
        "blink": "eyes_closed",
        "mouths": {"closed": "mouth_closed", "half": "mouth_half", "open": "mouth_open"},
        "talking_extra": "fx_antenna_glow",
        "anchors": {
            "mouth": list(MOUTH),
            "eyes_center": [300, 335],
            "hand_tip": {name: list(tip) for name, (_, _, tip) in POSES.items() if tip},
            "shoulder": list(SHOULDER),
        },
        "look_shift_px": 8,
        "video_height_px": 200,
        "fps": 12,
        "blink_every_seconds": [3, 5],
        "blink_length_seconds": 0.12,
    }


def build(out_dir="assets/mascot"):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    draw_body().save(out / "body.png")
    for name in POSES:
        draw_arm(name).save(out / f"{name}.png")
    for mood in MOODS:
        draw_face(mood).save(out / f"face_{mood}.png")
        draw_brows(mood).save(out / f"brows_{mood}.png")
    draw_eyes_closed().save(out / "eyes_closed.png")
    for kind in ("closed", "half", "open"):
        draw_mouth(kind).save(out / f"mouth_{kind}.png")
    for kind in FX:
        draw_fx(kind).save(out / f"fx_{kind}.png")
    (out / "mascot.json").write_text(json.dumps(info(), indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    folder = build(sys.argv[1] if len(sys.argv) > 1 else "assets/mascot")
    print("Mascot drawn in", folder)
