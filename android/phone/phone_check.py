"""The app checks itself inside Android: the parts that no test on a computer can check. GitHub does it in an emulator
(tests/on_emulator.sh), and so can you, with a phone on a USB cable and a debug build:

    adb shell am start -n com.ezover.rousangpt.app/com.ezover.rousangpt.MainActivity --ez check true
    adb logcat -s python.stdout RouSanGPT
"""
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

# in the page itself: Android's WebView is not quite the Chrome of a computer
PAGE = """
(async function () {
  const say = (ok, what, more) => console.log("CHECK " + (ok ? "PASS " : "FAIL ") + what + (more === undefined ? "" : "   " + more));
  const wait = async (test, seconds) => { for (let i = 0; i < seconds * 10; i++) { try { if (test()) return true; } catch (e) {} await new Promise(r => setTimeout(r, 100)); } return false; };
  try {
    say(PHONE && !!APP, "page: it knows that it is on a phone", navigator.userAgent);
    const skip = [...document.querySelectorAll(".setup button")].pop(); if (skip) skip.click();
    say(await wait(() => document.querySelector(".hero"), 10), "page: the home screen");
    await Guide.show("rsa"); say(!!document.querySelector(".gd-topic"), "page: a topic of the course guide");
    playLesson("rsa"); say(await wait(() => lessonNow && !lessonNow.closed, 15), "page: a lesson opens"); lessonNow.play();
    say(await wait(() => lessonNow.sounds.some(s => s.currentTime > 1), 25), "page: its voice plays (Opus)", JSON.stringify(lessonNow.sounds.map(s => [s.currentTime, s.error && s.error.message])));
    lessonNow.seek(40); say(await wait(() => lessonNow.sounds.some(s => s.currentTime > 40.5), 25), "page: and from the middle");
    say(phoneBack() && lessonNow.closed, "page: the back button closes the lesson");
    const a = new Audio("/files/diagrams/check.m4a"); a.play().catch(() => {}); say(await wait(() => a.currentTime > .5, 15), "page: a voice that was made on the phone plays (AAC)", a.error ? a.error.message : "");
    const kinds = ["audio/webm;codecs=opus", "audio/mp4"].filter(k => window.MediaRecorder && MediaRecorder.isTypeSupported(k)); say(kinds.length > 0 && !!navigator.mediaDevices, "page: the microphone can be used", kinds.join(", "));
    new Lab("go_back_n" in LABS ? "go_back_n" : Object.keys(LABS)[0], {}); await wait(() => false, 1); say(!!document.querySelector(".lab canvas"), "page: a lab"); phoneBack();
    say(document.documentElement.scrollWidth <= window.innerWidth + 1, "page: not wider than the screen", document.documentElement.scrollWidth + " of " + window.innerWidth);
  } catch (e) { say(false, "page: no error", e.message + " " + e.stack); }
  console.log("CHECK DONE");
})();
"""


def run(server):
    """All checks of the Python side. Returns the script for the page."""
    failed = []

    def check(what, test):
        started = time.time()
        try:
            found = test()
            ok, more = (found if isinstance(found, tuple) else (found, ""))
        except Exception as e:
            ok, more = False, repr(e)[:300]
        print(f"CHECK {'PASS' if ok else 'FAIL'} {what}   {more} ({time.time() - started:.1f} s)", flush=True)
        if not ok:
            failed.append(what)
    address, password = server.split()

    def page():
        request = urllib.request.Request(address, headers={"Cookie": f"rousangpt={password}"})
        with urllib.request.urlopen(request, timeout=10) as r:
            return b'data-phone="1"' in r.read()

    def stranger():
        try:
            urllib.request.urlopen(address, timeout=10)
        except urllib.error.HTTPError as e:
            return e.code == 403
        return False

    def packages():
        import aiohttp
        import lxml.etree
        import matplotlib
        import numpy
        import PIL
        import pptx
        return bool(aiohttp and lxml.etree and pptx), f"numpy {numpy.__version__}, matplotlib {matplotlib.__version__}, Pillow {PIL.__version__}"

    def search():
        import knowledge
        found = knowledge.search("TCP three-way handshake", [("x", list(knowledge.PIECES), 3)])
        return bool(found) and "handshake" in found[0][1], f"{len(found)} found in {knowledge.count()} pieces"

    def recording():
        import binaries
        import lesson_player
        path = lesson_player.voice_file("rsa.ogg")
        sound, wanted = binaries.read_sound(path, 16000), json.loads((lesson_player.VOICE / "rsa.json").read_text(encoding="utf-8"))["seconds"]
        return abs(len(sound) / 16000 - wanted) < .5 and abs(sound).max() > .1, f"{len(sound) / 16000:.1f} s, wanted {wanted}"

    def made():
        """A click after two seconds must still be at two seconds: else the pictures of a lesson don't fit its voice."""
        import binaries
        import numpy as np
        sound = np.zeros(24000 * 4, dtype=np.float32)
        sound[48000:48240] = np.sin(np.arange(240) * .8) * .9
        folder = Path("diagrams")
        folder.mkdir(exist_ok=True)
        binaries.write_sound(sound, 24000, folder / "check.m4a")
        back = binaries.read_sound(folder / "check.m4a", 24000)
        at = int(np.abs(back).argmax()) / 24000
        return abs(at - 2) < .12, f"the click is at {at:.3f} s"

    def drawing():
        import diagram_tools
        path = diagram_tools.draw_topology('graph a { rankdir=LR; PC1 -- Switch; Switch -- R1 [label="4"] }', "check")["saved_to"]
        return Path(path).stat().st_size > 3000

    def explainer():
        import diagram_tools
        return "saved_to" in diagram_tools.draw_sequence_diagram("TCP", ["Client", "Server"], ["Client -> Server: SYN", "Server -> Client: SYN ACK"], "check2")

    def slides():
        import ingest_lib
        from pptx import Presentation
        deck = Presentation()
        deck.slides.add_slide(deck.slide_layouts[5]).shapes.title.text = "The zebra protocol"
        deck.save("materials/zebra.pptx")
        return ingest_lib.add_file(Path("materials/zebra.pptx").resolve(), print) >= 1

    def google():
        """Without a key, Google must say no. That it answers at all shows that the internet and the certificates work."""
        import gemini_client
        try:
            next(iter(gemini_client._make("not-a-real-key-000000000000", 15000).models.list()))
        except Exception as e:
            return gemini_client.is_bad_key(e), str(e)[:80]
        return False

    for what, test in (("server: the page", page), ("server: closed for other apps", stranger), ("packages", packages), ("search in the course materials", search), ("sound: a recording from the package", recording),
                       ("sound: made on the phone, and at the right time", made), ("drawing a network", drawing), ("drawing a sequence", explainer), ("reading a PowerPoint", slides), ("the way to Google", google)):
        check(what, test)
    try:                                      # Microsoft sometimes says no to a computer centre: worth knowing, but no failure
        import tts
        from server import VOICES_EN
        tts.synthesize("Hello from the phone.", "check.mp3", VOICES_EN)
        print("CHECK NOTE Microsoft's voice works", flush=True)
    except Exception as e:
        print(f"CHECK NOTE Microsoft's voice did not answer: {e}", flush=True)
    return PAGE
