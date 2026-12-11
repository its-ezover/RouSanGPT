"""The talking mascot in the videos (plan phase D).

The pictures are in assets/mascot/: 600 x 600 transparent PNGs, stacked arm -> body ->
face -> brows -> mouth -> effects, described by mascot.json (made by art/mascot_art.py,
a placeholder: replace the PNGs with your own drawing, same names and size).

For each scene the mascot is drawn on a small strip (STRIP x STRIP pixels, 12 pictures
a second) that FFmpeg lays over the bottom-right corner of the scene (overlay filter),
instead of redrawing whole frames:
- D1: the mouth follows the loudness of the narration (closed, half, open), the
  antenna glows and it bobs 4 px while talking, it blinks every 3 to 5 seconds, and
  its mood (calm, happy, thinking, surprised, nervous, proud) follows the beats.
  In the Light video quality it only blinks.
- D2: while a pointer is shown, the arm points (up-left or left), the eyes look at the
  target, and the arrow starts at the hand (hand_tip).
"""
import json
import random
import subprocess
from functools import lru_cache

import numpy as np
from PIL import Image

import binaries
import settings
from app_paths import CODE_DIR

FOLDER = CODE_DIR / "assets" / "mascot"
W, H = 1280, 720
STRIP = 260                       # the strip laid over the video
FPS = 12
BOB = 4


@lru_cache(maxsize=1)
def info():
    return json.loads((FOLDER / "mascot.json").read_text(encoding="utf-8"))


def available():
    """True when the mascot's pictures are there (the videos work without them)."""
    try:
        data = info()
        names = ["body", data["blink"], data["talking_extra"], *data["arms"], *data["mouths"].values()]
        for mood in data["moods"].values():
            names += [mood["face"], mood["brows"], *mood["fx"]]
        return all((FOLDER / f"{n}.png").is_file() for n in names)
    except (OSError, ValueError, KeyError):
        return False


def enabled():
    """Settings > Videos > Mascot (on by default), and its pictures are there."""
    return settings.mascot() and available()


def size():
    return int(info().get("video_height_px", 200))


def place():
    """Where the strip's top-left corner is in the video: bottom-right, the mascot's
    feet just above the bottom edge."""
    return W - STRIP + 6, H - STRIP


def _offset():
    """Where the 600 x 600 canvas (shrunk to size()) sits inside the strip."""
    return (STRIP - size()) // 2, STRIP - size() - 4


@lru_cache(maxsize=64)
def _layer(name):
    img = Image.open(FOLDER / f"{name}.png").convert("RGBA")
    return img.resize((size(), size()), Image.Resampling.LANCZOS)


@lru_cache(maxsize=512)
def picture(mood="calm", mouth="closed", arm="arm_rest", blink=False, talking=False, look=(0, 0), bob=0):
    """The mascot on its strip (RGBA, STRIP x STRIP)."""
    data = info()
    m = data["moods"].get(mood, data["moods"]["calm"])
    scale = size() / data["canvas"]
    shift = (int(round(look[0] * scale)), int(round(look[1] * scale)))
    canvas = Image.new("RGBA", (size(), size()), (0, 0, 0, 0))
    if talking:
        canvas.alpha_composite(_layer(data["talking_extra"]))
    canvas.alpha_composite(_layer(arm))
    canvas.alpha_composite(_layer("body"))
    canvas.alpha_composite(_layer(data["blink"] if blink else m["face"]), dest=(max(0, shift[0]), max(0, shift[1])),
                           source=(max(0, -shift[0]), max(0, -shift[1])))
    canvas.alpha_composite(_layer(m["brows"]), dest=(max(0, shift[0]), max(0, shift[1])),
                           source=(max(0, -shift[0]), max(0, -shift[1])))
    canvas.alpha_composite(_layer(data["mouths"][mouth]))
    for name in m["fx"]:
        canvas.alpha_composite(_layer(name))
    strip = Image.new("RGBA", (STRIP, STRIP), (0, 0, 0, 0))
    ox, oy = _offset()
    strip.alpha_composite(canvas, (ox, oy + bob))
    return strip


def hand_tip(arm, bob=0):
    """Where the pointing finger is, in video pixels (None for the resting arm)."""
    tip = info()["anchors"]["hand_tip"].get(arm)
    if not tip:
        return None
    scale = size() / info()["canvas"]
    x0, y0 = place()
    ox, oy = _offset()
    return x0 + ox + tip[0] * scale, y0 + oy + bob + tip[1] * scale


def arm_for(target):
    """point_left when the target is about level with the shoulder, else point_up_left."""
    sx, sy = info()["anchors"]["shoulder"]
    scale = size() / info()["canvas"]
    x0, y0 = place()
    ox, oy = _offset()
    shoulder = (x0 + ox + sx * scale, y0 + oy + sy * scale)
    dx, dy = target[0] - shoulder[0], target[1] - shoulder[1]
    return "point_left" if dx < 0 and abs(dy) < abs(dx) * 0.25 else "point_up_left"


def look_toward(target):
    """The eyes' shift (in 600-canvas pixels) toward a point in the video."""
    shift = int(info().get("look_shift_px", 8))
    x0, y0 = place()
    cx, cy = x0 + STRIP / 2, y0 + STRIP / 2
    dx, dy = target[0] - cx, target[1] - cy
    length = max(1.0, (dx * dx + dy * dy) ** 0.5)
    return int(round(shift * dx / length)), int(round(shift * dy / length))


def loudness(mp3, fps=FPS):
    """The loudness of the narration, 0 to 1, for every 1/fps second."""
    try:
        raw = subprocess.run([binaries.require_tool("ffmpeg"), "-v", "error", "-i", str(mp3), "-f", "s16le",
                              "-ac", "1", "-ar", "12000", "-"], capture_output=True, timeout=60,
                             **binaries.NO_WINDOW).stdout
    except (OSError, subprocess.TimeoutExpired, binaries.ToolMissing):
        return []
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    per = 12000 // fps
    if samples.size < per:
        return []
    frames = samples[: samples.size // per * per].reshape(-1, per)
    rms = np.sqrt((frames ** 2).mean(axis=1))
    top = float(np.percentile(rms, 95)) or 1.0
    return [min(1.0, float(v) / top) for v in rms]


def mouth_for(level):
    return "closed" if level < 0.12 else "half" if level < 0.45 else "open"


class Timeline:
    """What the mascot does during one scene, worked out once: its mouth (from the
    loudness of the narration), its blinks, its mood and where it points."""

    def __init__(self, duration, mp3, mood_at, pointing=None, seed=0, light=False):
        self.duration, self.mood_at, self.pointing = duration, mood_at, pointing
        self.count = max(1, int(round(duration * FPS)) + 1)
        levels = [] if light else loudness(mp3)            # Light: no lip flap, it only blinks
        self.mouths = [mouth_for(levels[n]) if n < len(levels) else "closed" for n in range(self.count)]
        rng = random.Random(seed)
        length = max(1, int(round(float(info().get("blink_length_seconds", 0.12)) * FPS)))
        low, high = info().get("blink_every_seconds", [3, 5])
        self.blinks, t = set(), rng.uniform(low, high)
        while t < duration:
            self.blinks.update(range(int(t * FPS), int(t * FPS) + length))
            t += rng.uniform(low, high)

    def bob(self, t):
        n = min(int(t * FPS), self.count - 1)
        return -BOB if self.mouths[n] != "closed" and (n // 3) % 2 == 1 else 0

    def state(self, t):
        n = min(int(t * FPS), self.count - 1)
        target = self.pointing(t) if self.pointing else None
        return (self.mood_at(t), self.mouths[n], arm_for(target) if target else "arm_rest", n in self.blinks,
                self.mouths[n] != "closed", look_toward(target) if target else (0, 0), self.bob(t))

    def hand(self, t, box=None):
        """Where an arrow starts at time t: the pointing hand (plan D2)."""
        target = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2) if box else (self.pointing(t) if self.pointing else None)
        return hand_tip(arm_for(target), self.bob(t)) if target else None

    def write(self, folder):
        """Draw the strip for every 1/12 s into folder/m00000.png... Returns the file
        pattern for FFmpeg (a name inside folder). A picture equal to the one before is
        copied, not drawn again."""
        folder.mkdir(parents=True, exist_ok=True)
        last = None
        for n in range(self.count):
            state = self.state(n / FPS)
            path = folder / f"m{n:05d}.png"
            if state == last:
                path.write_bytes((folder / f"m{n - 1:05d}.png").read_bytes())
            else:
                picture(*state).save(path, compress_level=1)
            last = state
        return "m%05d.png"
