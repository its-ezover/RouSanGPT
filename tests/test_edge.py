"""Edge cases: every figure kind with bad and extreme inputs, malformed Gemini
answers, the timing warp, a broken voice cache, races of the background preparing,
odd detail values and bad requests to the server. Nothing may crash, hang, show
"nan" or go backwards; a bad input gives a clear error.

    python tests/test_edge.py

No Gemini and no internet. Exit code 0 means every check passed.
"""
import atexit
import os
import random
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

DATA = tempfile.mkdtemp(prefix="rousangpt-edge-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import explainers  # noqa: F401  (registers the figure kinds)
import tts
import video_beats
import video_tools
import visual_kit as vk
from video_tools import Beat, Scene

REAL_ASK = video_tools._ask_json      # some checks below put a stand-in in its place

problems = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + (f"   [{info}]" if not ok and info else ""))
    if not ok:
        problems.append(name)


# ======== 1. every figure kind with bad and extreme inputs ========
GENERIC = [[], [""], ["abc"], ["0"], ["-5"], ["1"], ["99999999999"], ["1e400"], ["nan"], ["inf"], ["7"] * 40,
           ["🙂"], ["1,2,3"], ["0", "0", "0", "0", "0"], ["-1", "-1", "-1", "-1"], ["1.5", "2.5", "3.5"],
           ["10000", "10000", "10000", "10000"], ["a", "b", "c", "d", "e"], ["255.255.255.255/0"],
           ["2", "3"], ["3", "2"], ["100", "1"], ["1", "100"], ["HELLO WORLD", "KEY"], ["x" * 500, "y" * 200]]
SPECIFIC = {
    "caesar": [["", "3"], ["abc", "-29"], ["ZZZ", "26"], ["Hello, World! 123", "3"], ["a" * 300, "5"]],
    "vigenere": [["hello", ""], ["hello", "123"], ["", "key"], ["a" * 200, "k"]],
    "playfair": [["", "key"], ["xxxx", "monarchy"], ["jjjj", "j"], ["a", "a"], ["balloon", "!!!"]],
    "rail_fence": [["hello", "1"], ["hello", "100"], ["hello", "0"], ["a", "2"]],
    "row_transposition": [["hello", "1"], ["hello", "11"], ["hello", "4312567890123"], ["attack", "abc"]],
    "vernam": [["", "1010"], ["hi", ""], ["hello", "k"], ["a" * 100, "b"]],
    "gcd": [["0", "0"], ["5", "0"], ["0", "5"], ["-12", "18"], ["2**40", "3"], ["1000000007", "998244353"],
            ["1", "1"], ["10" * 30, "7"]],
    "extended_euclid": [["0", "5"], ["6", "9"], ["1", "1"], ["17", "1"]],
    "modular_inverse": [["6", "9"], ["0", "7"], ["3", "1"], ["3", "0"], ["-3", "7"]],
    "modular_power": [["2", "0", "7"], ["0", "0", "7"], ["2", "10", "1"], ["2", "10", "0"], ["2", "-1", "7"],
                      ["3", "1000000", "1000000007"], ["5", "99999999999999999999", "13"]],
    "miller_rabin": [["1", "2"], ["2", "2"], ["4", "3"], ["561", "2"], ["1000000007", "2"], ["29", "29"],
                     ["29", "1"], ["0", "2"]],
    "chinese_remainder": [["1, 2", "4, 6"], ["1", "5"], ["", ""], ["1, 2, 3", "3, 5"], ["0, 0", "3, 5"],
                          ["1, 1, 1, 1, 1, 1, 1, 1", "3, 5, 7, 11, 13, 17, 19, 23"]],
    "longest_prefix_match": [["1.1.1.1", "2.0.0.0/8:0"], ["1.1.1.1", "default:0"], ["300.1.1.1", "default:0"],
                             ["1.1.1.1", "1.1.1.0/33:0"], ["1.1.1.1"], ["1.1.1.1", "2.2.2.2"],
                             ["1.1.1.1", "default:"], ["1.1.1.1", ":5"], ["10.0.0.1", "10.0.0.0/8", "default:3"]]
        + [["1.1.1.1"] + [f"1.1.{k}.0/24:{k}" for k in range(30)] + ["default:9"]],
    "router_architecture": [["1"], ["5"], ["3", "0", "1"], ["3", "1", "4"], ["x"], ["2", "2", "2"]],
    "ip_address": [["10.0.0.1/0"], ["10.0.0.1/32"], ["10.0.0.1/31"], ["10.0.0.1"], ["10.0.0.1/33"], ["1.2.3/8"]],
    "ip_fragmentation": [["20", "1500", "20", "1"], ["1500", "1500", "20", "1"], ["100000", "68", "20", "1"],
                         ["4000", "20", "20", "1"], ["4000", "1500", "0", "1"], ["4000", "1500", "60", "1"]],
    "crc": [["", "1001"], ["1101", "1"], ["1101", "10"], ["1" * 64, "1011"], ["1201", "1001"], ["0000", "1001"]],
    "tcp_congestion": [["1", "1", "", "reno"], ["8", "40", "", "tahoe"], ["8", "15", "1:timeout", "reno"],
                       ["8", "15", "99:3dup", "reno"], ["0", "15", "", "reno"], ["64", "100", "", "reno"],
                       ["8", "15", "9:3dup, 9:timeout", "reno"], ["8", "15", "garbage", "reno"]],
    "go_back_n": [["1", "1", "0"], ["4", "9", "-1"], ["4", "9", "99"], ["10", "30", "2"], ["4", "1", "0"],
                  ["0", "5", "1"]],
    "selective_repeat": [["1", "1", "0"], ["4", "9", "-1"], ["4", "9", "8"], ["10", "30", "2"], ["0", "5", "1"]],
    "stop_and_wait": [["0", "1e9", "30", "3"], ["8000", "0", "30", "3"], ["8000", "1e9", "0", "3"],
                      ["8000", "1e9", "30", "0"], ["8000", "1e9", "30", "100000"], ["1", "1", "1", "1"]],
    "aloha": [["0"], ["1"], ["10000"], ["-1"]],
    "switch_learning": [[], ["A->B"], ["A->A"], ["A->B, B->A, C->A, A->C, D->E, E->D, F->A, A->F, G->H, H->G"]],
    "end_to_end_delay": [["0", "0", "0", "0"], ["1500", "1e9", "1000", "0"], ["1", "1", "1", "100"]],
    "packet_vs_circuit": [["1", "0.1", "1", "0.1"], ["1", "0.1", "10000", "0.1"], ["1", "0", "35", "0.1"],
                          ["1", "1", "35", "0.1"], ["0", "0.1", "35", "0.1"]],
    "http_response_time": [["0", "0", "0", "0"], ["10", "10", "100", "1"], ["10", "10", "0", "1000"]],
    "tcp_rtt": [["", "100", "5", "0.125", "0.25"], ["120", "100", "5", "0", "0"], ["120", "100", "5", "1", "1"],
                ["120", "100", "5", "2", "-1"]],
    "encapsulation": [["x"], ["a", "b", "c", "d", "e", "f"]],
}

negatives = []
slow, crashes, bad_text, draw_fail, steps_mismatch, scene_fail, accepted = [], [], [], [], [], [], 0
NUMBAD = re.compile(r"\bnan\b|\binf\b|e\+\d{2,}|None\b|\[\]|\{\}", re.IGNORECASE)
for kind in sorted(vk.KINDS):
    for inputs in GENERIC + SPECIFIC.get(kind, []):
        tag = f"{kind}{inputs if len(str(inputs)) < 70 else str(inputs)[:70] + '...'}"
        t = time.time()
        try:
            v = vk.build(kind, inputs)
        except (ValueError, ZeroDivisionError, OverflowError) as e:
            if time.time() - t > 2: slow.append((tag, round(time.time() - t, 1)))
            if not str(e).strip(): crashes.append((tag, "empty error message"))
            continue
        except Exception as e:
            crashes.append((tag, f"{type(e).__name__}: {e}"[:150])); continue
        if time.time() - t > 2: slow.append((tag, round(time.time() - t, 1)))
        accepted += 1
        texts = [str(x) for x in (v.get("step_texts") or [])] + [str(v.get("result", ""))]
        for x in texts:
            if NUMBAD.search(x): bad_text.append((tag, x[:140])); break
        if re.search(r"(?<![\w.])-\d", str(v.get("result", ""))) and kind not in ("extended_euclid", "modular_inverse", "modular_power"):   # a^-1 is right
            negatives.append((tag, str(v["result"])[:120]))
        if len(v.get("step_texts") or []) != v["steps"]:
            steps_mismatch.append((tag, len(v.get("step_texts") or []), v["steps"]))
        if v["steps"] > 60: slow.append((tag, f"{v['steps']} steps"))
        th = vk.LIGHT
        try:
            for cur in list(range(min(v["steps"], 80))) + [None]:
                img, d = vk.canvas(v["title"], th)
                v["draw"](d, th, cur)
        except Exception as e:
            draw_fail.append((tag, f"cur={cur}: {type(e).__name__}: {e}"[:150]))
        try:
            sc = video_tools.Scene.model_validate({**video_tools._BLANK_SCENE, "title": "t", "bullets": ["b"],
                "narration": "n.", "diagram_type": "anim_explainer", "explainer_kind": kind, "explainer_inputs": inputs})
            for det in ("quick", "normal", "detailed"):
                info = video_beats.scene_steps(sc, det)
                assert len(info["steps"]) == len(info["frames"]) <= video_beats.DETAILS[det]["max_steps"], info
                assert info["frames"] == sorted(info["frames"]), info["frames"]
                video_beats.beats_prompt("t", [sc], det)
        except Exception as e:
            scene_fail.append((tag, f"{type(e).__name__}: {e}"[:150]))


check(f"figures: {accepted} accepted inputs, bad ones refused with a message, no crash", not crashes, crashes[:3])
check("figures: no figure takes more than 2 s", not [s for s in slow if not str(s[1]).endswith("steps")], slow[:3])
check("figures: no nan, inf or None in what is said", not bad_text, bad_text[:3])
check("figures: every step of every accepted figure draws", not draw_fail, draw_fail[:3])
check("figures: every step has its words", not steps_mismatch, steps_mismatch[:3])
check("figures: steps of a scene fit every detail level", not scene_fail, scene_fail[:3])
check("figures: no impossible negative results", not negatives, negatives[:3])


# ======== 2. beats, timing, voice cache, preparing ========
def scene(**f):
    return Scene.model_validate({**video_tools._BLANK_SCENE, "title": "t", "bullets": ["b"], "narration": "n.",
                                 "diagram_type": "none", **f})

rnd = random.Random(7)
WORDS = ["the", "sender", "packet", "ACK", "window", "slides", "3", "is", "lost", "🙂", "", "  ", "UDP", "reliable"]
def rsentence():
    k = rnd.choice([0, 1, 3, 8, 40, 300])
    s = " ".join(rnd.choice(WORDS) for _ in range(k))
    return s + rnd.choice(["", ".", "?", "!", ". Then more.", "...", " e.g. this", "\n\nnext"])

gbn = scene(diagram_type="anim_explainer", explainer_kind="go_back_n", explainer_inputs=["4", "9", "2"])
none = scene()
bad_fig = scene(diagram_type="anim_explainer", explainer_kind="gcd", explainer_inputs=["abc"])
unknown = scene(diagram_type="anim_explainer", explainer_kind="not_a_kind", explainer_inputs=[])

# ---- A. random beats never crash clean_beats, and what comes out is usable ----
crash, broken = [], []
for trial in range(3000):
    sc = rnd.choice([gbn, none, bad_fig, unknown])
    n = rnd.choice([0, 1, 5, 12, 30, 40])
    beats = [Beat(sentence=rsentence(), step=rnd.choice([-5, -1, 0, 1, 2, 3, 7, 11, 99, 10**9]),
                  mood=rnd.choice(["calm", "happy", "??", ""]), point_at=rnd.choice(["", "x", "Sender"]),
                  on_word=rnd.choice(["", "packet", "zzz"]), effect=rnd.choice(["", "pulse", "boom"]))
             for _ in range(n)]
    if trial % 3 == 0:          # sorted steps, the likely shape
        beats = sorted(beats, key=lambda b: b.step)
    try:
        for det in ("quick", "normal", "detailed", None, "bogus"):
            out = video_beats.clean_beats(sc, beats, det)
            video_beats.thin(sc, beats, det)
            video_beats.unnumbered(beats)
            if out is None: continue
            steps = [b.step for b in out if b.step >= 0]
            nsteps = len(video_beats.scene_steps(sc, det)["steps"])
            if steps != sorted(set(steps)) or any(b.step >= nsteps for b in out) \
                    or any(len(video_beats.split_sentences(b.sentence)) != 1 or b.sentence[-1] not in ".!?" for b in out) \
                    or any(b.mood not in video_beats.MOODS for b in out):
                broken.append((trial, det, [(b.step, b.sentence[:30]) for b in out][:5]))
    except Exception as e:
        crash.append((trial, f"{type(e).__name__}: {e}"[:200], traceback.format_exc().splitlines()[-3]))
check(f"beats: 3000 random answers x 5 detail values never crash clean_beats ({len(crash)})", not crash, crash[:3])
check(f"beats: every accepted answer is usable (steps in order, one sentence each) ({len(broken)})", not broken, broken[:3])

# ---- B. the warp never goes backwards and stays inside the animation ----
bad = []
for trial in range(4000):
    natural = rnd.choice([0.0, 0.001, 0.5, 3.0, 40.0])
    k = rnd.randint(0, 8)
    reals = sorted(rnd.uniform(0, 60) for _ in range(k)); anims = sorted(rnd.uniform(0, (natural or 1) * 1.2) for _ in range(k))
    if trial % 4 == 0:     # nearly equal anchors
        anims = [a + j * 1e-4 for j, a in enumerate([anims[0]] * k)] if k else anims
    end = rnd.choice([0.0, 1.0, 30.0, 90.0])
    try:
        at = video_beats.warp(list(zip(reals, anims)), natural, end)
        prev = -1e9
        for j in range(1000):
            t = j * 0.1
            a = at(t)
            if a < prev - 1e-9 or a < -1e-9 or a > natural + 1e-9:
                bad.append((trial, t, prev, a, natural)); break
            prev = a
    except Exception as e:
        bad.append((trial, repr(e)))
check(f"warp: 4000 random timings never go backwards or past the end ({len(bad)})", not bad, bad[:3])
check("anchors: odd inputs give None, not a crash", all(video_beats.step_anchors(*a) is None for a in [
    ([], [], [1.0]), ([Beat(sentence="a.", step=0, mood="calm", point_at="", on_word="", effect="")], [], [1.0]),
    ([Beat(sentence="a.", step=5, mood="calm", point_at="", on_word="", effect="")], [("a.", 0, 1)], [1.0]),
    ([Beat(sentence="a.", step=0, mood="calm", point_at="", on_word="", effect="")], [("a.", 0, 1)], [1.0], [9])]))

# ---- C. scenes whose figure cannot be built ----
for sc, name in [(bad_fig, "bad inputs"), (unknown, "unknown kind")]:
    try:
        info = video_beats.scene_steps(sc, "detailed")
        video_beats.beats_prompt("t", [sc], "detailed"); video_beats.picture_name(sc)
        video_beats.built_in_video(sc, "detailed")
        check(f"scene: a figure with {name} has no steps and no crash", info["steps"] == [])
    except Exception as e:
        check(f"scene: a figure with {name} has no steps and no crash", False, repr(e)[:150])

# ---- D. detail values ----
for v in [None, "", "DETAILED", "garbage", 5, "quick ", [], "normal"]:
    try:
        lv = video_beats.detail_level(v)
        check(f"detail: {v!r} -> {lv}", lv in video_beats.DETAILS)
    except Exception as e:
        check(f"detail: {v!r}", False, repr(e))

# ---- E. voice cache: broken files never break a video ----
calls = []
def synth(text, out_path, voices, rate="+0%", words=None):
    calls.append(text)
    if "FAIL" in text: raise RuntimeError("no internet")
    Path(out_path).write_bytes(b"mp3data")
    if words is not None: words.extend([("w", 0.0, 0.5)])
_real_synth = tts.synthesize
tts.synthesize = synth
vd = video_tools._voice_dir()
w = video_tools.text_to_speech("Cache me.", Path(DATA) / "a.mp3")
key = video_tools._voice_key("Cache me.")
(vd / f"{key}.json").write_text("{not json", encoding="utf-8")
w2 = video_tools.text_to_speech("Cache me.", Path(DATA) / "b.mp3")
check("voice: a broken word-times file is spoken again", len(calls) == 2 and w2 == [("w", 0.0, 0.5)])
(vd / f"{key}.mp3").unlink()
video_tools.text_to_speech("Cache me.", Path(DATA) / "c.mp3")
check("voice: a missing MP3 is spoken again", len(calls) == 3 and (Path(DATA) / "c.mp3").read_bytes() == b"mp3data")
(vd / f"{key}.mp3").write_bytes(b"")
video_tools.text_to_speech("Cache me.", Path(DATA) / "d.mp3")
check("voice: an empty kept MP3 is not used", (Path(DATA) / "d.mp3").read_bytes() == b"mp3data", (Path(DATA) / "d.mp3").read_bytes())
errors = []
def failing(o):
    try: video_tools.text_to_speech("FAIL now.", o)
    except RuntimeError as e: errors.append(str(e))
ts = [threading.Thread(target=failing, args=(Path(DATA) / f"f{k}.mp3",)) for k in range(4)]
[t.start() for t in ts]; [t.join(30) for t in ts]
check(f"voice: when speaking fails, everyone waiting gets the error, nobody hangs ({len(errors)} of 4)",
      len(errors) == 4 and not any(t.is_alive() for t in ts))
tts.synthesize = _real_synth          # the checks below test the real speech path again
check("voice: a failed text is not kept", not (vd / f"{video_tools._voice_key('FAIL now.')}.mp3").exists())
check("voice: empty text is not spoken early", video_tools.warm_voice("") is None and video_tools.warm_voice("   ") is None)

# ---- F. background preparing: changes, failures, races ----
taught = [Beat(sentence=s, step=st, mood="calm", point_at="", on_word="", effect="") for s, st in [
    ("Here are the client and the server.", -1), ("First the client sends a SYN.", 0),
    ("The server answers with a SYN-ACK.", 1), ("Then the client sends the ACK.", 2)]]
three = scene(diagram_type="anim_message_exchange", sequence_participants=["Client", "Server"],
              sequence_messages=["Client -> Server: SYN", "Server -> Client: SYN-ACK", "Client -> Server: ACK"])
asked, gate, mode = [], threading.Event(), {"fail": False, "slow": 0}
def ask(prompt, schema, what, **_):
    asked.append(what)
    time.sleep(mode["slow"])
    if mode["fail"]: return None
    return video_tools.BeatsAnswer(scenes=[video_tools.SceneBeats(number=1, beats=taught)])
video_tools._ask_json = ask
video_tools.PREPARE_EARLY = True
plan = video_tools.Storyboard(video_title="v", scenes=[three, none], detail="detailed")

# F1: preparing fails (no internet): Make video asks again, only for what is missing
mode["fail"] = True
d1 = video_tools.save_draft("TCP", plan)
video_tools.prepare_draft(d1).result(timeout=60)
mode["fail"] = False; asked.clear()
got = video_tools._ready_prepared(d1, plan, "detailed")
made = {}
video_tools._render = lambda scenes, out, on_status=None, extras=None: made.setdefault("scenes", scenes) or {}
video_tools._save_script = lambda *a, **k: None
try:
    r = video_tools._make_from_board("TCP", plan, None, "detailed", prepared=got)
    check(f"prepare: after a failed preparing, Make video asks again for the scenes without beats ({asked})",
          asked and made.get("scenes") and made["scenes"][0].beats)
except Exception:
    check("prepare: after a failed preparing, Make video asks again", False, traceback.format_exc()[-300:])

# F2: the plan changes while it is being prepared: the old job is not used for the new plan
mode["slow"] = 1.0; asked.clear()
d2 = video_tools.save_draft("TCP", plan)
j1 = video_tools.prepare_draft(d2)
new = plan.model_copy(update={"scenes": [three.model_copy(update={"title": "Changed"}), none]})
video_tools.save_draft("TCP", new, d2)
j2 = video_tools.prepare_draft(d2)
check("prepare: a change while preparing starts a new job", j2 is not j1)
got = video_tools._ready_prepared(d2, new, "detailed")
check("prepare: Make video gets the changed plan, not the old one",
      got is not None and got.scenes[0].title == "Changed")
j1.result(timeout=60)
old = video_tools._read_prepared(d2, "detailed")
check("prepare: the late old job does not overwrite the new plan's prepared file",
      old is None or old[0] == video_tools._plan_key(new, "detailed"), old and old[2].scenes[0].title)
mode["slow"] = 0

# F3: corrupt prepared file
d3 = video_tools.save_draft("TCP", plan)
video_tools._prepared_path(d3, "detailed").write_text("garbage{", encoding="utf-8")
check("prepare: a corrupt prepared file is ignored", video_tools._read_prepared(d3, "detailed") is None)
video_tools._PREP.clear()
check("prepare: a corrupt prepared file is not used by Make video",
      video_tools._ready_prepared(d3, plan, "detailed") is None)
# F4: the prepare job raises
real_add = video_tools.add_beats
video_tools.add_beats = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
d4 = video_tools.save_draft("TCP", plan)
j = video_tools.prepare_draft(d4)
try: j.result(timeout=30)
except Exception: pass
check("prepare: a crash while preparing gives None (the video is then made the usual way)",
      video_tools._ready_prepared(d4, plan, "detailed") is None)
video_tools.add_beats = real_add
# F5: odd detail values and deleted drafts
for v in ["", None, "garbage", "QUICK"]:
    try:
        j = video_tools.prepare_draft(d3, v)
        check(f"prepare: detail {v!r} does not crash", True)
    except Exception as e:
        check(f"prepare: detail {v!r} does not crash", False, repr(e))
video_tools._draft_file(d3).unlink()
check("prepare: a deleted plan prepares nothing", video_tools.prepare_draft(d3) is None)
check("render: a deleted plan gives a clear message", "error" in video_tools.render_draft(d3))
check("prepare: a strange id does not crash", video_tools.prepare_draft("../../etc") is None)


# ======== 2b. found in the live runs ========
import httpx  # noqa: E402

import animation_tools  # noqa: E402
import gemini_client  # noqa: E402
import gemini_models  # noqa: E402
import tool_choice  # noqa: E402

# no internet: one clear message, no model is blamed (paused), no waiting through every model
tried = []


def offline_call(model):
    tried.append(model)
    raise httpx.ConnectError("[WinError 10061] No connection could be made")


try:
    gemini_client.across_models(["m1", "m2", "m3"], offline_call)
    said = ""
except ConnectionError as e:
    said = str(e)
check("offline: a clear 'is the internet working?' message", "internet" in said and said == gemini_client.OFFLINE)
check(f"offline: it stops at the first model ({tried})", tried == ["m1"])
check("offline: no model is paused for it", gemini_models._pause(httpx.ConnectError("x"))[0] == 0
      and gemini_models._pause(httpx.ConnectTimeout("timed out"))[0] == 0)
check("offline: busy is still busy", gemini_client.is_busy(TimeoutError("timed out"))
      and not gemini_client.is_offline(TimeoutError("timed out")))
asked_models = []


class Offline:
    class models:
        @staticmethod
        def generate_content(model, **_):
            asked_models.append(model)
            raise httpx.ConnectError("getaddrinfo failed")


real_client, real_fast = video_tools.client, video_tools.fast_client
video_tools.client = video_tools.fast_client = Offline()
check("offline: a video request gives up at once", REAL_ASK("p", video_tools.BeatsAnswer, "x") is None
      and len(asked_models) == 1)
video_tools.client, video_tools.fast_client = real_client, real_fast

# numbers too big for an animation: the AI is told, so it does not claim them
animation_tools._CAPTURE = []
said = animation_tools.animate_sliding_window(50, 20)
check("simplified: window 20 with 50 packets is said to be shown as window 6 with 12",
      "window 20 with 50 packets" in said.get("simplified", "") and "window 6 with 12" in said["simplified"])
check("simplified: numbers that fit say nothing", "simplified" not in animation_tools.animate_sliding_window(10, 4))
animation_tools._CAPTURE = None

# a video request must call a video tool (a plan written as text has no Make video button)
for q in ["Make a 3-scene video about UDP.", "make a video", "اعمل فيديو عن DNS", "can you make me a short video on RSA?"]:
    check(f"tools: {q!r} needs a video tool", "create_video" in tool_choice.needed(q))
for q in ["what is a video codec?", "I watched a video about TCP, explain it"]:
    check(f"tools: {q!r} does not", "create_video" not in tool_choice.needed(q))

# a plan is never made in the same answer that shows it; "make it" later finds it
video_tools.PREPARE_EARLY = False
token = video_tools.NEW_PLANS.set(set())
fresh = video_tools.save_draft("UDP", video_tools.Storyboard(video_title="v", scenes=[]))
said = video_tools.make_video_from_plan(fresh)
check("plans: not made in the answer that shows them", "not seen this plan" in said.get("error", ""))
said = video_tools.make_video_from_plan("made-up-id")
check("plans: a made-up id names the real plan instead of silently using it",
      "not found" in said.get("error", "") and "UDP" in said.get("error", ""))
check("plans: the error gives the plan's id, so the plan can be used", f"(id {fresh})" in said.get("error", ""))
_many = [video_tools.save_draft(f"Topic number {i} with a long name " * 2, video_tools.Storyboard(video_title="v", scenes=[]))
         for i in range(12)]
said = video_tools.make_video_from_plan("made-up-id")["error"]
_ids_shown = re.findall(r"\(id ([a-f0-9]+)\)", said)
check("plans: with many plans, every id shown is whole (none cut off)",
      _ids_shown and all(video_tools.load_draft(i) for i in _ids_shown) and "older" in said)
for _d in _many:
    video_tools._draft_file(_d).unlink(missing_ok=True)
video_tools.NEW_PLANS.reset(token)
video_tools._prepared_path(fresh, "detailed").write_text("{}", encoding="utf-8")
check("plans: the prepared file is not a plan of its own", video_tools.load_draft(fresh)[0] == "UDP")

# changing a plan keeps the scenes the student did not mention
def sc(title, kind="none"):
    return scene(title=title, diagram_type=kind)


before = [sc("Welcome to RSA"), sc("Calculating Modulus and Totient"), sc("Encrypting"), sc("Summary of RSA")]
after = [sc("Welcome to RSA"), sc("Calculating Modulus and Totient", "flowchart"), sc("Encrypting")]
kept = video_tools._keep_untouched(before, after, "remove the summary scene and use the Normal detail level")
check("change: 'remove the summary' leaves scene 2 as it was", [x.diagram_type for x in kept] == ["none"] * 3
      and len(kept) == 3)
asked = video_tools._keep_untouched(before, after, "use a flowchart in scene 2")
check("change: the scene asked for is changed", asked[1].diagram_type == "flowchart")
named = video_tools._keep_untouched(before, after, "show the totient as a flowchart")
check("change: a scene named by its title is changed", named[1].diagram_type == "flowchart")
second = video_tools._keep_untouched(before, after, "make the second scene a flowchart")
check("change: 'the second scene' is changed", second[1].diagram_type == "flowchart")
whole = video_tools._keep_untouched(before, after, "use more pictures in all scenes")
check("change: a change of the whole video changes every scene", whole[1].diagram_type == "flowchart")

# ======== crashes are reported, not swallowed as quality decisions ========
import contextlib
import io
import topic_scope
import video_rules

_real_steps, _real_stems = video_beats.scene_steps, topic_scope.section_stems


def _boom_scene(scene, detail=None):
    raise ValueError("the drawing broke")


def _boom_stems(*a, **k):
    raise RuntimeError("the scope broke")


video_beats.scene_steps = _boom_scene
_buf = io.StringIO()
with contextlib.redirect_stdout(_buf):
    video_rules._picture_text(video_tools.Scene.model_validate(
        {**video_tools._BLANK_SCENE, "title": "t", "diagram_type": "explainer", "explainer_kind": "matrix"}))
video_beats.scene_steps = _real_steps
check("a scene-steps crash is reported with its reason (not passed silently)",
      "could not be computed" in _buf.getvalue() and "the drawing broke" in _buf.getvalue())

topic_scope.section_stems = _boom_stems
_buf2 = io.StringIO()
with contextlib.redirect_stdout(_buf2):
    out = video_rules.unrelated_beats(None, "TCP")
topic_scope.section_stems = _real_stems
check("a topic-stems crash is reported and the check skips itself visibly",
      out == [] and "could not be computed" in _buf2.getvalue() and "the scope broke" in _buf2.getvalue())

# ======== 3. bad requests to the server ========
video_tools.PREPARE_EARLY = False
from fastapi.testclient import TestClient

import server

video_tools.PREPARE_EARLY = False
c = TestClient(server.app, raise_server_exceptions=False, base_url="http://127.0.0.1:8765")
def expect(name, r, codes):
    ok = r.status_code in codes
    print(("PASS  " if ok else "FAIL  ") + f"{name} -> {r.status_code} {r.text[:90]}")
    if not ok:
        problems.append(name)
d = video_tools.save_draft("TCP", video_tools.Storyboard(video_title="v", scenes=[]))
for body, codes, name in [
    ({}, {422}, "prepare: no body fields"),
    ({"draft_id": "nope"}, {404}, "prepare: unknown plan"),
    ({"draft_id": "../../settings"}, {404}, "prepare: path in id"),
    ({"draft_id": "a" * 10000}, {404}, "prepare: huge id"),
    ({"draft_id": d, "detail": "ultra"}, {400}, "prepare: unknown detail"),
    ({"draft_id": d, "detail": 5}, {400, 422}, "prepare: number detail"),
    ({"draft_id": d, "detail": None}, {200}, "prepare: no detail"),
    ({"draft_id": d, "detail": "quick"}, {200}, "prepare: quick"),
    ({"draft_id": None}, {422}, "prepare: null id"),
]:
    expect(name, c.post("/api/video/prepare", json=body), codes)
expect("prepare: not JSON", c.post("/api/video/prepare", content=b"{oops", headers={"content-type": "application/json"}), {422})
for body, codes, name in [
    ({"chat_id": "nochat", "draft_id": d}, {404}, "render: unknown chat"),
    ({"chat_id": "x", "draft_id": d, "detail": "ultra"}, {400, 404}, "render: bad detail"),
    ({}, {422}, "render: empty"),
]:
    expect(name, c.post("/api/video/render", json=body), codes)
for v, codes in [("ultra", {400}), ("", {400}), ("normal", {200}), (7, {400, 422})]:
    expect(f"settings: video_detail={v!r}", c.post("/api/settings", json={"video_detail": v}), codes)
s = c.get("/api/settings").json()
expect("settings: still normal after bad values", type("R", (), {"status_code": 200 if s.get("video_detail") == "normal" else 500, "text": str(s.get("video_detail"))})(), {200})
expect("result: unknown job", c.get("/api/result/zzz"), {404})
expect("result: huge wait", c.get("/api/result/zzz?wait=1e308"), {404})

# ---- ffmpeg cannot hang forever: a hung run becomes a clear error; every call is bounded ----
import binaries
import subprocess as _subprocess
import types

_real_ns = binaries.subprocess
binaries.subprocess = types.SimpleNamespace(run=lambda *a, **k: (_ for _ in ()).throw(
    _subprocess.TimeoutExpired("ffmpeg", k.get("timeout"))), TimeoutExpired=_subprocess.TimeoutExpired)
try:
    binaries.run_ffmpeg(["-version"], timeout=7)
    hung = ""
except RuntimeError as e:
    hung = str(e)
finally:
    binaries.subprocess = _real_ns
check("ffmpeg hang: stopped after the timeout, reported as a clear RuntimeError",
      "hung" in hung and "stopped after 7 s" in hung)

_seen = {}
_real_rf = binaries.run_ffmpeg
binaries.run_ffmpeg = lambda args, timeout=None, cwd=None: _seen.update(timeout=timeout, cwd=cwd)
video_tools._ffmpeg(["-version"])
binaries.run_ffmpeg = _real_rf
check("the main render path's ffmpeg calls carry a bound",
      _seen.get("timeout") == video_tools.FFMPEG_TIMEOUT and _seen["timeout"] > 0)

# the animation encoder cannot hang a job either: its wait is bounded, and a hung one is stopped
import subprocess as _sp
import types as _types


class _StubFrame:
    mode = "RGB"
    size = (animation_tools.W, animation_tools.H)

    def tobytes(self):
        return b"\x00" * (animation_tools.W * animation_tools.H * 3)


class _HungProc:
    def __init__(self):
        self.stdin = io.BytesIO()
        self.killed = False
        self.returncode = None

    def poll(self):
        return None

    def kill(self):
        self.killed = True
        self.returncode = -9

    def wait(self, timeout=None):
        return self.returncode


_hung = _HungProc()
_real_ns = animation_tools.subprocess
animation_tools.subprocess = _types.SimpleNamespace(Popen=lambda *a, **k: _hung, PIPE=_sp.PIPE, DEVNULL=_sp.DEVNULL)
_real_timeout = animation_tools.ANIMATION_TIMEOUT
animation_tools.ANIMATION_TIMEOUT = 0.3            # so the test does not wait for the real bound
try:
    animation_tools.render_video(lambda t: _StubFrame(), 0.1, Path("videos") / "hang_test.mp4")
    hung_msg = ""
except RuntimeError as e:
    hung_msg = str(e)
finally:
    animation_tools.subprocess = _real_ns
    animation_tools.ANIMATION_TIMEOUT = _real_timeout
check("a hung animation encoder is stopped and reported, not waited for forever",
      "hung" in hung_msg and _hung.killed)


class _StuckPipe:                                   # FFmpeg stopped reading: the next write blocks
    def __init__(self, proc):
        self.proc = proc

    def write(self, data):
        self.proc.freed.wait(10)                    # blocks until the process is killed
        raise BrokenPipeError

    def close(self):
        pass


class _StuckProc(_HungProc):
    def __init__(self):
        super().__init__()
        self.freed = threading.Event()
        self.stdin = _StuckPipe(self)

    def kill(self):
        super().kill()
        self.freed.set()


_stuck = _StuckProc()
animation_tools.subprocess = _types.SimpleNamespace(Popen=lambda *a, **k: _stuck, PIPE=_sp.PIPE, DEVNULL=_sp.DEVNULL)
animation_tools.ANIMATION_TIMEOUT = 0.3
_t0 = time.time()
try:
    animation_tools.render_video(lambda t: _StubFrame(), 0.1, Path("videos") / "stuck_test.mp4")
    stuck_msg = ""
except RuntimeError as e:
    stuck_msg = str(e)
finally:
    animation_tools.subprocess = _real_ns
    animation_tools.ANIMATION_TIMEOUT = _real_timeout
check("an encoder that stops reading frames (a write stuck on a full pipe) is stopped too",
      "hung" in stuck_msg and _stuck.killed and time.time() - _t0 < 5)

# cleaned-up old plans are reported, never deleted silently (O8)
_real_drafts, _real_voices, _real_clips = video_tools._drafts, video_tools._voice_dir, video_tools._cache_dir
folder = Path(tempfile.mkdtemp(prefix="rousangpt-clean-"))
video_tools._drafts = lambda: folder / "drafts"
video_tools._voice_dir = lambda: folder / "voices"
video_tools._cache_dir = lambda: folder / "cache"
for d in ("drafts", "voices", "cache"):
    (folder / d).mkdir(parents=True, exist_ok=True)
stale = folder / "drafts" / "abcdef123456.json"
stale.write_text("{}", encoding="utf-8")
past = time.time() - 40 * 86400
os.utime(stale, (past, past))
_buf = io.StringIO()
with contextlib.redirect_stdout(_buf):
    video_tools.clean_cache(days=30)
video_tools._drafts, video_tools._voice_dir, video_tools._cache_dir = _real_drafts, _real_voices, _real_clips
check("an expired plan is deleted AND its deletion is reported",
      not stale.exists() and "cleaned after 30 days unused" in _buf.getvalue() and "1 plans" in _buf.getvalue())

# the speech service cannot hang a video: every voice attempt is bounded (O2, verified bounded)
import asyncio as _asyncio
import types as _types

_real_save = tts._save


async def _stalled(*a, **k):
    await _asyncio.sleep(30)                 # a connection that never answers


tts._save = _stalled
tts.SPEAK_TIMEOUT = 0.2
try:
    tts.synthesize("hello there", Path(tempfile.mkdtemp()) / "x.mp3", ["en-US-AvaMultilingualNeural"])
    stalled_msg = ""
except RuntimeError as e:
    stalled_msg = str(e)
finally:
    tts._save = _real_save
    tts.SPEAK_TIMEOUT = 90
check("a stalled speech connection is stopped and reported, not waited for forever",
      "no answer from the speech service" in stalled_msg)

print("\nproblems: " + (", ".join(problems) if problems else "none"))
sys.exit(1 if problems else 0)
