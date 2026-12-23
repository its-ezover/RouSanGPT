"""Looks at the drawings in a real browser: every animation of the course guide, every live lesson,
the home screen, practice and the "Try it yourself" machines.

    pip install playwright && playwright install chromium
    python tests/check_pictures.py [--shots FOLDER] [topic ...]

A picture is wrong when an action names a thing that is not there, when a word is too small, cut or
on top of another one, or when nothing moves for a long time in a live lesson. ROUSANGPT_CHROME: the
browser to use instead of Playwright's own. Exit code 0 means that everything is fine.
"""
import base64
import contextlib
import io
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ROUSANGPT_DATA_DIR", tempfile.mkdtemp(prefix="rousan-pictures-"))

from playwright.sync_api import sync_playwright  # noqa: E402

import guide_films  # noqa: E402
import lesson_player  # noqa: E402

PLAYER = ["looks", "mascot", "acting", "engine", "stages/network", "stages/timeline", "stages/packet", "stages/wire", "stages/board", "stages/table", "stages/terminal", "stages/hello", "chapter"]
SMALL, STILL = 19.9, 9.0            # letters on a picture of 1920 x 1080; seconds without any movement
problems = []

LOOK_AT = """([name, data, look, dark, lesson, STILL, SMALL]) => {
  const film = new Film(data, lookOf(look, dark)), say = film.problems.concat(film.forgot), cv = document.createElement('canvas'); cv.width = 1920; cv.height = 1080; const g = cv.getContext('2d');
  const opts = lesson ? {} : { mascot: false, big: 1.25, title: film.scenes.length > 1 };
  film.scenes.forEach((s, k) => s.beats.forEach((b, i) => {
    const at = 'scene ' + (k + 1) + ', sentence ' + (i + 1) + ': ', log = []; g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; film.draw(g, s.start + b.end + (lesson && i + 1 < s.beats.length ? Math.min(.45, s.beats[i + 1].start - b.end - .05) : -.04), Object.assign({ log: log }, opts));
    log.filter(x => x.text.trim()).forEach((x, a, log) => {
      if (x.size < SMALL) say.push(at + 'too small (' + x.size.toFixed(0) + '): ' + x.text); if (x.max && x.wide > x.max * 1.02) say.push(at + 'too wide: ' + x.text); if (x.box[0] < 6 || x.box[0] + x.box[2] > 1914) say.push(at + 'cut: ' + x.text);
      log.slice(a + 1).forEach(y => { const w = Math.min(x.box[0] + x.box[2], y.box[0] + y.box[2]) - Math.max(x.box[0], y.box[0]), h = Math.min(x.box[1] + x.box[3], y.box[1] + y.box[3]) - Math.max(x.box[1], y.box[1]); if (w > 10 && h > 8) say.push(at + 'on top of each other: "' + x.text + '" and "' + y.text + '"'); });
    });
  }));
  if (lesson) {                                             // how long does nothing move? (without the captions and the mascot)
    const c2 = document.createElement('canvas'); c2.width = 480; c2.height = 270; const h = c2.getContext('2d', { willReadFrequently: true }); let last = '', since = 0;
    const asks = film.scenes.flatMap(s => s.beats.filter(b => b.question).map(b => [s.start + b.start, s.start + b.end + 1]));        // a question is read, then the lesson waits for the student
    for (let t = 0; t < film.length; t += .5) {
      if (asks.some(a => t >= a[0] && t <= a[1])) { since = t; continue; }
      h.setTransform(.25, 0, 0, .25, 0, 0); h.globalAlpha = 1; film.draw(h, t, { captions: false, mascot: !!film.scenes[film.sceneAt(t)].stage.mascot }); const d = h.getImageData(0, 0, 480, 270).data; let sum = 0; for (let i = 0; i < d.length; i += 28) sum = (sum * 31 + d[i] + d[i + 1] * 3) % 1000000007;
      const now = String(sum); if (now !== last) { if (t - since > STILL) { const m = film.beatAt(since + 2); say.push('nothing moves from ' + since.toFixed(0) + ' to ' + t.toFixed(0) + ' s: ' + film.scenes[m[0]].title + ', "' + film.scenes[m[0]].beats[m[1]].say.slice(0, 60) + '"'); } last = now; since = t; }
    }
  }
  return [...new Set(say)];
}"""


def check(what, ok, got=""):
    print(("ok    " if ok else "FAIL  ") + what + ("" if ok else f"\n        {got}"), flush=True)
    if not ok:
        problems.append(what)


def drawings(browser, only):
    page = browser.new_page(viewport={"width": 1000, "height": 700})
    page.set_content("<body></body>")
    font = base64.b64encode((ROOT / "web" / "fonts" / "Inter.woff2").read_bytes()).decode()      # the app's own letters: every computer measures the same
    page.add_style_tag(content=f"@font-face {{ font-family: Inter; src: url(data:font/woff2;base64,{font}) format('woff2'); font-weight: 100 900 }}")
    page.evaluate("Promise.all([400, 500, 600, 700, 800, 900].map(w => document.fonts.load(w + ' 40px Inter')))")
    for name in PLAYER:
        page.add_script_tag(path=str(ROOT / "web" / "player" / f"{name}.js"))
    films = {f"{t}/{k}": (guide_films.of(t, int(k)), False) for t, x in guide_films.written().items() for k in x}
    import video_tools
    films.update({f"exchange {n}": (guide_films.exchange(n), False) for n in video_tools.SEQUENCES})
    films.update({f"lesson {t}": (lesson_player.ready(t), True) for t in lesson_player.every()})
    for look, dark in (("minimal", False), ("cybercore", True)):
        bad, n = [], 0
        for name, (data, lesson) in films.items():
            if only and not any(name.split("/")[0].endswith(o) for o in only):
                continue
            n += 1
            bad += [f"{name}: {p}" for p in page.evaluate(LOOK_AT, [name, data, look, dark, lesson, STILL, SMALL])]
        check(f"{n} drawings in the {look} look", not bad, "\n        ".join(bad[:int(os.environ.get("MOST", 25))]))
    page.close()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def the_page(browser, base, shots):
    page = browser.new_page(viewport={"width": 1300, "height": 860})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/", wait_until="networkidle")

    def shot(name):
        if shots:
            page.screenshot(path=str(shots / f"{name}.png"))

    def press(text):
        page.locator(".lab button", has_text=text).first.click()

    done = "n => document.querySelectorAll('.lab-missions li.ok').length >= n"
    page.evaluate("newChat()")
    page.wait_for_selector(".home .do")
    check("home: six ways to begin", page.locator(".home .do").count() == 6)
    page.wait_for_selector(".home .card2")
    shot("home")
    page.focus("#input")
    page.evaluate("openPractice('nat')")
    page.wait_for_selector(".pr-choice, .pr-type")
    check("practice: the page behind it cannot be reached", page.evaluate("!!document.querySelector('main').closest('[inert]')"))
    if page.locator(".pr-choice").count():
        page.keyboard.press("1")
        check("practice: key 1 chooses the first answer", page.locator(".pr-choice.right, .pr-choice.wrong").count() == 1 and page.evaluate("document.getElementById('input').value") == "")
    shot("practice")
    page.keyboard.press("Escape")
    check("practice: Esc closes it, and the keyboard is back in the chat", page.locator(".pr").count() == 0 and page.evaluate("document.activeElement.id") == "input")

    page.evaluate("Guide.show('go_back_n')")
    page.wait_for_selector(".gd-film canvas")
    check("guide: a topic has its buttons", all(page.locator(".gd-acts button", has_text=t).count() for t in ("Play the lesson", "Practise", "Try it yourself", "Ask the tutor", "Listen")))
    first = page.evaluate("(() => { const f = document.querySelector('.gd-film'); return f.querySelector('input').value; })()")
    page.locator(".gd-film .bar button").nth(1).click()
    page.wait_for_timeout(900)
    check("guide: an animation plays", page.evaluate("document.querySelector('.gd-film input').value") != first)
    shot("guide")

    # the machines: each mission is done by really doing it
    page.evaluate("openLab('go_back_n')")
    press("Fast")
    press("Lose a packet")
    press("Start")
    page.wait_for_function(done, arg=1, timeout=30000)
    check("lab windows: a lost packet in Go-Back-N finishes the first mission", "go out again" in page.inner_text(".lab-say") or "again" in page.inner_text(".lab-missions li.ok"))
    shot("lab-windows")
    press("Selective repeat")
    press("Lose a packet")
    press("Start")
    page.wait_for_function(done, arg=2, timeout=30000)
    press("Go-Back-N")
    press("Lose an ACK")
    press("Start")
    page.wait_for_function(done, arg=3, timeout=30000)
    check("lab windows: all three missions", page.locator(".lab-missions li.all").count() == 1)
    page.keyboard.press("Escape")

    page.evaluate("openLab('cwnd')")
    for _ in range(5):
        press("All ACKs come")
    press("3 duplicate ACKs")
    press("TCP Tahoe")
    press("3 duplicate ACKs")
    for _ in range(3):
        now = page.evaluate("""() => { const p = document.querySelector('.lab-say').textContent; const m = p.match(/(\\d+)\\D*$/); return +m[1]; }""")
        page.fill(".lab-field input", str(now * 2 if now < 4 else now + 1))
        press("All ACKs come")
    check("lab cwnd: growing, losing with both versions", page.locator(".lab-missions li.ok").count() >= 2, page.inner_text(".lab-missions"))
    page.keyboard.press("Escape")

    page.evaluate("openLab('routes')")
    for x in "xyvwz":
        page.locator(".lab-choice button", has_text=x).first.click()
    check("lab routes: the graph of the course is finished", page.locator(".lab-missions li.ok").count() == 1)
    page.locator(".lab-choice button", has_text="x").first.click()
    check("lab routes: the last question", page.locator(".lab-missions li.ok").count() == 2, page.inner_text(".lab-say"))
    shot("lab-routes")
    page.keyboard.press("Escape")

    page.evaluate("openLab('subnet')")
    page.locator(".lab-slider input").first.fill("25")
    page.locator(".lab-field input").nth(0).fill("192.168.1.10")
    page.locator(".lab-field input").nth(1).fill("192.168.1.200")
    check("lab subnet: two of the missions with /25", page.locator(".lab-missions li.ok").count() == 2, page.inner_text(".lab-missions"))
    page.keyboard.press("Escape")

    page.evaluate("openLab('cipher')")
    for k in range(26):
        page.locator(".lab-slider input").first.fill(str(k))
        if page.locator(".lab-missions li.ok").count():
            break
    check("lab cipher: trying every key breaks the message", page.locator(".lab-missions li.ok").count() == 1 and k >= 3)
    page.keyboard.press("Escape")

    page.evaluate("openLab('rsa')")
    page.locator(".lab-row", has_text="e").last.locator("button", has_text="5").first.click()
    check("lab rsa: e = 5 does not fit to phi(n) = 40, and it says why", "divisible by 5" in page.inner_text(".lab-say"), page.inner_text(".lab-say"))
    press("Attack it")
    check("lab rsa: the attack finds the primes of a small n", "5" in page.inner_text(".lab-say") and page.locator(".lab-missions li.ok").count() == 2, page.inner_text(".lab-say"))
    page.keyboard.press("Escape")

    page.evaluate("openLab('delay')")
    page.locator(".lab-slider input").nth(2).fill("5")
    page.locator(".lab-slider input").nth(1).fill("4")
    check("lab delay: a long, fast link", page.locator(".lab-missions li.ok").count() == 1, page.inner_text(".lab-say"))
    page.keyboard.press("Escape")
    check("the page made no mistakes", not errors, errors[:4])
    page.close()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    shots = None
    if "--shots" in sys.argv:
        shots = Path(args.pop(0) if args else "shots")
        shots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("ROUSANGPT_CHROME") or None, args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        with contextlib.redirect_stdout(io.StringIO()):
            guide_films.written()
        drawings(browser, args)
        if not args:
            data, port = tempfile.mkdtemp(prefix="rousan-page-"), free_port()
            app = subprocess.Popen([sys.executable, str(HERE / "serve_for_test.py"), data, str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                base = f"http://127.0.0.1:{port}"
                for _ in range(90):
                    try:
                        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(base, timeout=2)
                        break
                    except OSError:
                        time.sleep(1)
                the_page(browser, base, shots)
            finally:
                app.terminate()
        browser.close()
    print(f"\n{len(problems)} failed" if problems else "\nall good")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
