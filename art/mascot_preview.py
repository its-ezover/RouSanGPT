"""Preview pictures for the mascot: a sheet of every face and pose, a sample video
frame where the mascot points at a TCP header field, and a short talking GIF.
Run after mascot_art.py:  python mascot_preview.py [mascot folder]"""
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FOLDER = Path(sys.argv[1] if len(sys.argv) > 1 else "assets/mascot")
INFO = json.loads((FOLDER / "mascot.json").read_text(encoding="utf-8"))
_cache = {}


def layer(name):
    if name not in _cache:
        _cache[name] = Image.open(FOLDER / f"{name}.png").convert("RGBA")
    return _cache[name]


def compose(mood="calm", mouth="closed", arm="arm_rest", blink=False, fx=None,
            talking=False, look=(0, 0)):
    """Stack the layers into one 600 x 600 picture."""
    m = INFO["moods"][mood]
    img = Image.new("RGBA", (INFO["canvas"],) * 2, (0, 0, 0, 0))
    if talking:
        img.alpha_composite(layer("fx_antenna_glow"))
    img.alpha_composite(layer(arm))
    img.alpha_composite(layer("body"))
    face = layer(INFO["blink"] if blink else m["face"])
    img.alpha_composite(face, dest=look)
    img.alpha_composite(layer(m["brows"]), dest=look)
    img.alpha_composite(layer(INFO["mouths"][mouth]))
    for name in (m["fx"] if fx is None else fx):
        img.alpha_composite(layer(name))
    return img


def font(size):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size)
    except OSError:
        return ImageFont.load_default()


def sheet(out):
    cells = [(m, dict(mood=m, mouth="half")) for m in INFO["moods"]]
    cells += [("blink", dict(blink=True)), ("mouth closed", dict(mouth="closed", fx=[])),
              ("mouth half", dict(mouth="half", fx=[])), ("mouth open", dict(mouth="open", fx=[])),
              ("point left", dict(arm="point_left", mouth="open")),
              ("point up-left", dict(arm="point_up_left", mouth="open", look=(-8, -6)))]
    cw, chh, cols = 300, 330, 6
    rows = (len(cells) + cols - 1) // cols
    img = Image.new("RGB", (cw * cols, chh * rows), "#eef2f7")
    d = ImageDraw.Draw(img)
    for i, (label, kw) in enumerate(cells):
        x, y = (i % cols) * cw, (i // cols) * chh
        pic = compose(**kw).resize((280, 280), Image.Resampling.LANCZOS)
        img.paste(pic, (x + 10, y + 6), pic)
        d.text((x + cw // 2, y + 305), label, font=font(22), fill="#1e3a5f", anchor="mm")
    img.save(out)


def demo_frame(out):
    """A 1280 x 720 video frame: TCP header with the mascot pointing at one field."""
    W, H = 1280, 720
    img = Image.new("RGBA", (W, H), (240, 247, 252, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill="#38bdf8")
    d.text((80, 60), "The TCP header", font=font(52), fill="#0f172a")
    rows = [[("Source port", 16), ("Destination port", 16)], [("Sequence number", 32)],
            [("Acknowledgment number", 32)], [("Hdr len", 4), ("Unused", 6), ("Flags", 6),
                                              ("Receive window", 16)]]
    x0, y0, rw, rh = 90, 170, 760, 92
    target = None
    for r, row in enumerate(rows):
        x = x0
        for name, bits in row:
            w = rw * bits / 32
            fill = "#fff7d6" if name == "Sequence number" else "white"
            d.rectangle([x, y0 + r * rh, x + w, y0 + (r + 1) * rh], fill=fill, outline="#1e3a5f", width=3)
            d.text((x + w / 2, y0 + r * rh + rh / 2), name, font=font(24 if w > 120 else 15),
                   fill="#0f172a", anchor="mm")
            if name == "Sequence number":
                target = (x + w, y0 + r * rh + rh / 2)
            x += w
    # the mascot, bottom-right, pointing up-left at the field
    size = 260
    scale = size / INFO["canvas"]
    mx, my = W - size - 10, H - size - 4
    m = compose(mood="calm", mouth="open", arm="point_up_left", look=(-8, -6), talking=True)
    img.alpha_composite(m.resize((size, size), Image.Resampling.LANCZOS), (mx, my))
    tip = INFO["anchors"]["hand_tip"]["point_up_left"]
    hand = (mx + tip[0] * scale, my + tip[1] * scale)
    # arrow from the finger tip to the field
    start, end = (hand[0] - 10, hand[1] - 10), (target[0] + 22, target[1] + 6)
    d.line([start, end], fill="#1e3a5f", width=16)
    d.line([start, end], fill="#fb923c", width=9)
    import math
    ang = math.atan2(end[1] - start[1], end[0] - start[0])
    head = [end, (end[0] - 34 * math.cos(ang - 0.45), end[1] - 34 * math.sin(ang - 0.45)),
            (end[0] - 34 * math.cos(ang + 0.45), end[1] - 34 * math.sin(ang + 0.45))]
    cx = sum(x for x, _ in head) / 3
    cy = sum(y for _, y in head) / 3
    d.polygon([(cx + (x - cx) * 1.3, cy + (y - cy) * 1.3) for x, y in head], fill="#1e3a5f")
    d.polygon(head, fill="#fb923c")
    # caption of what the teacher is saying
    d.rounded_rectangle([90, 600, 900, 668], radius=14, fill=(15, 23, 42, 220))
    d.text((495, 634), "“Now look here, at the sequence number.”", font=font(26),
           fill="white", anchor="mm")
    img.convert("RGB").save(out)


def talking_gif(out):
    """About 4 seconds at 12 fps: talks, blinks, then points."""
    random.seed(3)
    frames = []
    for i in range(48):
        mouth = random.choice(["closed", "half", "open", "half"]) if i % 12 < 9 else "closed"
        arm = "point_up_left" if i >= 30 else "arm_rest"
        mood = "surprised" if 24 <= i < 30 else "happy" if i < 10 else "calm"
        pic = compose(mood=mood, mouth=mouth, arm=arm, blink=(i in (16, 17)),
                      talking=mouth != "closed", look=(-8, -6) if arm != "arm_rest" else (0, 0))
        bob = -4 if (i // 3) % 2 and mouth != "closed" else 0
        frame = Image.new("RGBA", (320, 320), (238, 242, 247, 255))
        small = pic.resize((300, 300), Image.Resampling.LANCZOS)
        frame.alpha_composite(small, (10, 14 + bob))
        frames.append(frame.convert("P", palette=Image.Palette.ADAPTIVE))
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=83, loop=0)


if __name__ == "__main__":
    sheet(FOLDER / "preview_sheet.png")
    demo_frame(FOLDER / "preview_video_frame.png")
    talking_gif(FOLDER / "preview_talking.gif")
    print("Previews saved in", FOLDER)
