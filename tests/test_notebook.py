"""Checks of the notebook (notebook.py): the calculations a narrator says are written on a
page beside the slide, and nothing changes in a scene that works nothing out.

    python tests/test_notebook.py

No internet. Exit code 0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-notebook-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

from PIL import Image  # noqa: E402

import notebook  # noqa: E402
import settings  # noqa: E402
import video_tools  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    if not ok:
        failed += 1
    print(("PASS  " if ok else "FAIL  ") + name)


# ---------- which sentences calculate, and how they are written ----------
cases = [
    ("On the access link, 1.50 Mbps divided by 1.54 Mbps gives a utilization of 0.97, which is 97%.",
     "1.50 Mbps ÷ 1.54 Mbps = 0.97 = 97%"),
    ("Their product is the modulus: n = p times q = 5 times 11 = 55.", "n = p × q = 5 × 11 = 55"),
    ("Here d = 27, because 3 times 27 = 81, which is 2 times 40 plus 1.", "3 × 27 = 81 = 2 × 40 + 1"),
    ("Here 9 to the power 3 is 729.", "9^3 = 729"),
    ("Dividing 729 by 55 leaves a remainder of 14, so the ciphertext is c = 14.", "729 mod 55 = 14"),
    ("With 9 host bits, the subnet has 2 to the power 9, which is 512 addresses.", "2^9 = 512 addresses"),
    ("Only those 60% cross the access link, so the traffic on it is 60% of 1.50 Mbps, which is 0.9 Mbps.",
     "60% × 1.50 Mbps = 0.9 Mbps"),
]
for sentence, line in cases:
    check(f"line: '{sentence[:50]}...' -> {notebook.line_of(sentence)!r}", notebook.line_of(sentence) == line)
for sentence in ["Each object is 100 kilobits, and the browsers ask for 15 objects a second.",
                 "The client chooses 10 as its initial sequence number and sends a SYN with Seq=10.",
                 "Setting all 9 host bits to 1 gives the broadcast address, 200.23.17.255.",
                 "DNS queries and replies travel over UDP, to port 53.",
                 "A router typically has several interfaces, and a host one or two."]:
    check(f"no line: '{sentence[:60]}' (no calculation)", notebook.line_of(sentence) == "")


def beats(*sentences):
    return [video_tools.Beat(sentence=s, step=-1, mood="calm", point_at="", on_word="", effect="") for s in sentences]


worked = beats("The traffic is 60% of 1.50 Mbps, which is 0.9 Mbps.",
               "So with a hit rate of 0.4, the total delay is about 1.2 seconds.",
               "The cache is cheaper too.")
check("calculations: a result said right after a calculation is written too ('delay = ≈1.2 s')",
      notebook.calculations(worked) == [(0, "traffic = 60% × 1.50 Mbps = 0.9 Mbps"), (1, "delay = ≈1.2 s")]
      or [line for _, line in notebook.calculations(worked)][-1] == "delay = ≈1.2 s")

# ---------- the frames ----------
W, H = video_tools.W, video_tools.H
blank = Image.new("RGB", (W, H), (20, 20, 20))
card = video_tools.slide_card("A title")
times = [(b.sentence, 2.0 + 3 * k, 4.5 + 3 * k) for k, b in enumerate(worked)]
frame_fn, q = notebook.with_notebook(worked, times, lambda t: blank, card, 500)
check("frames: the page is not there before the first calculation's time", frame_fn(0.2) is blank and q(0.2) == 0)
after = frame_fn(6.0)
check("frames: then the slide moves over and the page is beside it, at the frame's size",
      after is not blank and after.size == (W, H) and q(6.0) == 1.0)
x = int(W * (1 - notebook.PAGE_SHARE / 2))
check("frames: the page is paper on the right", after.getpixel((x, card[1] + 200)) == notebook.PAPER)
check("frames: the same moment twice is the same picture (the frame is reused, not drawn again)",
      frame_fn(9.0) is frame_fn(9.0))
plain = beats("DNS maps hostnames to IP addresses.", "It runs over UDP.")
same, _ = notebook.with_notebook(plain, [(b.sentence, k, k + 1) for k, b in enumerate(plain)], frame_fn, card)
check("frames: a scene that works nothing out is unchanged", same is frame_fn)
moved = notebook.moved((card[2] - 10, card[1] + 10), card, 1.0, (W, H), 500)
check("frames: a point of the slide (where the mascot points) moves with it, to the left",
      moved[0] < W * (1 - notebook.PAGE_SHARE))
check("frames: the page never comes before NOT_BEFORE (the Predict card shows the scene's start)",
      notebook.with_notebook(beats("So 2 times 3 = 6, plus 1 = 7."), [("So 2 times 3 = 6, plus 1 = 7.", 0.0, 2.0)],
                             lambda t: blank, card)[1](notebook.NOT_BEFORE - 0.01) == 0)

# ---------- the setting ----------
check("setting: off by default (the page cut off the slide's text at the left)", settings.notebook() is False)
check("setting: off -> the scene is made without it",
      video_tools._with_notebook(video_tools.Scene.model_validate({**video_tools._BLANK_SCENE, "title": "x", "diagram_type": "none",
                                                                   "beats": [b.model_dump() for b in worked]}),
                                 times, frame_fn, None)[0] is frame_fn)
settings.save({"notebook_page": True})
check("setting: \"notebook_page\": true turns it back on", settings.notebook() is True)
check("setting: the scene cache knows it (a clip made without it is not reused)",
      '"notebook": settings.notebook()' in (ROOT / "video_tools.py").read_text())

print("\nall passed" if not failed else f"\n{failed} failed")
sys.exit(1 if failed else 0)
