"""The two pictures of the README, drawn by the app's own code: docs/pictures/lesson.jpg (four lessons
in four looks) and docs/pictures/mascot.png (Packo in the five looks).

    python art/readme_pictures.py        (needs Playwright; ROUSANGPT_CHROME = the path of a Chrome)
"""
import base64
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import lesson_player  # noqa: E402

SHOWN = (("go_back_n", 3, "minimal", False, .6), ("tls_handshake", 1, "cybercore", True, .8),
         ("nat", 1, "aero", False, .5), ("rsa", 5, "y2k", False, .8))        # topic, scene, look, dark, how far into the scene
LOOKS = (("minimal", "Minimal", "wave", "happy"), ("classic", "Classic", "read", "calm"), ("aero", "Frutiger Aero", "juggle", "glad"),
         ("cybercore", "Cybercore", "ohno", "worried"), ("y2k", "Y2K", "cheer", "happy"))                                   # look, name, what it does, mood
SCRIPTS = ["looks", "mascot", "acting", "engine", *(f"stages/{s}" for s in ("network", "timeline", "packet", "wire", "board", "table", "terminal", "hello"))]

LESSONS = """async shown => {
  const c = document.createElement('canvas'), g = c.getContext('2d'); c.width = 1640; c.height = 924;
  await document.fonts.load('700 40px Inter');
  shown.forEach(([lesson, scene, look, dark, far], k) => {
    const one = document.createElement('canvas'), film = new Film(lesson, lookOf(look, dark)), s = film.scenes[scene]; one.width = 1920; one.height = 1080;
    film.draw(one.getContext('2d'), s.start + s.length * far, { captions: true });
    g.imageSmoothingQuality = 'high'; g.drawImage(one, (k % 2) * 822, Math.floor(k / 2) * 464, 818, 460);
  });
  return c.toDataURL('image/jpeg', .9);
}"""
PACKO = """looks => {
  const c = document.createElement('canvas'), g = c.getContext('2d'); c.width = 1640; c.height = 440;
  looks.forEach(([name, title, pose, mood], k) => {
    const look = lookOf(name, name === 'cybercore'), x = k * 328; g.save(); g.beginPath(); g.roundRect(x + 6, 6, 316, 428, 26); g.clip();
    const one = document.createElement('canvas'); one.width = 1920; one.height = 1080; drawBackground(one.getContext('2d'), look, 1); g.drawImage(one, 480, 0, 797, 1080, x + 6, 6, 316, 428);
    drawMascot(g, look, { x: x + 160, y: 358, size: 246, t: 1.2 + k, mood: mood, from: mood, mix: 1, gaze: [0, 0], acts: [[pose, .72, 1]], jump: pose === 'cheer' ? .5 : 0, party: pose === 'cheer' ? .62 : 0 });
    g.fillStyle = look.text; g.font = '700 25px ' + look.font; g.textAlign = 'center'; g.fillText(title, x + 164, 408); g.restore();
  });
  return c.toDataURL('image/png');
}"""


def main():
    from playwright.sync_api import sync_playwright
    out = ROOT / "docs" / "pictures"
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("ROUSANGPT_CHROME") or None)
        page = browser.new_page()
        page.goto("data:text/html,<body></body>")
        font = base64.b64encode((ROOT / "web" / "fonts" / "Inter.woff2").read_bytes()).decode()
        page.add_style_tag(content=f"@font-face{{font-family:Inter;src:url(data:font/woff2;base64,{font}) format('woff2');font-weight:100 900}}")
        for name in SCRIPTS:
            page.add_script_tag(path=str(ROOT / "web" / "player" / f"{name}.js"))
        shown = [[lesson_player.ready(t), scene, look, dark, far] for t, scene, look, dark, far in SHOWN]
        for name, script, value in (("lesson.jpg", LESSONS, shown), ("mascot.png", PACKO, [list(x) for x in LOOKS])):
            (out / name).write_bytes(base64.b64decode(page.evaluate(script, value).split(",")[1]))
            print(out / name)
        browser.close()


if __name__ == "__main__":
    main()
