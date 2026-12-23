"""Makes the mascot's pictures for the saved videos: Packo, the data packet of web/player/mascot.js,
in every look and pose. The app only loads the results, it never runs this. After a change in
web/player/mascot.js:

    pip install playwright && playwright install chromium
    python art/make_mascot.py [output folder, default: assets/mascot]

One sheet for each look (<look>.webp) and mascot.json, which says where each pose is. In a sheet the
poses follow each other row by row: mood, then arm, then mouth, then eyes open or closed.
"""
import base64
import io
import json
import math
import os
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
LOOKS = ["minimal", "classic", "aero", "cybercore", "y2k"]
MOODS = {"calm": "calm", "happy": "happy", "thinking": "thinking", "surprised": "surprised",
         "nervous": "worried", "proud": "proud"}                  # the videos' mood -> Packo's
ARMS = {"arm_rest": None, "point_left": math.pi, "point_up_left": math.radians(223)}     # the arm's direction
MOUTHS = {"closed": (0, 0, 0), "half": (.42, .25, 0), "open": (.95, .1, .12)}            # open, round, moment
STRIP, SIZE, FEET, COLUMNS = 260, 212, (144, 253), 12             # like mascot.STRIP; its height; where it stands

DRAW = """([look, strip, size, feet, columns, poses]) => {
  const L = lookOf(look, true), cv = document.createElement('canvas'); cv.width = strip * columns; cv.height = strip * Math.ceil(poses.length / columns);
  const c = cv.getContext('2d');
  poses.forEach(function (p, n) {
    c.save(); c.translate(strip * (n % columns), strip * Math.floor(n / columns)); c.beginPath(); c.rect(0, 0, strip, strip); c.clip();
    const s = { x: feet[0], y: feet[1], size: size, t: p.t, mood: p.mood, mouth: [p.open, p.round], talking: p.open > 0, blink: p.blink };
    if (p.angle !== null) { s.point = [feet[0] + 900 * Math.cos(p.angle), feet[1] - 66 * size / 200 + 900 * Math.sin(p.angle)]; s.gaze = [Math.cos(p.angle), Math.sin(p.angle)]; s.turn = Math.cos(p.angle) * .5; }
    drawMascot(c, L, s); c.restore();
  });
  return cv.toDataURL('image/png');
}"""


def main(folder):
    folder.mkdir(parents=True, exist_ok=True)
    poses = [{"mood": mood, "angle": angle, "open": o, "round": r, "t": t, "blink": blink}
             for mood in MOODS.values() for angle in ARMS.values() for o, r, t in MOUTHS.values() for blink in (0, 1)]
    sheets = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("ROUSANGPT_CHROME") or None)
        page = browser.new_page()
        page.set_content("<body></body>")
        for name in ("looks", "mascot"):
            page.add_script_tag(path=str(ROOT / "web" / "player" / f"{name}.js"))
        for look in LOOKS:
            data = page.evaluate(DRAW, [look, STRIP, SIZE, FEET, COLUMNS, poses]).split(",")[1]
            sheets[look] = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGBA")
        browser.close()

    def cells(sheet):
        return [sheet.crop((x, y, x + STRIP, y + STRIP)) for n in range(len(poses))
                for x, y in [(STRIP * (n % COLUMNS), STRIP * (n // COLUMNS))]]

    boxes = [cell.getchannel("A").point(lambda a: 255 if a > 3 else 0).getbbox() for s in sheets.values() for cell in cells(s)]
    left, top, right, bottom = min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)
    w, h = right - left, bottom - top
    for look, sheet in sheets.items():
        tight = Image.new("RGBA", (w * COLUMNS, h * math.ceil(len(poses) / COLUMNS)))
        for n, cell in enumerate(cells(sheet)):
            tight.paste(cell.crop((left, top, right, bottom)), (w * (n % COLUMNS), h * (n // COLUMNS)))
        tight.save(folder / f"{look}.webp", quality=72, alpha_quality=80, method=6)
        print(look, tight.size, f"{(folder / f'{look}.webp').stat().st_size // 1024} KB")
    k, shoulder = SIZE / 200, (-56, -66)
    tip = {arm: [round(FEET[0] + k * (shoulder[0] + 71 * math.cos(a))), round(FEET[1] + k * (shoulder[1] + 71 * math.sin(a)))]
           for arm, a in ARMS.items() if a is not None}
    (folder / "mascot.json").write_text(json.dumps({
        "note": "Made by art/make_mascot.py from web/player/mascot.js. Places are in pixels of the strip (260 x 260).",
        "strip": STRIP, "cell": [w, h], "at": [left, top], "columns": COLUMNS, "looks": LOOKS,
        "moods": list(MOODS), "arms": list(ARMS), "mouths": list(MOUTHS),
        "hand_tip": tip, "shoulder": [round(FEET[0] + k * shoulder[0]), round(FEET[1] + k * shoulder[1])],
        "blink_every_seconds": [3, 5], "blink_length_seconds": 0.12}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets" / "mascot")
