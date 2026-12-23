"""Tests of the video maker that need no Gemini key and no internet: the voice is
replaced by short silent MP3s and the script by a fixed storyboard, then real
videos are made with FFmpeg.  Run:  python tests/test_video.py"""
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ROUSANGPT_DATA_DIR", tempfile.mkdtemp(prefix="rousangpt-video-test-"))

import binaries  # noqa: E402
import settings  # noqa: E402
import video_tools  # noqa: E402

settings.save({"mascot": False, "ask_before_video": False})   # the mascot (D) and plans (F1): own tests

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


def board(*scenes, detail="quick"):     # the fixtures' narrations are of Quick length
    return video_tools.Storyboard(video_title="Test video", scenes=list(scenes), detail=detail)


def silent_voice(text, out_path):
    """1.2 s of silence instead of the online voice."""
    binaries.run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "1.2",
                         "-c:a", "libmp3lame", "-q:a", "9", str(out_path)])


REAL_VOICE = video_tools.text_to_speech
video_tools.text_to_speech = silent_voice
video_tools._open_file = lambda path: None
video_tools.PREPARE_EARLY = False            # plans are not prepared in the background here
video_tools._ask_json = lambda prompt, schema, what, **_: None     # never asks Gemini
work = Path(tempfile.mkdtemp(prefix="rousangpt-video-"))
os.chdir(work)                               # make_video saves in ./videos

# ---- A1: progress messages ----
three = board(scene("Welcome"), scene("The middle part"), scene("Summary"))
# every request follows a lesson plan (plan_router.route); here the boards are given ready-made, so the
# route says "a plan" and _new_board hands over the test's board
import plan_router  # noqa: E402
plan_router.route = lambda topic, request="", part=0: {"plan": None, "note": "", "series": {}}


def given(made):
    video_tools._new_board = lambda topic, num_scenes, on_status=None, detail=None, chapter=None, length="fit": made


given(three)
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
cards = video_tools.video_cards.INTRO + video_tools.video_cards.END
check(f"the video is as long as its scenes and its intro and end cards ({seconds:.1f} s)",
      3 * 1.2 + cards - 2 <= seconds <= 3 * 1.2 + cards + 4)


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
LONG = "The header is a lovely idea, and we'll see why. " * 6   # 60 words (a sentence with its subject)
INTRO = "Every TCP segment carries a header. It says which program the data is for."   # an intro: 2 sentences


def wrong_header(title):
    return scene(title, LONG, diagram_type="packet_header", header_fields=["Source port:16", "Sequence number:32"])


asked = []


def fixer(answer):
    def ask(prompt, schema, what, **_):
        asked.append(prompt)
        return answer
    return ask


bad = board(scene("Welcome", INTRO), wrong_header("Header"), scene("Summary", LONG))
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
given(good)
result = video_tools.make_video("TCP", 3)
check("check: make_video saves the script next to the video",
      "saved_to" in result and Path(result["saved_to"]).with_suffix(".json").exists())

# ---- A3: scene cache ----

voiced = []
video_tools.text_to_speech = lambda text, out: (voiced.append(text), silent_voice(text, out))
shutil.rmtree(video_tools._cache_dir(), ignore_errors=True)
four = board(scene("Cache one"), scene("Cache two", diagram_type="packet_header",
                                       header_fields=["Source port:16", "Destination port:16"]),
             scene("Cache three"), scene("Cache four"))
given(four)
started = time.time()
first = video_tools.make_video("cache", 4)
first_time = time.time() - started
check(f"cache: the first video makes every scene ({len(voiced)} voices)", len(voiced) == 4)
kept = list(video_tools._cache_dir().glob("*.mp4"))
check(f"cache: each scene is kept in videos/.cache ({len(kept)})", len(kept) == 4)
voiced.clear()
said = []
started = time.time()
second = video_tools.make_video("cache", 4, on_status=said.append)
second_time = time.time() - started
check(f"cache: the same video again uses the kept scenes ({len(voiced)} voices, "
      f"{first_time:.1f} s then {second_time:.1f} s)", voiced == [] and second_time < first_time)
check("cache: the progress still counts every scene", "Scene 4 of 4 ready" in said)
check("cache: the second video is as long as the first",
      abs(binaries.media_seconds(first["saved_to"]) - binaries.media_seconds(second["saved_to"])) < 0.2)
changed = board(*four.scenes[:2], scene("Cache three, changed"), four.scenes[3])
given(changed)
voiced.clear()
video_tools.make_video("cache", 4)
check(f"cache: changing one scene makes only that scene again ({len(voiced)})", len(voiced) == 1)
before = settings.get("look")
settings.save({"look": "classic" if before != "classic" else "aero"})
settings._look_cache[0] = 0.0
voiced.clear()
video_tools.make_video("cache", 4)
check(f"cache: another look makes every scene again ({len(voiced)})", len(voiced) == 4)
settings.save({"look": before})
settings._look_cache[0] = 0.0
keys = [video_tools._voice_key("Hello."), video_tools.scene_key(four.scenes[0], 1, 4)]
real_reader, video_tools.tts.reader = video_tools.tts.reader, lambda text="": "another voice"
check("cache: another voice means new narrations and new scenes, so one video never has two voices",
      all(a != b for a, b in zip(keys, [video_tools._voice_key("Hello."), video_tools.scene_key(four.scenes[0], 1, 4)])))
video_tools.tts.reader = real_reader
check("cache: the key changes with the quality and the mascot settings",
      len({video_tools.scene_key(four.scenes[0], 1, 4)} | {
          (settings.save({k: v}), video_tools.scene_key(four.scenes[0], 1, 4), settings.save({k: None}))[1]
          for k, v in (("video_quality", "light"), ("mascot", True))}) == 3)
settings.save({"mascot": False})
old_clip = video_tools._cache_dir() / "old.mp4"
old_clip.write_bytes(b"x")
os.utime(old_clip, (time.time() - 31 * 86400,) * 2)
recent = kept[0]
os.utime(recent, (time.time() - 29 * 86400,) * 2)
video_tools.clean_cache()
check("cache: clips not used for 30 days are deleted, newer ones stay",
      not old_clip.exists() and recent.exists())
failed_pic = board(scene("Broken picture", diagram_type="topology", topology_dot="graph { A -- B; }"))
original_diagram = video_tools.make_scene_diagram
video_tools.make_scene_diagram = lambda scene, number, anchors=None: None          # the picture fails
count = len(list(video_tools._cache_dir().glob("*.mp4")))
video_tools._render(failed_pic.scenes, Path("videos") / "failed_pic.mp4")
video_tools.make_scene_diagram = original_diagram
check("cache: a scene whose picture failed is not kept (it is tried again next time)",
      len(list(video_tools._cache_dir().glob("*.mp4"))) == count)

# ---- A4: video quality ----
encodes = []
real_ffmpeg = video_tools._ffmpeg
video_tools._ffmpeg = lambda args, **kw: (encodes.append(list(args)), real_ffmpeg(args, **kw))
real_popen = video_tools.animation_tools.subprocess.Popen
video_tools.animation_tools.subprocess.Popen = lambda cmd, **kw: (encodes.append(list(cmd)), real_popen(cmd, **kw))[1]
sizes = {}
detailed = board(scene("Quality", diagram_type="anim_sliding_window", window_total=8, window_size=3))
for quality in ("normal", "light"):
    settings.save({"video_quality": quality})
    out = Path("videos") / f"quality_{quality}.mp4"
    video_tools._render(detailed.scenes, out)
    sizes[quality] = out.stat().st_size
video_tools._ffmpeg = real_ffmpeg
video_tools.animation_tools.subprocess.Popen = real_popen
settings.save({"video_quality": "normal"})
x264 = [a for a in encodes if "libx264" in a]
check(f"quality: every encoding (slides, animations, joining) uses -preset veryfast ({len(x264)})",
      len(x264) >= 4 and all(a[a.index("-preset") + 1] == "veryfast" for a in x264))
check(f"quality: a Light video is smaller ({sizes['light']:,} < {sizes['normal']:,} bytes)",
      sizes["light"] < sizes["normal"])
check("quality: Light and Normal clips are kept apart in the cache",
      len({(settings.save({"video_quality": q}), video_tools.scene_key(detailed.scenes[0], 1, 1))[1]
           for q in ("normal", "light")}) == 2)
settings.save({"video_quality": "normal"})

# ---- B1: transitions between scenes ----
import re  # noqa: E402
import subprocess  # noqa: E402

from PIL import Image  # noqa: E402


def tone_voice(text, out_path):
    """1.2 s of a tone: easy to find again in the finished video."""
    binaries.run_ffmpeg(["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=24000", "-t", "1.2",
                         "-c:a", "libmp3lame", "-q:a", "4", str(out_path)])


def voice_parts(video):
    """(start, end) of each stretch of sound in a video."""
    err = subprocess.run([binaries.find_tool("ffmpeg"), "-hide_banner", "-i", str(video), "-af",
                          "silencedetect=noise=-40dB:d=0.05", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    ends = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    starts = [0.0] + [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    return list(zip(starts, ends))


def frame_at(video, seconds):
    png = Path("frame.png")
    binaries.run_ffmpeg(["-ss", f"{seconds:.2f}", "-i", str(video), "-frames:v", "1", str(png)])
    return Image.open(png).convert("RGB").copy()


video_tools.text_to_speech = tone_voice
settings.save({"look": "minimal"})
settings._look_cache[0] = 0.0
colors = board(scene("Transition one"), scene("Transition two"), scene("Transition three"))
shutil.rmtree(video_tools._cache_dir(), ignore_errors=True)
faded = Path("videos") / "faded.mp4"
video_tools._render(colors.scenes, faded)
lengths = [binaries.media_seconds(c) for c in sorted(video_tools._cache_dir().glob("*.mp4"))]
total = binaries.media_seconds(faded)
check(f"transitions: the video is as long as its scenes less the overlaps ({total:.2f} s)",
      abs(total - (sum(lengths) - 2 * video_tools.FADE)) < 0.15)
parts = voice_parts(faded)
check(f"transitions: the voice of every scene is there, never cut ({parts})",
      len(parts) == 3 and all(1.1 <= end - start <= 1.3 for start, end in parts))
offsets = video_tools.transition_offsets(lengths)
check(f"transitions: each scene's voice starts with its transition ({offsets})",
      all(abs(parts[k][0] - offsets[k - 1]) < 0.1 for k in (1, 2)))
before, middle, after = (frame_at(faded, offsets[0] + d) for d in (-0.3, 0.25, 0.8))
title_box = (60, 50, 700, 140)
changed = lambda a, b: sum(abs(x - y) for x, y in zip(a.crop(title_box).tobytes(), b.crop(title_box).tobytes()))
check("transitions: the middle of a fade mixes the two scenes",
      changed(middle, before) > 0 and changed(middle, after) > 0)
check("transitions: the look chooses the transition",
      video_tools.TRANSITIONS["minimal"] == "fade" and video_tools.TRANSITIONS["cybercore"] == "pixelize")
real_xfade = video_tools._xfade_args
video_tools._xfade_args = lambda *a: ["-filter_complex", "no_such_filter", "x.mp4"]
plain = Path("videos") / "plain.mp4"
video_tools._render(colors.scenes, plain)
video_tools._xfade_args = real_xfade
check("transitions: if they fail, the scenes are joined as before",
      abs(binaries.media_seconds(plain) - sum(lengths)) < 0.15)
video_tools.text_to_speech = silent_voice

# ---- B2: slow zoom on still slides (Normal quality only) ----
def corner_moves(video):
    first, last = frame_at(video, 0.05), frame_at(video, binaries.media_seconds(video) - 0.1)
    return changed(first, last)


one = board(scene("A still slide"))
for quality in ("normal", "light"):
    settings.save({"video_quality": quality})
    out = Path("videos") / f"zoom_{quality}.mp4"
    video_tools._render(one.scenes, out)
    moved = corner_moves(out)
    seconds = binaries.media_seconds(out)
    if quality == "normal":
        zoomed = moved
        check(f"zoom: in Normal quality a still slide slowly zooms in ({moved})", moved > 100_000)
    else:
        check(f"zoom: in Light quality it stays still, up to the noise of the compression ({moved})", moved < zoomed / 100)
    check(f"zoom: the slide is as long as its narration and pause ({quality}: {seconds:.2f} s)",
          abs(seconds - 1.8) < 0.15)
settings.save({"video_quality": "normal"})

# ---- C1: voice timing ----
import json  # noqa: E402

import video_beats  # noqa: E402

TEXT = "Let's start. Look here, at the sequence number! Isn't 1,024 a lot?"
WORDS = [("Let's", 0.1, 0.3), ("start", 0.3, 0.6), ("Look", 1.0, 1.2), ("here", 1.2, 1.4), ("at", 1.5, 1.6),
         ("the", 1.6, 1.7), ("sequence", 1.7, 2.1), ("number", 2.1, 2.5), ("Isn't", 3.0, 3.2),
         ("1,024", 3.2, 3.8), ("a", 3.8, 3.9), ("lot", 3.9, 4.2)]
check("timing: sentences are split at . ! ?",
      video_beats.split_sentences(TEXT) == ["Let's start.", "Look here, at the sequence number!", "Isn't 1,024 a lot?"])
check("timing: each sentence starts with its first word",
      video_beats.sentence_times(TEXT, WORDS) == [("Let's start.", 0.1, 0.6),
                                                  ("Look here, at the sequence number!", 1.0, 2.5),
                                                  ("Isn't 1,024 a lot?", 3.0, 4.2)])
check("timing: the time of a word in a sentence ('here')", video_beats.word_time(TEXT, WORDS, 1, "here") == 1.2)
check("timing: a word that is not in the sentence has no time", video_beats.word_time(TEXT, WORDS, 0, "here") is None)
check("timing: no words -> no timing (the old way is used)", video_beats.sentence_times(TEXT, []) is None)
check("timing: a sentence without spoken words -> no timing",
      video_beats.sentence_times(TEXT, WORDS[:8]) is None)
extra = [("um", 0.05, 0.08)] + WORDS
check("timing: a spoken word that is not in the text is skipped",
      video_beats.sentence_times(TEXT, extra) == video_beats.sentence_times(TEXT, WORDS))
video_tools.text_to_speech = lambda text, out: (silent_voice(text, out), WORDS)[1]
timing_file = Path("t.timing.json")
times = video_tools.voice_timing(scene("t", TEXT), Path("t.mp3"), timing_file)
check("timing: saved next to the clip as s<i>.timing.json",
      times and json.loads(timing_file.read_text())["sentences"][1][1] == 1.0)
video_tools.text_to_speech = silent_voice
check("timing: a voice without timing gives None", video_tools.voice_timing(scene("t", TEXT), Path("t.mp3"),
                                                                            timing_file) is None)
shutil.rmtree(video_tools._cache_dir(), ignore_errors=True)
video_tools.text_to_speech = lambda text, out: (silent_voice(text, out), WORDS)[1]
video_tools._render([scene("Timed", TEXT)], Path("videos") / "timed.mp4")
kept_timing = list(video_tools._cache_dir().glob("*.timing.json"))
check("timing: the scene cache keeps the timing with its clip", len(kept_timing) == 1)
video_tools.clean_cache()
check("timing: cleaning the cache keeps the timing of a clip in use", kept_timing[0].exists())
video_tools.text_to_speech = REAL_VOICE
try:                                   # the real voice service (needs the internet)
    live = video_tools.voice_timing(scene("t", "Hello there. Look at this header!"), Path("live.mp3"), timing_file)
except Exception as e:
    print(f"SKIP  timing: the real voice (no internet? {str(e)[:60]})")
else:
    check(f"timing: the real voice gives the start of each sentence {live}",
          live is not None and len(live) == 2 and 0 <= live[0][1] < live[1][1] < binaries.media_seconds("live.mp3"))
video_tools.text_to_speech = silent_voice

# ---- C2: beats ----
Beat = video_tools.Beat


def beat(sentence, step=-1, **kw):
    return Beat(**{"sentence": sentence, "step": step, "mood": "calm", "point_at": "", "on_word": "",
                   "effect": "", **kw})


def timed_voice(text, out_path):
    """Silence as long as the text, with each word 0.25 s and 0.5 s between sentences."""
    words, t = [], 0.1
    for sentence in video_beats.split_sentences(text):
        for w in sentence.split():
            words.append((w.strip(".,!?"), round(t, 3), round(t + 0.22, 3)))
            t += 0.25
        t += 0.5
    binaries.run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{t:.2f}",
                         "-c:a", "libmp3lame", "-q:a", "9", str(out_path)])
    return words


handshake = scene("Handshake", diagram_type="anim_message_exchange", sequence_participants=["Client", "Server"],
                  sequence_messages=["Client -> Server: SYN", "Server -> Client: SYNACK", "Client -> Server: ACK"])
steps = video_beats.scene_steps(handshake)
check(f"beats: a message exchange has one step per message {steps['steps']}",
      steps["steps"] == ["Client -> Server: SYN", "Server -> Client: SYNACK", "Client -> Server: ACK"]
      and "Server" in steps["anchors"] and "message 2" in steps["anchors"])
dij = video_beats.scene_steps(scene("D", diagram_type="anim_dijkstra", graph_edges=["u-v:2", "v-w:3", "u-w:6"],
                                    graph_source="u"))
check(f"beats: Dijkstra's steps are its iterations, with the numbers {dij['steps']}",
      len(dij["steps"]) == 3 and "v = 2" in dij["steps"][0] and "w" in dij["anchors"])
win = video_beats.scene_steps(scene("W", diagram_type="anim_sliding_window", window_total=5, window_size=2))
check("beats: a sliding window has one step per ACK", len(win["steps"]) == 5 and "packet 3" in win["anchors"])
check("beats: bullets are steps", video_beats.scene_steps(scene("B"))["steps"] == ["one point", "another point"])
table = video_beats.scene_steps(scene("E", diagram_type="anim_explainer", explainer_kind="extended_euclid"))
check(f"beats: a table explainer's rows are its steps ({len(table['steps'])})", len(table["steps"]) >= 3)
flow = video_beats.scene_steps(scene("F", diagram_type="anim_packet_flow", flow_nodes=["A", "R", "B"],
                                     flow_packets=3), "detailed")
check(f"beats: a packet flow has a step for each hop, in time order ({len(flow['steps'])})",
      len(flow["steps"]) == 7 and flow["steps"][0].startswith("packet 1 leaves A")
      and flow["steps"][-1].startswith("all 3 packets reached B"))
good_beats = [beat("Let's open a connection.", mood="happy"),
              beat("First the client sends a SYN", 0, point_at="client", on_word="client"),
              beat("Then the server answers with a SYNACK.", 1, effect="pulse"),
              beat("Finally the client sends an ACK!", 2, mood="proud", point_at="nowhere", effect="explode")]
cleaned = video_beats.clean_beats(handshake, good_beats)
check("beats: good beats are kept, an end mark is added",
      cleaned and cleaned[1].sentence == "First the client sends a SYN." and cleaned[1].point_at == "Client")
check("beats: an unknown anchor or effect is cleared, not fatal",
      cleaned[3].point_at == "" and cleaned[3].effect == "" and cleaned[2].effect == "pulse")
bad = {"a step without its sentence": good_beats[:3],
       "steps going back": [good_beats[0], good_beats[2], good_beats[1], good_beats[3]],
       "no beats": []}
wrong = [name for name, b in bad.items() if video_beats.clean_beats(handshake, b) is not None]
split = video_beats.clean_beats(handshake, good_beats[:3] + [beat("Finally an ACK. Done!", 2)])
check("beats: two sentences in one beat become two beats, the step starting with the first",
      split is not None and [b.sentence for b in split[-2:]] == ["Finally an ACK.", "Done!"]
      and [b.step for b in split[-2:]] == [2, -1])
kept = video_beats.clean_beats(handshake, good_beats + [beat("UDP is reliable.")])
check("beats: a sentence with a known mistake is left out, the rest is kept",
      kept is not None and len(kept) == len(good_beats) and "UDP is reliable." not in [b.sentence for b in kept])
check(f"beats: beats that cannot be trusted are refused {wrong}", not wrong)
at = video_beats.warp([(1.0, 0.6), (4.0, 2.2), (5.0, 3.8)], natural=6.4, end=8.0)
check("beats: the warp starts each step when its sentence starts",
      abs(at(1.0) - 0.6) < 1e-6 and abs(at(4.0) - 2.2) < 1e-6 and abs(at(5.0) - 3.8) < 1e-6)
check("beats: a step moves at its own speed, then holds until the next sentence",
      abs(at(1.5) - 1.1) < 1e-6 and abs(at(3.9) - 2.199) < 1e-3)
check("beats: a step longer than its sentence plays faster", abs(at(4.5) - 3.0) < 1e-6)
check("beats: after the last step the animation plays to its end", at(9.0) == 6.4)

# one request per scene: the handshake gets beats that fit, the intro beats that do not
video_tools._ask_json = lambda prompt, schema, what, **_: video_tools.BeatsAnswer(scenes=[video_tools.SceneBeats(
    number=1, beats=good_beats if "Handshake" in prompt.split("THE SCENES:")[1] else good_beats[:2])])
two = board(scene("Intro"), handshake)
with_beats = video_tools.add_beats("TCP", two)
check("beats: add_beats uses the beats that fit and writes the narration from them",
      with_beats.scenes[1].narration.startswith("Let's open a connection. First the client")
      and len(with_beats.scenes[1].beats) == 4)
check("beats: a scene whose beats do not fit keeps its narration",
      with_beats.scenes[0].beats == [] and with_beats.scenes[0].narration == TALK)
video_tools._ask_json = lambda prompt, schema, what, **_: None
check("beats: Gemini not answering -> the video is made as before", video_tools.add_beats("TCP", two) == two)

video_tools.text_to_speech = timed_voice
shutil.rmtree(video_tools._cache_dir(), ignore_errors=True)
timed_scene = with_beats.scenes[1]
times = video_beats.sentence_times(timed_scene.narration, timed_voice(timed_scene.narration, Path("x.mp3")))
out = Path("videos") / "timed_handshake.mp4"
video_tools._render([timed_scene], out)


_placed = video_tools.make_scene_animation(timed_scene, 1, 1)[3]   # the arrows, inside the picture card
_rows = [_placed[f"message {k + 1}"](1e6) for k in range(3)]


def arrow_row(img, k):
    x1, _, x2, y = _rows[k]                       # the arrow is at the bottom of its message's box
    y = int(y - 12 * (_rows[k][3] - _rows[k][1]) / 56)
    return img.crop((int(x1) + 10, y - 6, int(x2) - 10, y + 6))


def drawn(img, k):
    return sum(1 for px in arrow_row(img, k).getdata() if max(px) - min(px) > 60)


late = []
for k in range(3):
    start = times[k + 1][1]
    before, after = frame_at(out, start - 0.15), frame_at(out, start + 0.9)
    if drawn(before, k) > 20 or drawn(after, k) < 200:
        late.append((k, drawn(before, k), drawn(after, k)))
check(f"beats: each arrow is drawn as its sentence starts {late}", not late)
bullets_scene = scene("Bullets", "x", bullets=["first point here", "second point here"]).model_copy(update={
    "narration": "Two things today. Here is the first point. And here is the second point.",
    "beats": [beat("Two things today."), beat("Here is the first point.", 0), beat("And here is the second point.", 1)]})
btimes = video_beats.sentence_times(bullets_scene.narration, timed_voice(bullets_scene.narration, Path("x.mp3")))
out = Path("videos") / "timed_bullets.mp4"
video_tools._render([bullets_scene], out)
_, layout = video_tools.draw_slide("Bullets", bullets_scene.bullets, 1, 1, None)
blank = lambda img, name: len(set(img.crop(tuple(int(v) for v in layout[name])).getdata())) < 20
check("beats: each bullet appears when its sentence starts",
      blank(frame_at(out, btimes[2][1] - 0.15), "bullet 2") and not blank(frame_at(out, btimes[2][1] + 0.15), "bullet 2")
      and blank(frame_at(out, btimes[1][1] - 0.15), "bullet 1")
      and not blank(frame_at(out, btimes[1][1] + 0.15), "bullet 1"))
video_tools.text_to_speech = silent_voice

# ---- C3 and C4: effects and pointers ----
import diagram_tools  # noqa: E402
import video_fx  # noqa: E402
from PIL import ImageChops  # noqa: E402

diagram_tools._open_image = lambda path: None
items3 = ["The window holds 4 packets", "Each ACK slides it forward", "Lost packets are sent again"]
before, layout = video_tools.draw_slide("Effects", items3, 1, 1, None, shown={0})
after, _ = video_tools.draw_slide("Effects", items3, 1, 1, None, shown={0, 1})
bbox = layout["bullet 2"]
same = lambda a, b: ImageChops.difference(a, b).getbbox() is None
wrong = [e for e in video_beats.ENTRANCE if not (same(video_fx.reveal(before, after, bbox, e, 0), before)
                                                 and same(video_fx.reveal(before, after, bbox, e, 1), after)
                                                 and not same(video_fx.reveal(before, after, bbox, e, 0.5), after))]
check(f"effects: every entrance goes from without the item to with it {wrong}", not wrong)
check("effects: leaving plays backwards",
      same(video_fx.reveal(before, after, bbox, "fade_out", 0, leaving=True), after)
      and same(video_fx.reveal(before, after, bbox, "fade_out", 1, leaving=True), before))
text_box = ImageChops.difference(before, after).getbbox()
half = video_fx.reveal(before, after, bbox, "wipe", 0.3)
shown_part = ImageChops.difference(before, half).getbbox()
check("effects: a wipe follows the text, not its whole row",
      shown_part and text_box[0] - 8 <= shown_part[0] and shown_part[2] < text_box[2])
target = (500, 300, 700, 360)
far = (0, 0, 200, 120)
lazy = []
for style in video_beats.POINTERS:
    out = video_fx.pointer(after, style, target, 1.0, label="here")
    near = ImageChops.difference(out.crop((350, 150, 950, 520)), after.crop((350, 150, 950, 520))).getbbox()
    away = ImageChops.difference(out.crop(far), after.crop(far)).getbbox()
    if not near or (away and style != "spotlight"):
        lazy.append(style)
for effect in ("pulse", "color", "box", "underline"):
    out = video_fx.emphasis(after, effect, target, 0.5)
    if ImageChops.difference(out.crop((480, 280, 720, 380)), after.crop((480, 280, 720, 380))).getbbox() is None:
        lazy.append(effect)
check(f"pointers and emphasis draw at their target only {lazy}", not lazy)
check("pointers: an arrow starts where it is told (the mascot's hand)",
      ImageChops.difference(video_fx.pointer(after, "arrow", target, 1.0, source=(1100, 650)).crop((1080, 630, 1120, 670)),
                            after.crop((1080, 630, 1120, 670))).getbbox() is not None)

header = scene("Header", diagram_type="packet_header",
               header_fields=["Source port:16", "Destination port:16", "Sequence number:32"])
anchors = {}
png = video_tools.make_scene_diagram(header, 1, anchors)
from PIL import Image as _I  # noqa: E402
pw, ph = _I.open(png).size
check(f"anchors: a header diagram gives the box of every field {list(anchors)}",
      set(anchors) == {"Source port", "Destination port", "Sequence number"}
      and all(0 <= a < c <= pw and 0 <= b < d <= ph for a, b, c, d in anchors.values()))
seq = {}
video_tools.make_scene_diagram(scene("S", diagram_type="sequence", sequence_participants=["A", "B"],
                                     sequence_messages=["A -> B: hi"]), 2, seq)
topo = {}
video_tools.make_scene_diagram(scene("T", diagram_type="topology", topology_dot="graph { PC1 -- Router; }"), 3, topo)
check(f"anchors: sequence diagrams and graphs give theirs too {list(seq)} {list(topo)}",
      {"A", "B", "message 1"} <= set(seq) and {"PC1", "Router"} <= set(topo))
anim = video_tools.make_scene_animation(scene("W", diagram_type="anim_sliding_window", window_total=5, window_size=2))
check("anchors: animations give theirs, and a moving window follows its time",
      "packet 3" in anim[3] and anim[3]["window"](0.0) != anim[3]["window"](6.0))
check("anchors: scene_steps offers Gemini the graph's node names",
      "Router" in video_beats.scene_steps(scene("T", diagram_type="topology",
                                                topology_dot="graph { PC1 -- Router; }"))["anchors"])

video_tools.text_to_speech = timed_voice
pointed = header.model_copy(update={
    "narration": "This is the TCP header. Now look here at the sequence number. That is all.",
    "beats": [beat("This is the TCP header."),
              beat("Now look here at the sequence number.", point_at="Sequence number", on_word="here",
                   effect="circle"),
              beat("That is all.")]})
words = timed_voice(pointed.narration, Path("x.mp3"))
here = video_beats.word_time(pointed.narration, words, 1, "here")
out = Path("videos") / "pointed.mp4"
video_tools._render([pointed], out)
settings.save({"video_quality": "light"})       # no zoom: the same pixels before and after
out_light = Path("videos") / "pointed_light.mp4"
video_tools._render([pointed], out_light)
settings.save({"video_quality": "normal"})
_, lay = video_tools.draw_slide("Header", [], 1, 1, None, png)
x0, y0 = lay["picture"][:2]
sc = lay["picture_scale"]
a, b, c, d = anchors["Sequence number"]
ring = (int(x0 + a * sc) - 30, int(y0 + b * sc) - 30, int(x0 + c * sc) + 30, int(y0 + d * sc) + 30)
reds = lambda img: sum(1 for r, g, bl in img.crop(ring).getdata() if r > 180 and g < 110 and bl < 110)
oranges = lambda img: sum(1 for r, g, bl in img.crop(ring).getdata() if r > 200 and 90 < g < 190 and bl < 90)
starts = video_beats.sentence_times(pointed.narration, words)[1][1]
check(f"pointers: a header field gets a box when its sentence starts ({starts:.2f} s), not before",
      oranges(frame_at(out_light, starts - 0.25)) < 30 and oranges(frame_at(out_light, here + 0.8)) > 200)
check("pointers: a highlighted field gets no circle or arrow as well (a box OR an arrow, never both)",
      reds(frame_at(out_light, here + 0.8)) < 30)
end_of = video_beats.sentence_times(pointed.narration, words)[1][2]
check("pointers: the box goes away after its sentence", oranges(frame_at(out_light, end_of + 0.3 + 0.5)) < 30)
check("pointers: also with the slow zoom (Normal quality)", oranges(frame_at(out, here + 0.8)) > 200)

leaving = scene("Leaving", bullets=["Old way: 3 steps", "New way: 120 packets"]).model_copy(update={
    "narration": "First the old way. Then the new way. Done.",
    "beats": [beat("First the old way.", 0, effect="fade_out"), beat("Then the new way.", 1, effect="count_up"),
              beat("Done.")]})
lw = timed_voice(leaving.narration, Path("x.mp3"))
lt = video_beats.sentence_times(leaving.narration, lw)
settings.save({"video_quality": "light"})
out = Path("videos") / "leaving.mp4"
video_tools._render([leaving], out)
settings.save({"video_quality": "normal"})
_, ll = video_tools.draw_slide("Leaving", leaving.bullets, 1, 1, None)
b1 = tuple(int(v) for v in ll["bullet 1"])
b2 = tuple(int(v) for v in ll["bullet 2"])
plain = lambda img, box: len(set(img.crop(box).getdata())) < 40      # (video noise on an empty box)
check("effects: a bullet with fade_out leaves when the next sentence starts",
      not plain(frame_at(out, lt[1][1] - 0.1), b1) and plain(frame_at(out, lt[1][1] + 0.8), b1))
mid_count, final = frame_at(out, lt[1][1] + 0.35), frame_at(out, lt[2][1])
check("effects: count_up shows a number on its way up, then the real one",
      not plain(mid_count, b2) and ImageChops.difference(mid_count.crop(b2), final.crop(b2)).getbbox() is not None)
video_tools.text_to_speech = silent_voice

# ---- C5: captions ----
video_tools.text_to_speech = timed_voice
settings.save({"captions": True})
cap_scenes = [scene("Captions one", "The first scene talks. It has two sentences."),
              scene("Captions two", "Now the second scene. Here is its last line.")]
out = Path("videos") / "captioned.mp4"
cap_rendered = video_tools._render(cap_scenes, out)
srt = out.with_suffix(".srt").read_text(encoding="utf-8")
entries = re.findall(r"(\d\d):(\d\d):(\d\d),(\d{3}) --> .*\n(.+)", srt)
starts = {text: int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000 for h, m, sec, ms, text in entries}
check(f"captions: one caption per sentence, saved as .srt next to the video ({len(entries)})",
      len(entries) == 4 and "Here is its last line." in starts)
w2 = timed_voice(cap_scenes[1].narration, Path("x.mp3"))
expected = cap_rendered["scene_starts"][1] + video_beats.sentence_times(cap_scenes[1].narration, w2)[1][1]
check(f"captions: a caption starts with its sentence, after the scenes before it "
      f"({starts['Here is its last line.']:.2f} ~ {expected:.2f} s)", abs(starts["Here is its last line."] - expected) < 0.1)
bottom = (300, 640, 980, 715)
light_text = lambda img: sum(1 for px in img.crop(bottom).getdata() if min(px) > 225)
with_caps = frame_at(out, starts["Here is its last line."] + 0.3)
settings.save({"captions": False})
out2 = Path("videos") / "uncaptioned.mp4"
video_tools._render(cap_scenes, out2)
settings.save({"captions": True})
check(f"captions: burnt into the picture, and off when the setting is off "
      f"({light_text(with_caps)} vs {light_text(frame_at(out2, starts['Here is its last line.'] + 0.3))})",
      light_text(with_caps) > 150 and light_text(frame_at(out2, starts["Here is its last line."] + 0.3)) < 30
      and not out2.with_suffix(".srt").exists())
video_tools.text_to_speech = silent_voice
untimed = video_tools.scene_captions(scene("U", "One two three four. Five six."), Path("nowhere.mp4"))
check(f"captions: without timing, sentences are spread over the voice by their words {untimed}",
      len(untimed) == 2 and untimed[0][1] == 0 and untimed[0][2] == untimed[1][1])
real_concat, real_xfade = video_tools._concat, video_tools._xfade_args
video_tools._xfade_args = lambda names, lengths, out_file, srt=None: real_xfade(
    names, lengths, out_file, "missing.srt" if srt else None)
video_tools._concat = lambda clips, out_file, tmp, srt=None: real_concat(clips, out_file, tmp,
                                                                        "missing.srt" if srt else None)
out3 = Path("videos") / "caption_fail.mp4"
video_tools._render(cap_scenes, out3)
video_tools._concat, video_tools._xfade_args = real_concat, real_xfade
check("captions: if they cannot be burnt in, the video is made without them",
      out3.exists() and abs(binaries.media_seconds(out3) - binaries.media_seconds(out2)) < 0.15)

# ---- D1 and D2: the talking mascot ----
import mascot  # noqa: E402

look_now = settings.get("look")


def changed(a, b):
    return ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox() is not None


settings.save({"mascot": True, "captions": False})
check("mascot: its pictures are there and it is on by default", mascot.available() and mascot.enabled())
real_folder = mascot.FOLDER
mascot.FOLDER = Path("no_such_folder")
mascot.info.cache_clear()
check("mascot: without its pictures the videos are made without it", not mascot.enabled())
mascot.FOLDER = real_folder
mascot.info.cache_clear()

tone = Path(tempfile.mkdtemp()) / "tone.mp3"
binaries.run_ffmpeg(["-f", "lavfi", "-i", "sine=frequency=300:sample_rate=24000", "-t", "1.5", "-af",
                     "volume='if(lt(mod(t,0.5),0.25),1,0)':eval=frame", "-c:a", "libmp3lame", str(tone)])
line = mascot.Timeline(6.0, tone, lambda t: "calm", seed=1)
talking = line.mouths[: int(1.5 * mascot.FPS)]
check(f"mascot: the mouth opens and closes with the voice ({''.join(m[0] for m in talking)})",
      "open" in talking and "closed" in talking and set(line.mouths[int(1.6 * mascot.FPS):]) == {"closed"})
check("mascot: it bobs while talking only",
      any(line.bob(n / mascot.FPS) for n in range(len(talking))) and not any(line.bob(t / 10) for t in range(17, 60)))
gaps = sorted(line.blinks)
starts = [n for n in gaps if n - 1 not in line.blinks]
check(f"mascot: it blinks every 3 to 5 seconds, briefly ({[round(n / mascot.FPS, 2) for n in starts]})",
      starts and all(3 * mascot.FPS - 1 <= b - a <= 5 * mascot.FPS + 1 for a, b in zip([0] + starts, starts))
      and len(gaps) <= len(starts) * 2)
light = mascot.Timeline(6.0, tone, lambda t: "calm", seed=1, light=True)
check("mascot: in Light quality it only blinks", set(light.mouths) == {"closed"} and light.blinks == line.blinks)
moods = {m: mascot.picture(mood=m) for m in mascot.info()["moods"]}
check("mascot: every mood looks different",
      len({im.tobytes() for im in moods.values()}) == len(moods) and moods["calm"].size == (mascot.STRIP,) * 2)
x0, y0 = mascot.place()
up, left = mascot.arm_for((300, 150)), mascot.arm_for((300, y0 + 150))
tip = mascot.hand_tip(up)
check(f"mascot: it points up-left or left, and its hand is in its corner ({up}, {left}, {tip})",
      up == "point_up_left" and left == "point_left" and mascot.hand_tip("arm_rest") is None
      and x0 <= tip[0] <= 1280 and y0 <= tip[1] <= 720)
own_look, drawn = settings.look(), {}
for name in mascot.info()["looks"]:
    settings.save({"look": name})
    settings._look_cache[0] = 0.0
    drawn[name] = mascot.picture(mood="happy").tobytes()
settings.save({"look": own_look})
settings._look_cache[0] = 0.0
check(f"mascot: it has its own colours in every look ({len(drawn)})", len(set(drawn.values())) == len(drawn) == len(settings.LOOKS))

wide_png = Path(tempfile.mkdtemp()) / "wide.png"
Image.new("RGB", (2400, 500), "navy").save(wide_png)
_, plain = video_tools.draw_slide("Room", [], 1, 1, None, wide_png)
settings.save({"mascot": False})
_, wide = video_tools.draw_slide("Room", [], 1, 1, None, wide_png)
settings.save({"mascot": True})
check(f"mascot: pictures leave room for it in the corner ({plain['picture'][2]} < {wide['picture'][2]})",
      plain["picture"][2] <= mascot.place()[0] + 20 < wide["picture"][2])

video_tools.text_to_speech = timed_voice
mt = scene("Mascot", bullets=["Client sends SYN", "Server answers SYN-ACK"]).model_copy(update={
    "narration": "The client sends a SYN. Look here at the answer. Done.",
    "beats": [beat("The client sends a SYN.", 0, mood="happy"),
              beat("Look here at the answer.", 1, point_at="bullet 2", on_word="here", effect="arrow",
                   mood="surprised"),
              beat("Done.", effect="check")]})
mw = timed_voice(mt.narration, Path("x.mp3"))
here = video_beats.word_time(mt.narration, mw, 1, "here")
for quality in ("light", "normal"):
    settings.save({"video_quality": quality})
    out = Path("videos") / f"mascot_{quality}.mp4"
    video_tools._render([mt], out)
settings.save({"video_quality": "light"})
off = Path("videos") / "mascot_off.mp4"
settings.save({"mascot": False})
video_tools._render([mt], off)
settings.save({"mascot": True, "video_quality": "normal"})
corner = (x0 + 40, y0 + 40, 1270, 715)
light_v = Path("videos") / "mascot_light.mp4"
check("mascot: it stands in the corner of the video, and not when it is off",
      changed(frame_at(light_v, 1.0).crop(corner), frame_at(off, 1.0).crop(corner)))
hand = video_tools.mascot.hand_tip(mascot.arm_for((400, 400)))
orange = lambda img, pt: sum(1 for r, g, b in img.crop((int(pt[0]) - 70, int(pt[1]) - 50, int(pt[0]),
                                                          int(pt[1]) + 10)).getdata() if r > 200 and 90 < g < 190 and b < 90)
check(f"mascot: the arrow comes from its hand at the word 'here' ({here:.2f} s)",
      orange(frame_at(light_v, here + 0.8), hand) > 40 and orange(frame_at(light_v, here - 0.3), hand) < 10)
calm_before = frame_at(light_v, here - 0.3).crop(corner)
check("mascot: its arm and mood change while it points", changed(calm_before, frame_at(light_v, here + 0.8).crop(corner)))
real_write = mascot.Timeline.write
mascot.Timeline.write = lambda self, folder: (_ for _ in ()).throw(OSError("no pictures today"))
broken = Path("videos") / "mascot_broken.mp4"
settings.save({"look": "aero" if look_now != "aero" else "classic"})   # not from the cache
video_tools._render([mt], broken)
settings.save({"look": look_now})
settings._look_cache[0] = 0.0
mascot.Timeline.write = real_write
check("mascot: if it cannot be drawn, the scene is made without it", broken.exists()
      and abs(binaries.media_seconds(broken) - binaries.media_seconds(light_v)) < 0.3)
video_tools.text_to_speech = silent_voice
settings.save({"captions": True})

# ---- E1: real lecture slides ----
import knowledge  # noqa: E402
import slide_images  # noqa: E402
import video_rules  # noqa: E402
from PIL import ImageDraw  # noqa: E402

settings.save({"mascot": False})
slide_images.MATERIALS.mkdir(parents=True, exist_ok=True)
pages = []
for k in range(3):
    page = Image.new("RGB", (1280, 720), "white")
    ImageDraw.Draw(page).rectangle([700, 100, 1240, 680], fill=(220, 20, 20) if k == 1 else "white")
    ImageDraw.Draw(page).text((60, 60), f"Lecture page {k + 1}", fill="black")
    pages.append(page)
pages[0].save(slide_images.MATERIALS / "lecture.pdf", save_all=True, append_images=pages[1:])
cs = scene("A slide", diagram_type="course_slide", slide_file="lecture.pdf", slide_number=2)
check("slides: a slide of a lecture file can be shown", video_rules.picture_problems(cs) == [])
wrong_slides = [cs.model_copy(update=u) for u in ({"slide_file": "missing.pdf"}, {"slide_number": 9},
                                                  {"slide_zoom": [0.5, 0.5, 0.4, 1]})]
check("slides: a missing file, a slide that does not exist or a wrong zoom is a picture problem",
      all(video_rules.picture_problems(w) for w in wrong_slides))
other = cs.model_copy(update={"slide_number": 3})
check("slides: two different slides are two different pictures",
      not [p for p in video_rules.check_storyboard(board(cs, other)) if p[1] == video_rules.PICTURE])
safe = video_rules.make_safe(board(wrong_slides[0]), video_rules.check_storyboard(board(wrong_slides[0])))
check("slides: a slide that cannot be shown becomes bullets", safe.scenes[0].diagram_type == "none")
red = lambda img: sum(1 for r, g, b in img.convert("RGB").getdata() if r > 180 and g < 80 and b < 80)
whole = Image.open(video_tools.make_scene_diagram(cs, 1))
part = Image.open(video_tools.make_scene_diagram(cs.model_copy(update={"slide_zoom": [0.5, 0, 1, 1]}), 2))
check(f"slides: the slide is drawn, and a zoom shows only its part ({whole.size} -> {part.size})",
      red(whole) > 0 and part.width < whole.width * 0.6 and red(part) / (part.width * part.height)
      > 1.5 * red(whole) / (whole.width * whole.height))
out = Path("videos") / "course_slide.mp4"
video_tools._render([cs], out)
shown = frame_at(out, 0.5)
check("slides: the slide is in the video", red(shown) > 5000)
broken_slide = cs.model_copy(update={"slide_file": "gone.pdf", "title": "A slide that is gone"})
out = Path("videos") / "course_slide_gone.mp4"
video_tools._render([broken_slide], out)
check("slides: if the slide cannot be drawn when the video is made, the bullets are shown",
      out.exists() and red(frame_at(out, 0.5)) < 100)
real_search = knowledge.search
knowledge.search = lambda text, groups: [
    ("slides", "Three-way   handshake figure", {"source": "Chapter 3.pptx", "location": "slide 14"}),
    ("slides", "Old notes", {"source": "notes.docx", "location": "page 2"}),
    ("slides", "Header", {"source": "ch3.pdf", "location": "page 7"})]
listed = video_tools.course_slides("TCP")
knowledge.search = real_search
check(f"slides: Gemini is offered the matching slides of PowerPoint and PDF files {listed}",
      listed == [("Chapter 3.pptx", 14, "Three-way handshake figure"), ("ch3.pdf", 7, "Header")]
      and 'slide_file "Chapter 3.pptx", slide_number 14' in video_tools._slides_text(listed)
      and "never use it" in video_tools._slides_text([]))

# ---- E2: intro and end cards, "Pause and think", recap checklist, progress dots ----
import video_cards  # noqa: E402

settings.save({"mascot": False, "look": "aero"})
settings._look_cache[0] = 0.0
two, _ = video_tools.draw_slide("Dots", ["a point"], 2, 4, None)
three_of_4, _ = video_tools.draw_slide("Dots", ["a point"], 3, 4, None)
dots = ImageChops.difference(two, three_of_4).getbbox()
check(f"dots: the progress dots show how far the video is {dots}", dots and dots[0] > 1100 and dots[1] > 640)
recap = ["SYN opens it", "SYN-ACK answers", "ACK confirms"]
none_ticked, lay = video_tools.draw_slide("Recap", recap, 4, 4, None, shown=set())
one_ticked, _ = video_tools.draw_slide("Recap", recap, 4, 4, None, shown={0})
tick = ImageChops.difference(none_ticked, one_ticked).getbbox()
not_last, _ = video_tools.draw_slide("Recap", recap, 3, 4, None, shown=set())
check(f"recap: the last scene is a checklist, its text shown, a tick appears when said {tick}",
      tick and tick[2] < 130 and lay["bullet 1"][2] < 500
      and ImageChops.difference(none_ticked.crop((130, 230, 900, 420)), not_last.crop((130, 230, 900, 420))).getbbox())
intro, intro_len = video_cards.intro_frames("A title", 4, "aero")
think = video_cards.think_frames("Why three messages?", "Both sides agree on numbers.", 2.0, "aero")
count_box = (440, 300, 760, 560)
counts = [think(t).crop(count_box) for t in (2.2, 3.2, 4.2)]
check("think: the countdown shows 3, 2, 1, then the answer",
      ImageChops.difference(think(1.0).crop(count_box), counts[0]).getbbox()
      and ImageChops.difference(counts[0], counts[1]).getbbox() and ImageChops.difference(counts[1], counts[2]).getbbox()
      and ImageChops.difference(think(5.5), think(4.9)).getbbox())
check("cards: the intro fades in, then holds still",
      ImageChops.difference(intro(0.1), intro(1.0)).getbbox() and not ImageChops.difference(intro(1.0), intro(2.0)).getbbox())
ok_board = board(scene("One")).model_copy(update={"think_question": "Why is TCP reliable?",
                                                  "think_answer": "It numbers and acknowledges every byte."})
check("think: a good question is kept, an empty or too long one is dropped",
      video_rules.safe_question(ok_board).think_question
      and not video_rules.safe_question(ok_board.model_copy(update={"think_answer": ""})).think_question
      and not video_rules.safe_question(ok_board.model_copy(update={"think_answer": "word " * 60})).think_question)

voiced = []
video_tools.text_to_speech = lambda text, out: (voiced.append(text), tone_voice(text, out))
extras = {"title": "Cards test", "question": "Why three messages?", "answer": "Both sides agree on numbers."}
settings.save({"captions": True})
out = Path("videos") / "cards.mp4"
video_tools._render([scene("Cards one"), scene("Cards two")], out, extras=extras)
srt = out.with_suffix(".srt").read_text(encoding="utf-8")
length = binaries.media_seconds(out)
asked = [v for v in voiced if v.startswith(("Pause and think", "Here's the answer"))]
check(f"cards: intro, the scenes, the question with its countdown, the end ({length:.1f} s)",
      len(asked) == 2 and length > video_cards.INTRO + video_cards.END + 2 * 1.2 + video_cards.COUNTDOWN)
check("cards: the question and its answer are captions too",
      "Pause and think. Why three messages?" in srt and "Here's the answer. Both sides agree on numbers." in srt)
first = frame_at(out, 1.2)
check("cards: the video starts with its title card", ImageChops.difference(first, intro(1.2)).getbbox() is None
      or sum(ImageChops.difference(first, intro(1.2)).convert("L").getdata()) < 1280 * 720 * 4)
voiced.clear()
video_tools._render([scene("Cards one"), scene("Cards two")], out, extras=extras)
check(f"cards: the question card is kept like a scene ({voiced})", voiced == [])
real_think = video_cards.think_frames
video_cards.think_frames = lambda *a: (_ for _ in ()).throw(ValueError("broken card"))
out2 = Path("videos") / "cards_broken.mp4"
video_tools._render([scene("Cards one"), scene("Cards two")], out2,
                    extras={**extras, "question": "Another question?"})
video_cards.think_frames = real_think
check("cards: a card that cannot be made is left out",
      out2.exists() and binaries.media_seconds(out2) < length - video_cards.COUNTDOWN)
old_script = Path("videos") / "old.json"
old_script.write_text(json.dumps({"video_title": "Old", "scenes": [scene("Old one").model_dump(
    exclude={"slide_file", "slide_number", "slide_zoom", "beats"})]}), encoding="utf-8")
check("cards: a script from before still redraws", "saved_to" in video_tools.redraw_video(old_script))
video_tools.text_to_speech = silent_voice

# ---- F1: approve the plan first ----
settings.save({"mascot": False, "captions": False, "ask_before_video": None})
check("plan: 'Ask before making a video' is on by default", settings.ask_before_video())
planned = board(scene("Plan one"), scene("Plan two", diagram_type="course_slide", slide_file="lecture.pdf",
                                         slide_number=2), scene("Plan three")).model_copy(
    update={"video_title": "Planned video", "think_question": "Why plan?", "think_answer": "To approve it first."})
given(planned)
before_videos = set(Path("videos").glob("*.mp4"))
shown_plans = []
video_tools._show_plan = shown_plans.append
answer = video_tools.create_video("planning", 3)
plan = answer.get("video_plan") or {}
check(f"plan: with the setting on, a plan comes back and no video is made ({list(answer)})",
      plan.get("draft_id") and set(Path("videos").glob("*.mp4")) == before_videos
      and (Path("videos") / "drafts" / f"{plan['draft_id']}.json").exists() and shown_plans == [plan])
check(f"plan: each scene says what it shows {[sc['picture'] for sc in plan.get('scenes', [])]}",
      [sc["picture"] for sc in plan["scenes"]] == ["bullets", "lecture slide 2 (lecture)", "bullets"]
      and plan["question"] == "Why plan?")
changed_board = planned.model_copy(update={"video_title": "Changed plan",
                                           "scenes": planned.scenes + [scene("Plan four")]})
video_tools._ask_json = lambda prompt, schema, what, **_: (video_tools.StoryboardDraft.model_validate(
    changed_board.model_dump()) if "add a fourth scene" in prompt and "Plan three" in prompt else None)
again = video_tools.change_video_plan(plan["draft_id"], "add a fourth scene")
check("plan: a change rewrites the plan, keeps its id and shows it again",
      again["video_plan"]["draft_id"] == plan["draft_id"] and again["video_plan"]["video_title"] == "Changed plan"
      and len(again["video_plan"]["scenes"]) == 4 and len(shown_plans) == 2)
failed = video_tools.change_video_plan(plan["draft_id"], "something Gemini cannot do")
check("plan: if the change fails, the plan stays as it was",
      "error" in failed and video_tools.load_draft(plan["draft_id"])[1].video_title == "Changed plan")
video_tools._ask_json = lambda prompt, schema, what, **_: None
forgot = video_tools.make_video_from_plan("abcdef123456")       # an id Gemini made up: named, with the plans that exist
check("plan: a made-up id is an error naming the real plan, not a switch to the newest one",
      "error" in forgot and "abcdef123456" in forgot["error"] and "planning" in forgot["error"]
      and video_tools.load_draft(plan["draft_id"]) is not None)
made = video_tools.make_video_from_plan(plan["draft_id"])       # the real id makes it
check("plan: the real id makes that plan's video and the plan is gone",
      made.get("saved_to") and Path(made["saved_to"]).exists() and made["video_title"] == "Changed plan"
      and video_tools.load_draft(plan["draft_id"]) is None)
check("plan: with no plan left, making one is an error, not a crash",
      "error" in video_tools.make_video_from_plan("abcdef123456"))
settings.save({"ask_before_video": False})
direct = video_tools.create_video("planning", 3)
settings.save({"ask_before_video": None})
check("plan: with the setting off, the video is made at once", direct.get("saved_to") and "video_plan" not in direct)

import agent  # noqa: E402
import history_store  # noqa: E402
import server  # noqa: E402

agent._media.plans = []
video_tools._show_plan = agent._record_plan
video_tools.plan_answer("aaaaaa111111", planned, "x")
check("plan: the tutor's answer carries the plan for the chat's storyboard card",
      agent._media.plans and agent._media.plans[0]["draft_id"] == "aaaaaa111111")
agent._media.plans = None
chat_id = history_store.create_chat()
video_tools._show_plan = lambda plan: None
draft = video_tools.plan_video("planning", 3)["draft_id"]
try:
    server.render_video(server.RenderRequest(chat_id=chat_id, draft_id="ffffff000000"))
    missing = False
except server.HTTPException as e:
    missing = e.status_code == 404
check("plan: Make video with a plan that is gone is a clear 404", missing)
job = server.render_video(server.RenderRequest(chat_id=chat_id, draft_id=draft))["job_id"]
done = server.result(job, wait=15)
while done["status"] == "working":
    done = server.result(job, wait=15)
saved = history_store.get_messages(chat_id)
check(f"plan: the Make video button makes the video and it is saved in the chat ({done.get('status')})",
      done["status"] == "done" and done["media"] and done["media"][0]["type"] == "video"
      and [m["text"] for m in saved][:1] == ["Make the video"] and saved[1]["media"] == done["media"])

# ---- F2: redo one scene ----
settings.save({"ask_before_video": False})
redo_board = board(scene("Redo one", "The first scene stays. It has two sentences."),
                   scene("Redo two", "The second scene is too hard. It will be redone."),
                   scene("Redo three", "The third scene stays too. That is all.")).model_copy(
    update={"video_title": "Redo test video"})
given(redo_board)
voiced = []
video_tools.text_to_speech = lambda text, out: (voiced.append(text), silent_voice(text, out))
first_video = Path(video_tools.create_video("redo", 3)["saved_to"])
simpler = scene("Redo two, simpler", "Here is the second scene again. Now it is simple.")
video_tools._ask_json = lambda prompt, schema, what, **_: (
    video_tools.OneScene(scene=video_tools.SceneDraft.model_validate(simpler.model_dump(exclude={"beats"})))
    if schema is video_tools.OneScene and "scene 2" in prompt and "make it simpler" in prompt else None)
voiced.clear()
redone = video_tools.redo_scene("", 2, "make it simpler")
video_tools._ask_json = lambda prompt, schema, what, **_: None
new_board = video_tools._load_script(Path(redone["saved_to"]).with_suffix(".json"))
check(f"redo: only the scene asked for is made again (voiced: {voiced})",
      voiced == [simpler.narration] and [s.title for s in new_board.scenes] == ["Redo one", "Redo two, simpler",
                                                                               "Redo three"])
check("redo: the new video is saved next to the old one, which is kept",
      Path(redone["saved_to"]).exists() and first_video.exists() and Path(redone["saved_to"]) != first_video
      and Path(redone["saved_to"]).name.startswith("Redo_test_video_"))
check("redo: a video can be found by its title words",
      video_tools.find_video_script("redo test video") is not None
      and video_tools.find_video_script("no such words at all") is not None)
check("redo: a scene number that does not exist is an error, not a crash",
      "error" in video_tools.redo_scene("", 9, "anything") and "error" in video_tools.redo_scene("", 1, "x"))
video_tools.text_to_speech = silent_voice

# ---- fixes after the plan: captions as written, the sliding window stays in the picture ----
tmp_srt = Path(tempfile.mkdtemp())
video_tools._write_srt([[("graph { A -- B } in C:\\path\\new", 0.0, 1.0)]], [0.0], tmp_srt)
check("captions: the saved .srt keeps the text as written",
      "graph { A -- B } in C:\\path\\new" in (tmp_srt / "captions.srt").read_text(encoding="utf-8"))
burned = (tmp_srt / "burn_captions.srt").read_text(encoding="utf-8")
check("captions: braces and backslashes are escaped for libass in the burned copy",
      "\\{ A -- B \\}" in burned and "\\\u2060n" in burned)
import animation_tools
grabbed = {}
real_finish = animation_tools._finish
animation_tools._finish = lambda name, fn, dur, steps=None, anchors=None: grabbed.update(fn=fn, dur=dur, anchors=anchors) or {}
animation_tools.animate_sliding_window(8, 4)
animation_tools._finish = real_finish
end_box = grabbed["anchors"]["window"](grabbed["dur"])
check(f"sliding window: at the end the window is still on the packets {[round(v) for v in end_box]}",
      end_box[2] <= 1280 - 60 and end_box[0] > 0)

settings.save({"captions": True})
shot = Path(tempfile.mkdtemp()) / "pic.png"
Image.new("RGB", (800, 600), "white").save(shot)
look_was = settings.get("look")
for look_name in ("classic", "aero"):
    settings.save({"look": look_name}); settings._look_cache[0] = 0.0
    _, lay = video_tools.draw_slide("Short title", [], 2, 4, None, diagram_png=str(shot))
    check(f"{look_name}: with captions the picture ends above them {lay['picture']}", lay["picture"][3] <= 620)
    check(f"{look_name}: the title's box is the title, not the whole top {lay['title']}", lay["title"][2] < 500)
settings.save({"look": look_was}); settings._look_cache[0] = 0.0

# ---- F3: scene buttons and thumbnails ----
settings.save({"ask_before_video": False, "video_quality": "light", "captions": False})
three_titles = board(scene("Starts one"), scene("Starts two"), scene("Starts three")).model_copy(
    update={"video_title": "Scene starts"})
given(three_titles)
since = time.time() - 1
made = Path(video_tools.create_video("starts", 3)["saved_to"])
data = json.loads(made.with_suffix(".json").read_text(encoding="utf-8"))
starts = data.get("scene_starts", [])
check(f"scenes: the script keeps where each scene starts {starts}",
      len(starts) == 3 and starts == sorted(starts) and video_cards.INTRO - 1 < starts[0] < video_cards.INTRO)
title_box = (60, 50, 900, 140)
for k in range(3):
    drawn_title = video_tools.draw_slide(f"Starts {['one', 'two', 'three'][k]}", ["one point", "another point"],
                                         k + 1, 3, None)[0].crop(title_box)
    shown = frame_at(made, starts[k] + 0.7).crop(title_box)
    if sum(ImageChops.difference(drawn_title, shown).convert("L").getdata()) > 1280 * 90 * 6:
        check(f"scenes: scene {k + 1} is shown at its start time", False)
        break
else:
    check("scenes: each scene is shown at its start time", True)
poster = made.with_suffix(".poster.jpg")
media = agent.media_from_paths([f"videos/{made.name}"])[0]
check(f"scenes: the chat gets the thumbnail and the scene buttons {list(media)}",
      poster.exists() and media.get("poster") == f"/files/videos/{poster.name}"
      and [sc["title"] for sc in media.get("scenes", [])] == ["Starts one", "Starts two", "Starts three"])
check("scenes: a thumbnail is not shown in the chat as a separate picture",
      not [f for f in agent.new_media_files(since) if f.endswith(".poster.jpg")])
redrawn = video_tools.redraw_video(made.with_suffix(".json"))
again_data = json.loads(made.with_suffix(".json").read_text(encoding="utf-8"))
check("scenes: a redrawn video keeps its scene times and thumbnail, and leaves nothing behind",
      redrawn["saved_to"] and again_data.get("scene_starts") and poster.exists()
      and not list(Path("videos").glob("*.redraw*")))
settings.save({"video_quality": "normal", "captions": True})

print("\nproblems:", ", ".join(problems) if problems else "none")
sys.exit(1 if problems else 0)
