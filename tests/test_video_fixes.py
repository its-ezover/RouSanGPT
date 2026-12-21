"""Checks of the fixes found by the 8-scene TCP video: device icons for names written
together, real header layouts, no "explainer" in what the student hears, bullets that
stop mid-phrase, no arrow to the title, calculated facts for the narration, and bare
figures that use the room of a video card.

    python tests/test_video_fixes.py

No Gemini and no internet. Exit code 0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-videofix-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import device_icons  # noqa: E402
import diagram_tools  # noqa: E402
import explainers  # noqa: E402,F401  (registers the figure kinds)
import video_beats  # noqa: E402
import video_rules  # noqa: E402
import video_tools  # noqa: E402
import visual_kit  # noqa: E402

diagram_tools._open_image = lambda path: None
failed = 0


def check(name, got, want):
    global failed
    if got != want:
        failed += 1
        print(f"FAIL {name}\n  got:  {got!r}\n  want: {want!r}")
    else:
        print(f"ok   {name}")


def scene(**fields):
    base = {name: ([] if "list" in str(f.annotation) else 0 if f.annotation is int else "")
            for name, f in video_tools.Scene.model_fields.items()}
    base.update(diagram_type="none", title="A scene", narration="Some words.")
    base.update(fields)
    return video_tools.Scene.model_validate(base)


def board(*scenes):
    fields = {name: ([] if "list" in str(f.annotation) else 0 if f.annotation is int else "")
              for name, f in video_tools.Storyboard.model_fields.items() if name != "scenes"}
    return video_tools.Storyboard.model_validate({**fields, "scenes": [s.model_dump() for s in scenes]})


# icons: names written together, and names that must stay whole
for name, icon in [("HomeRouter", "router"), ("ISPRouter1", "router"), ("WebServer", "web_server"),
                   ("DNSServer", "dns_server"), ("Laptop", "laptop"), ("R1", "router"),
                   ("S2", "switch"), ("iPad", "tablet"), ("MacBook", "laptop"), ("AccessPoint", "access_point")]:
    check(f"icon {name}", device_icons.icon_kind(name, None), icon)
dot = diagram_tools._with_icons("graph { Laptop -- HomeRouter; HomeRouter -- ISPRouter1; ISPRouter1 -- WebServer; }")
check("every node has an icon", dot.count("<IMG"), 4)
check("label written apart", "ISP Router 1" in dot and "Home Router" in dot and "Web Server" in dot, True)

# headers: the real layout, whatever Gemini wrote; a header scene without a picture gets one
for kind, fields in video_rules.STANDARD_HEADERS.items():
    check(f"{kind} header fills rows of 32 bits", video_rules._header(scene(header_fields=fields)), [])
wrong = scene(diagram_type="packet_header", title="The TCP Header", header_fields=["Source port:16", "Flags:6"])
fixed = video_rules.use_standard_headers(board(wrong)).scenes[0]
check("wrong TCP header replaced", fixed.header_fields, video_rules.STANDARD_HEADERS["TCP"])
bare_title = scene(title="Inspecting the TCP Header", bullets=["Sequence and acknowledgment numbers"])
fixed = video_rules.use_standard_headers(board(bare_title)).scenes[0]
check("bullets about a TCP header get the picture", (fixed.diagram_type, fixed.header_fields[0]),
      ("packet_header", "Source port:16"))
check("UDP", video_rules.standard_header(scene(title="UDP segment header")), "UDP")
check("IPv6 before IP", video_rules.standard_header(scene(title="The IPv6 header")), "IPv6")
check("IP datagram", video_rules.standard_header(scene(title="IP datagram header")), "IPv4")
other = scene(title="Welcome to TCP", bullets=["TCP is reliable"])
check("a TCP scene that is not about the header is left", video_rules.use_standard_headers(board(other)).scenes[0].diagram_type, "none")

# the code's word never reaches the student
check("explainer table", video_rules.plain_words("Look at the explainer table for delay."), "Look at the figure for delay.")
check("explainer", video_rules.plain_words("Watch this Go-Back-N explainer in action."),
      "Watch this Go-Back-N figure in action.")
check("explainer said: a problem", bool(video_rules.bullet_problems(scene(narration="See the explainer."))), True)

# bullets that stop in the middle of a phrase
check("up to byte", len(video_rules.bullet_problems(scene(bullets=["Cumulative ACKs acknowledge up to byte"]))), 1)
check("ends with 'the'", len(video_rules.bullet_problems(scene(bullets=["Packets travel across the"]))), 1)
check("complete bullets pass", video_rules.bullet_problems(scene(bullets=[
    "One ACK covers every byte before it", "Keep your notes up to date", "Window of up to 4"])), [])

# beats: no arrow to the title; a figure's numbers go to Gemini
info = video_beats.scene_steps(scene(diagram_type="explainer", explainer_kind="end_to_end_delay",
                                     explainer_inputs=["12000", "1e7", "2", "3"]))
check("no title anchor", "title" in info["anchors"], False)
check("facts of the figure", "9.600" in info["facts"], True)
prompt = video_beats.beats_prompt("TCP", [scene(diagram_type="explainer", explainer_kind="end_to_end_delay",
                                                explainer_inputs=["12000", "1e7", "2", "3"])])
check("facts in the prompt", "FACTS: L/R = 1.200 ms" in prompt, True)
beat = video_tools.Beat(sentence="Look at the explainer table.", step=-1, mood="calm", point_at="title",
                        on_word="", effect="")
cleaned = video_beats.clean_beats(scene(title="Delay"), [beat])
check("beat said plainly, no title pointer", (cleaned[0].sentence, cleaned[0].point_at), ("Look at the figure.", ""))

# bare figures: no title, margins cut, so the video card can show them bigger
with visual_kit.bare():
    bare = visual_kit.save_still(visual_kit.build("go_back_n", ["4", "10", "3"]), "gbn_bare")
full = visual_kit.save_still(visual_kit.build("go_back_n", ["4", "10", "3"]), "gbn_full")
from PIL import Image  # noqa: E402
bw, bh = Image.open(bare["saved_to"]).size
fw, fh = Image.open(full["saved_to"]).size
check("bare figure is smaller (title and margins cut)", bh < fh - 60 and bw < fw, True)
check("bare mode ends", visual_kit._BARE[0], False)

# the picture card starts under a one-line title
check("card under one title line", video_tools._card("Go-Back-N")[0], 132)
check("card under two title lines", video_tools._card("A much longer title that needs two lines here")[0], 190)

# Settings > Resolution: the joined video has the chosen size (1080p is scaled up)
import binaries  # noqa: E402
import settings  # noqa: E402
import subprocess  # noqa: E402

ffmpeg, ffprobe = binaries.find_tool("ffmpeg"), binaries.find_tool("ffprobe")
work = Path(tempfile.mkdtemp(dir=DATA))
clips = []
for k in range(2):
    clip = work / f"c{k}.mp4"
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=navy:s=1280x720:d=1:r=30",
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "1", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(clip)], check=True)
    clips.append(clip.name)
(work / "burn_cap.srt").write_text("1\n00:00:00,000 --> 00:00:01,500\nHello\n", encoding="utf-8")


def size_of(video):
    out = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height", "-of", "csv=p=0", str(video)], capture_output=True, text=True)
    return out.stdout.strip()


for name, want in (("480p", "854,480"), ("720p", "1280,720"), ("1080p", "1920,1080")):
    settings.save({"video_resolution": name})
    check(f"{name} setting read back", settings.video_resolution(), name)
    out = work / f"joined_{name}.mp4"
    video_tools._concat([work / c for c in clips], out, work, srt="cap.srt")
    check(f"{name}: joined with captions", size_of(out), want)
    out = work / f"faded_{name}.mp4"
    video_tools._ffmpeg(video_tools._xfade_args(clips, [1.0, 1.0], out.name), cwd=work)
    check(f"{name}: joined with a transition", size_of(out), want)
settings.save({"video_resolution": "4k"})
check("an unknown resolution means 720p", settings.video_size(), (1280, 720))
settings.save({"video_resolution": "720p"})

# a render that fails partway leaves no half-made MP4 behind (like the redraw path)
_real_render, _real_predict = video_tools._render, video_tools.with_prediction
video_tools.with_prediction = lambda topic, b: b          # never ask Gemini here


def _hang(scenes, out_file, on_status=None, extras=None):
    Path(out_file).write_bytes(b"half a video")             # ffmpeg got partway, then hung and was stopped
    raise RuntimeError("ffmpeg hung and was stopped after 9900 s")


video_tools._render = _hang
_beat = video_tools.Beat(sentence="x", step=0, mood="calm", point_at="", on_word="", effect="")
result = video_tools._make_from_board("cleanup", board(scene(beats=[_beat])))
video_tools._render, video_tools.with_prediction = _real_render, _real_predict
leftover = [p for p in Path("videos").glob("*") if p.stem.startswith("cleanup_")]
check("a failed render leaves no half-made MP4, poster or srt behind", ("error" in result and not leftover), True)

print("\nall passed" if not failed else f"\n{failed} failed")
sys.exit(1 if failed else 0)
