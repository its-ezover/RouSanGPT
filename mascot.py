"""The talking mascot in the saved videos: Packo, a data packet that became a teacher. (The live
lessons draw it themselves, web/player/mascot.js; the same drawing made these pictures.)

assets/mascot/<look>.webp is one sheet for each look with every pose, mascot.json says where each
one is (both made by art/make_mascot.py).

For each scene the mascot is drawn on a small strip (STRIP x STRIP pixels, 12 pictures a second)
that FFmpeg lays over the bottom-right corner of the scene (overlay filter), instead of redrawing
whole frames:
- its mouth follows the loudness of the narration (closed, half, open), its header lights up and it
  bobs 4 px while talking, it blinks every 3 to 5 seconds, and its mood (calm, happy, thinking,
  surprised, nervous, proud) follows the beats. In the Light video quality it only blinks.
- while a pointer is shown, it looks and points there (up-left or left), and the arrow starts at its
  hand (hand_tip).
"""
import json
import random
import subprocess
from functools import lru_cache

import numpy as np
from PIL import Image

import binaries
import looks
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
        return all((FOLDER / f"{look}.webp").is_file() for look in info()["looks"])
    except (OSError, ValueError, KeyError):
        return False


def enabled():
    """Settings > Videos > Mascot (on by default), and its pictures are there."""
    return settings.mascot() and available()


def place():
    """Where the strip's top-left corner is in the video: bottom-right, the mascot's
    feet just above the bottom edge."""
    return W - STRIP + 6, H - STRIP


def _offset():
    """The corner of the strip that slides and pictures leave free (it only reaches out of it to point)."""
    return 30, 56


@lru_cache(maxsize=2)
def _sheet(look):
    data = info()
    return Image.open(FOLDER / f"{look if look in data['looks'] else data['looks'][0]}.webp").convert("RGBA")


@lru_cache(maxsize=512)
def _picture(look, mood, mouth, arm, blink, bob):
    data = info()
    (w, h), (x, y), moods, arms, mouths = data["cell"], data["at"], data["moods"], data["arms"], data["mouths"]
    n = ((moods.index(mood if mood in moods else moods[0]) * len(arms) + arms.index(arm)) * len(mouths)
         + mouths.index(mouth)) * 2 + int(blink)
    column, row = n % data["columns"], n // data["columns"]
    strip = Image.new("RGBA", (STRIP, STRIP), (0, 0, 0, 0))
    strip.paste(_sheet(look).crop((column * w, row * h, column * w + w, row * h + h)), (x, y + bob))
    return strip


def picture(mood="calm", mouth="closed", arm="arm_rest", blink=False, bob=0):
    """The mascot on its strip (RGBA, STRIP x STRIP), in the app's look."""
    return _picture(looks.current(), mood, mouth, arm, blink, bob)


def hand_tip(arm, bob=0):
    """Where the pointing finger is, in video pixels (None for the resting arm)."""
    tip = info()["hand_tip"].get(arm)
    if not tip:
        return None
    x0, y0 = place()
    return x0 + tip[0], y0 + bob + tip[1]


def arm_for(target):
    """point_left when the target is about level with the shoulder, else point_up_left."""
    (sx, sy), (x0, y0) = info()["shoulder"], place()
    dx, dy = target[0] - x0 - sx, target[1] - y0 - sy
    return "point_left" if dx < 0 and abs(dy) < abs(dx) * 0.25 else "point_up_left"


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
        return self.mood_at(t), self.mouths[n], arm_for(target) if target else "arm_rest", n in self.blinks, self.bob(t)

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
