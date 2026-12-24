"""The whole phone app, played through like a student does it: in a page of phone size, with the files and packages of the phone
(pretend_phone.py). Google, Microsoft's voice and Android's sound converter are played by this file.

    pip install -r android/requirements.txt "pypdfium2==5.16.0" playwright && python -m playwright install chromium
    python android/tests/test_phone.py [--shots folder]

Python 3.12, because the fixed numpy has no ready package for a newer one on a computer. ROUSANGPT_CHROME: another browser.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pretend_phone  # noqa: E402

SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]).resolve() if "--shots" in sys.argv else None
WORK = Path(tempfile.mkdtemp(prefix="rousangpt-phone-test-"))
FFMPEG = shutil.which("ffmpeg")
problems, asked, spoken = [], [], []


def check(what, ok, found=""):
    print(("PASS  " if ok else "FAIL  ") + what + ("" if ok else f"   {str(found)[:600]}"), flush=True)
    if not ok:
        problems.append(what)


# ---------- a fake Gemini ----------
DOT = 'graph lan { rankdir=LR; PC1 -- Switch; PC2 -- Switch; Switch -- R1; R1 -- Internet; }'


def reply_to(body):
    """The pieces of the next answer."""
    last = body["contents"][-1]["parts"]
    words = " ".join(p.get("text", "") for p in last)
    if any("inlineData" in p and p["inlineData"]["mime_type"] == "audio/wav" for p in last):
        return [{"text": "What is a router?"}]
    if any("functionResponse" in p for p in last):
        return [{"text": "Here is your network. "}, {"text": "The **switch** connects the PCs."}]
    if "Student message: Draw my network" in words:
        return [{"functionCall": {"name": "draw_topology", "args": {"dot_code": DOT, "name": "my_lan"}}}]
    if "maxOutputTokens" in body.get("generationConfig", {}):
        return [{"text": "OK"}]
    return [{"text": "A router "}, {"text": "sends packets on. 192.168.1.0/24 is a network."}]


class Google(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.say({"models": []})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        asked.append(body)
        pieces = [{"candidates": [{"content": {"role": "model", "parts": [p]}, "finishReason": "STOP"}]} for p in reply_to(body)]
        if "stream" in self.path:
            self.say("".join(f"data: {json.dumps(p)}\r\n\r\n" for p in pieces).encode(), "text/event-stream")
        else:
            self.say({"candidates": [{"content": {"role": "model", "parts": [p for x in pieces for p in x["candidates"][0]["content"]["parts"]]}, "finishReason": "STOP"}]})

    def say(self, what, kind="application/json"):
        data = what if isinstance(what, bytes) else json.dumps(what).encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


google = ThreadingHTTPServer(("127.0.0.1", 0), Google)
threading.Thread(target=google.serve_forever, daemon=True).start()
os.environ["GOOGLE_GEMINI_BASE_URL"] = f"http://127.0.0.1:{google.server_port}"

address, password, folder = pretend_phone.begin(WORK / "phone")
import agent  # noqa: E402
import binaries  # noqa: E402
import lesson_player  # noqa: E402
import phone_start  # noqa: E402
import tts  # noqa: E402
import tutor_rules  # noqa: E402

check("start: the app runs from the collected files", str(folder) in agent.__file__ and binaries.PHONE and not any(map(binaries.find_tool, ("ffmpeg", "dot", "soffice", "ollama"))), agent.__file__)
check("start: Google's and pydantic's real libraries are not needed", all("app/python" in sys.modules[m].__file__.replace("\\", "/") for m in ("pydantic", "google.genai", "fastapi")))
names = {f.__name__ for f in agent.BASE_TOOLS}
check("tutor: no tools for video files, but all the others", not names & {"create_video", "make_video_from_plan"} and len(names) > 55, len(names))
check("tutor: his rules fit the phone", "create_video" not in tutor_rules.PROMPT and "no video files" in tutor_rules.PROMPT)

# ---------- sound ----------
import numpy as np  # noqa: E402

tone = (np.sin(np.arange(48000 * 2) * 2 * np.pi * 440 / 48000) * .5).astype(np.float32)
low = phone_start.resampled(tone, 48000, 16000)
peak = np.abs(np.fft.rfft(low[1000:17000])).argmax()
check("sound: another rate keeps its length and its tone", abs(len(low) - 32000) < 2 and abs(peak - 440) <= 1 and .45 < np.abs(low[1000:-1000]).max() < .55, (len(low), peak))
high = (np.sin(np.arange(48000) * 2 * np.pi * 15000 / 48000)).astype(np.float32)
check("sound: a tone that is too high for the new rate does not come back as noise", np.abs(phone_start.resampled(high, 48000, 16000)[500:-500]).max() < .02)
binaries.write_sound(tone, 24000, WORK / "x.m4a")
back = binaries.read_sound(WORK / "x.m4a", 24000)
check("sound: written and read again", abs(len(back) - len(tone)) < 3000 and .4 < np.abs(back[2000:-2000]).max() < .6, (len(back), len(tone)))
(WORK / "no.mp3").write_bytes(b"not a sound")
try:
    binaries.wav_bytes(WORK / "no.mp3")
    check("sound: a broken file is told, not a crash", False)
except RuntimeError as e:
    check("sound: a broken file is told, not a crash", "could not be read" in str(e), e)


def voice(text, out_path, voices, rate="+0%", words=None, **more):
    """Microsoft's voice: a tone, a third of a second for every word."""
    said, seconds = text.split(), .3 * len(text.split()) + .3
    spoken.append(text)
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=f=300:d={seconds}", str(out_path)], check=True)
    if words is not None:
        words[:] = [(w, .3 * i, .3 * i + .28) for i, w in enumerate(said)]
    return voices[0]


tts.synthesize = voice

# ---------- files of a student ----------
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from pptx import Presentation  # noqa: E402

with PdfPages(WORK / "Chapter 9 Zebra.pdf") as pdf:
    for text in ("The zebra protocol", "Zebra packets carry 77 stripes"):
        fig = plt.figure(figsize=(10, 5.6))
        fig.text(.1, .5, text, fontsize=30)
        pdf.savefig(fig)
        plt.close(fig)
deck = Presentation()
slide = deck.slides.add_slide(deck.slide_layouts[1])
slide.shapes.title.text, slide.placeholders[1].text = "Giraffe routing", "A giraffe router has 9 ports"
deck.save(WORK / "Chapter 8 Giraffe.pptx")
(WORK / "old.ppt").write_bytes(b"\xd0\xcf\x11\xe0 old")

# ---------- the page ----------
from playwright.sync_api import sync_playwright  # noqa: E402

errors = []
with sync_playwright() as p:
    where = {"executable_path": os.environ["ROUSANGPT_CHROME"]} if os.environ.get("ROUSANGPT_CHROME") else {}
    browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required"], **where)
    phone = {"viewport": {"width": 412, "height": 860}, "device_scale_factor": 2, "has_touch": True, "is_mobile": True}
    stranger = browser.new_context(**phone).new_page()
    check("password: another app on the phone gets nothing", stranger.goto(address).status == 403 and stranger.goto(address + "api/chats").status == 403)
    context = browser.new_context(**phone)
    context.add_cookies([{"name": "rousangpt", "value": password, "url": address}])
    page = context.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_init_script("window.told = []; window.AndroidApp = { look: function (c, d) { told.push(['look', c, d]); }, awake: function (on) { told.push(['awake', on]); } };")
    page.goto(address)

    def shot(name):
        if SHOTS:
            SHOTS.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(SHOTS / f"phone-{name}.png"))

    def closes():
        """The back button."""
        return page.evaluate("phoneBack()")

    def answer():
        """The newest answer in the chat."""
        return page.query_selector_all(".bot:not(.sticker-turn)")[-1].inner_text()

    page.wait_for_selector(".setup")
    page.wait_for_timeout(700)
    shot("welcome")
    check("welcome: it talks about a phone", "only on this phone" in page.inner_text(".setup"), page.inner_text(".setup"))
    check("colours: the window gets the colour of the page", page.evaluate("told[0][0] === 'look' && /^#[0-9a-f]{6}$/.test(told[0][1])"), page.evaluate("told"))
    page.fill(".setup input", "AIza" + "x" * 35)
    page.click("text=Test and save")
    page.wait_for_selector(".setup", state="detached", timeout=15000)
    check("key: tested with Google and saved", json.loads((folder / "files/data/settings.json").read_text())["gemini_api_key"].startswith("AIza"))
    if page.is_visible("#modal"):
        closes()

    # a question with a drawing
    page.fill("#input", "Draw my network: two PCs, a switch, a router")
    page.click("#send")
    page.wait_for_selector(".bot a.pic img", timeout=30000)
    page.wait_for_function("document.querySelector('.bot a.pic img').naturalWidth > 200")
    page.wait_for_function("!busy")
    shot("chat")
    check("chat: the answer, and a drawing without Graphviz", "The switch connects the PCs" in answer(), answer())
    sent = [t["name"] for t in asked[-1]["tools"][0]["functionDeclarations"]]
    check("chat: Google gets the app's tools", "subnet_info" in sent and "create_video" not in sent, sent)
    page.click(".bot a.pic")
    page.wait_for_selector("#lightbox")
    check("back: closes the large picture", closes() and page.query_selector("#lightbox") is None)

    # the microphone
    page.click("#mic")
    page.wait_for_timeout(1500)
    page.click("#mic")
    page.wait_for_function("input.value.length > 3", timeout=20000)
    heard = next(p["inlineData"] for p in asked[-1]["contents"][-1]["parts"] if "inlineData" in p)
    check("microphone: the recording becomes a WAV that Google can hear", page.input_value("#input") == "What is a router?" and heard["mime_type"] == "audio/wav"
          and base64.urlsafe_b64decode(heard["data"])[:4] == b"RIFF" and len(heard["data"]) > 40000, (page.input_value("#input"), len(heard["data"])))
    page.click("#send")
    page.wait_for_function("[...document.querySelectorAll('.bot .foot')].length >= 2 && !busy", timeout=30000)
    check("chat: a second question", "router" in answer(), answer())
    page.click(".bot:not(.sticker-turn) .foot >> nth=-1 >> text=Listen")
    page.wait_for_function("currentAudio && currentAudio.currentTime > .2", timeout=15000)
    check("listen: the answer is read aloud", any("router" in s for s in spoken), spoken)
    page.evaluate("stopAudio()")

    # the student's own slides
    page.evaluate("openMaterials()")
    page.wait_for_selector(".drop")
    check("materials: 'Choose files', nothing about dropping", "Drop" not in page.inner_text(".drop"))
    page.set_input_files("input[type=file]", [str(WORK / "Chapter 9 Zebra.pdf"), str(WORK / "Chapter 8 Giraffe.pptx"), str(WORK / "old.ppt")])
    page.wait_for_function("uploads.length === 3 && uploads.every(u => u.state === 'done' || u.state === 'failed')", timeout=60000)
    said = page.inner_text(".uploads")
    shot("materials")
    cut = page.evaluate("[...document.querySelectorAll('.uploads .state')].filter(e => e.scrollWidth > e.clientWidth + 1 || e.getBoundingClientRect().right > e.closest('.uploads').getBoundingClientRect().right + 1).map(e => e.textContent)")
    check("materials: every message can be read to its end", not cut, cut)
    check("materials: a PDF and a PowerPoint are read, an old .ppt is explained", "save it as .pptx" in said and "2 pieces" in said and "1 piece " in said, said)
    found = agent.find_material("zebra stripes")
    check("materials: the tutor finds what stands in them", any("77 stripes" in d for _, d, _ in found), found[:2])
    picture = page.evaluate("fetch('/api/material-page?number=2&file=' + encodeURIComponent('Chapter 9 Zebra.pdf')).then(r => r.blob()).then(b => [b.type, b.size])")
    check("materials: a page of the PDF as a picture", picture[0] == "image/png" and picture[1] > 3000, picture)
    check("back: closes a panel", closes() and not page.is_visible("#modal"))

    # settings
    page.evaluate("openSettings()")
    page.wait_for_selector("#mbody .card")
    page.wait_for_timeout(500)
    cards = [c.inner_text() for c in page.query_selector_all("#mbody > .card > b")]
    shot("settings")
    check("settings: nothing that only a computer can do", "Look" in cards and not {"Videos", "LM Studio", "Local model (Ollama)"} & set(cards), cards)
    check("settings: the AIs that a phone can ask", page.eval_on_selector_all("#backend option", "o => o.filter(x => !x.hidden).map(x => x.value)") == ["auto", "gemini", "groq"])
    closes()

    # the guide and the lessons
    page.click("#toggleSide")
    check("back: closes the sidebar", closes() and not page.evaluate("sideEl.classList.contains('open')"))
    page.evaluate("Guide.show('rsa')")
    page.wait_for_selector(".gd-topic")
    page.evaluate("playLesson('rsa')")
    page.wait_for_function("lessonNow && !lessonNow.closed")
    page.evaluate("lessonNow.play()")
    page.wait_for_function("lessonNow.sounds.some(s => s.currentTime > 2)", timeout=20000)
    page.evaluate("lessonNow.seek(60)")
    page.wait_for_function("lessonNow.sounds.some(s => s.currentTime > 61)", timeout=20000)
    shot("lesson")
    check("lesson: its recording comes out of the app's package and plays, also from the middle", (folder / "cache/recordings/rsa.ogg").is_file())
    check("lesson: no MP4 button, and the screen stays on", page.evaluate("lessonNow.save.hidden && told.some(t => t[0] === 'awake' && t[1] === true)"), page.evaluate("told"))
    page.evaluate("Object.defineProperty(document, 'hidden', { configurable: true, value: true }); document.dispatchEvent(new Event('visibilitychange'))")
    check("lesson: it waits when the student goes to another app", page.evaluate("!lessonNow.playing && told[told.length - 1][1] === false"))
    page.evaluate("delete document.hidden")
    check("back: closes the lesson, then the topic, then the guide", closes() and page.evaluate("lessonNow.closed") and closes() and page.wait_for_function("Guide.open && !Guide.now")
          and closes() and page.wait_for_function("!Guide.open"))
    page.wait_for_timeout(400)
    check("back: with nothing open, the app goes to the background", closes() is False)

    # a lesson without a recording: the online voice, saved as AAC
    first = next(t for t in ("nat", "dhcp", "routing_to_another_subnet") if not lesson_player.ready(t)["voice"])
    page.evaluate(f"playLesson('{first}')")
    page.wait_for_function("lessonNow && !lessonNow.closed && lessonNow.lesson.voice", timeout=90000)
    page.evaluate("lessonNow.play()")
    page.wait_for_function("lessonNow.sounds.some(s => s.currentTime > 1)", timeout=20000)
    made = lesson_player._voice(lesson_player.load(first))
    check("lesson: a missing voice is made on the phone, and plays", made["file"].endswith(".m4a") and lesson_player.voice_file(made["file"]).stat().st_size > 20000, made["file"])
    page.evaluate("lessonNow.close()")

    # "make a video"
    page.evaluate("newChat()")
    page.wait_for_timeout(300)
    page.fill("#input", "Make a detailed video about NAT")
    page.click("#send")
    page.wait_for_selector(".bot .lesson-card", timeout=20000)
    check("chat: 'make a video' opens the lesson, without words about MP4", "MP4" not in answer() and "detailed" not in answer(), answer())

    # nothing is wider than the screen
    wide = []
    for name, go in {"chat": "newChat()", "guide": "Guide.show()", "topic": "Guide.show('ip_subnetting')", "lab topic": "Guide.show('packet_tracer_nat')", "settings": "openSettings()", "tools": "openTools()",
                     "practice": "openPractice('ip_subnetting')", **{f"lab {k}": f"new Lab('{k}', {{}})" for k in page.evaluate("Object.keys(LABS)")}}.items():
        page.evaluate(go + "; null")
        page.wait_for_timeout(450)
        if page.evaluate("document.documentElement.scrollWidth") > 412:
            wide.append(name)
        shot(name.replace(" ", "-"))
        page.evaluate("while (document.querySelector('.lab, .pr') || !modalEl.classList.contains('hidden')) phoneBack()")
    check("size: no page is wider than the phone", not wide, wide)
    check("no error on the page", not errors, errors)
    browser.close()

print("\nproblems:", ", ".join(problems) or "none", flush=True)
shutil.rmtree(WORK, ignore_errors=True)
os._exit(bool(problems))
