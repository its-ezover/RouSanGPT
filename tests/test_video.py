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


def scene(title, narration="We'll look at this together. It's simple, really.", **fields):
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

print("\nproblems:", ", ".join(problems) if problems else "none")
sys.exit(1 if problems else 0)
