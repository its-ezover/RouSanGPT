"""Tests of the video maker that need no Gemini key and no internet: the voice is
replaced by short silent MP3s and the script by a fixed storyboard, then real
videos are made with FFmpeg.  Run:  python tests/test_video.py"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ROUSANGPT_DATA_DIR", tempfile.mkdtemp(prefix="rousangpt-video-test-"))

import binaries  # noqa: E402
import video_tools  # noqa: E402

problems = []


def check(name, ok):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        problems.append(name)


BLANK = dict(video_tools._BLANK_SCENE)


TALK = "We'll look at this together, and it's simpler than it sounds. " * 4   # 44 words


def scene(title, narration=TALK, **fields):
    data = {**BLANK, "title": title, "bullets": ["one point", "another point"],
            "narration": narration, "diagram_type": "none", **fields}
    return video_tools.Scene.model_validate(data)


def board(*scenes):
    return video_tools.Storyboard(video_title="Test video", scenes=list(scenes))


def silent_voice(text, out_path):
    """1.2 s of silence instead of the online voice."""
    binaries.run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "1.2",
                         "-c:a", "libmp3lame", "-q:a", "9", str(out_path)])


video_tools.text_to_speech = silent_voice
video_tools._open_file = lambda path: None
video_tools._ask_json = lambda prompt, schema, what: None     # never asks Gemini
work = Path(tempfile.mkdtemp(prefix="rousangpt-video-"))
os.chdir(work)                               # make_video saves in ./videos

# ---- A1: progress messages ----
three = board(scene("Welcome"), scene("The middle part"), scene("Summary"))
video_tools.write_storyboard = lambda topic, n: three
said = []
token = video_tools.STATUS.set(said.append)
try:
    result = video_tools.create_video("anything", 3)
finally:
    video_tools.STATUS.reset(token)
check(f"a video is made offline {result.get('error', '')}",
      "saved_to" in result and Path(result["saved_to"]).stat().st_size > 1000)
check("progress: the script comes first", said[:1] == ["Writing the script..."])
ready = [m for m in said if m.endswith("ready")]
check(f"progress: one 'Scene k of 3 ready' per scene, counting up {ready}",
      ready == ["Scene 1 of 3 ready", "Scene 2 of 3 ready", "Scene 3 of 3 ready"])
check("progress: joining comes last", said[-1] == "Joining the scenes...")
check("progress: the pictures are announced", "Drawing the pictures: scene 2 of 3" in said)
seconds = binaries.media_seconds(result["saved_to"], default=0)
check(f"the video is as long as its scenes ({seconds:.1f} s)", 3 * 1.2 <= seconds <= 3 * 1.2 + 4)


def broken_page(message):
    raise RuntimeError("the page went away")


token = video_tools.STATUS.set(broken_page)
try:
    result = video_tools.create_video("anything", 3)
finally:
    video_tools.STATUS.reset(token)
check("a failing progress function never stops the video", "saved_to" in result)
check("without a progress function it works as before", "saved_to" in video_tools.make_video("anything", 3))

# ---- A2: the script is checked, fixed once by Gemini, or made safe ----
LONG = "It's a lovely idea, and we'll see why. " * 6          # 48 words


def wrong_header(title):
    return scene(title, LONG, diagram_type="packet_header", header_fields=["Source port:16", "Sequence number:32"])


asked = []


def fixer(answer):
    def ask(prompt, schema, what):
        asked.append(prompt)
        return answer
    return ask


bad = board(scene("Welcome", LONG), wrong_header("Header"), scene("Summary", LONG))
video_tools._ask_json = fixer(video_tools.FixedScenes(scenes=[scene("Header, fixed", LONG)]))
out = video_tools.check_and_fix("TCP", bad)
check("check: Gemini is asked once, only about the scene with a problem",
      len(asked) == 1 and "Scene 2:" in asked[0] and "Scene 1:" not in asked[0] and "numbers: 2." in asked[0])
check("check: the fixed scene replaces the broken one, the others stay",
      [s.title for s in out.scenes] == ["Welcome", "Header, fixed", "Summary"])
asked.clear()
video_tools._ask_json = fixer(video_tools.FixedScenes(scenes=[wrong_header("Still wrong")]))
out = video_tools.check_and_fix("TCP", bad)
check("check: still wrong after the fix -> that scene becomes bullets",
      len(asked) == 1 and out.scenes[1].diagram_type == "none" and out.scenes[1].title == "Still wrong")
video_tools._ask_json = fixer(None)
out = video_tools.check_and_fix("TCP", bad)
check("check: Gemini not answering -> the broken scene becomes bullets",
      out.scenes[1].diagram_type == "none" and out.scenes[1].title == "Header")
asked.clear()
good = board(scene("Welcome", LONG), scene("Summary", LONG))
check("check: a good script is not sent to Gemini again",
      video_tools.check_and_fix("TCP", good) is good and not asked)
video_tools.write_storyboard = lambda topic, n: bad
result = video_tools.make_video("TCP", 3)
saved = video_tools.Storyboard.model_validate_json(Path(result["saved_to"]).with_suffix(".json").read_text())
check("check: make_video uses the checked script, and saves it",
      "saved_to" in result and saved.scenes[1].diagram_type == "none")

print("\nproblems:", ", ".join(problems) if problems else "none")
sys.exit(1 if problems else 0)
