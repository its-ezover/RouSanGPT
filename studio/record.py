"""Records the voices of the lessons, many at the same time. GitHub runs it (.github/workflows/voices.yml), because one
computer needs a night for all of them, and twenty need half an hour.

    python studio/record.py teacher --part 0 --of 20 --out new      the lessons whose words have no recording yet
    python studio/record.py packo   --part 0 --of 20 --out new      the lessons that Packo doesn't say himself yet
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import binaries  # noqa: E402
import course_map  # noqa: E402
import lesson_player as L  # noqa: E402
import natural_voice as teacher  # noqa: E402
import packo_voice  # noqa: E402
import spoken  # noqa: E402

RATE = teacher.RATE


def missing(who):
    """The lessons that need a recording. The labs don't get one: they have animations and text."""
    labs = {t["id"] for t in course_map.topics() if t["course"] in course_map.LABS}
    names = [n for n in (*L.every(), *L.every_more()) if n not in labs and not any(lab in n for lab in course_map.LABS)]
    if who == "teacher":
        return [n for n in names if L._voice(L.load(n)) is None]
    return [n for n in names if (L._voice(L.load(n)) or {}).get("voice") != packo_voice.NAME]


def shared(names, part, of):
    """The lessons of one computer: every computer gets about the same number of words."""
    piles = [[0, i, []] for i in range(of)]
    for size, name in sorted(((sum(len(b.get("say", "")) for s in L.load(n)["scenes"] for b in s["beats"]), n) for n in names), reverse=True):
        pile = min(piles)
        pile[0] += size
        pile[2].append(name)
    return piles[part][2]


# ---------- what the teacher has said already ----------
_said, _open = {}, {}


def old_sentences():
    """{a caption: where it is in the recordings of the teacher's voice}"""
    if not _said:
        for path in L.VOICE.glob("*.json"):
            voice = json.loads(path.read_text(encoding="utf-8"))
            if voice.get("voice") != teacher.VOICE:
                continue
            for scene in voice["scenes"]:
                for beat in scene["beats"]:
                    if beat["words"]:
                        _said.setdefault(" ".join(w[0] for w in beat["words"]), (path.with_suffix(".ogg"), scene, beat))
    return _said


def reference(text):
    """The teacher's recording of a caption, as packo_voice.speak wants it, or None."""
    if text not in old_sentences():
        return None
    path, scene, beat = old_sentences()[text]
    if path not in _open:
        _open.clear()
        raw = subprocess.run([binaries.require_tool("ffmpeg"), "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
        _open[path] = np.frombuffer(raw, dtype="<f4")
    a, b = beat["start"], beat["end"]
    sound = _open[path][int((scene["at"] + L.LEAD + a) * RATE):int((scene["at"] + L.LEAD + b) * RATE)]
    return sound, [[w, s - a, e - a] for w, s, e in beat["words"]], [[t - a, *shape] for t, *shape in scene.get("mouth") or [] if a - 1e-6 <= t <= b]


# ---------- a lesson in Packo's voice ----------
def record(topic, out):
    lesson, known, scenes, sounds, now = L.load(topic), set(), [], [], 0.0

    def quiet(seconds):
        nonlocal now
        sounds.append(np.zeros(int(seconds * RATE), np.float32))
        now += len(sounds[-1]) / RATE
    for scene in lesson["scenes"]:
        beats, mouth, begin = [], [], now
        quiet(L.LEAD)
        speech = now
        for beat in scene["beats"]:
            text, at, words = " ".join(beat.get("say", "").split()), now - speech, []
            if text:
                sound, words, lips = packo_voice.speak(text, known, reference(text))
                known |= {a for a in spoken.FIRST if re.search(rf"\b{a}\b", text)}
                words = [[w, round(s + at, 3), round(e + at, 3)] for w, s, e in words]
                sounds.append(sound.astype(np.float32))
                now += len(sound) / RATE
                mouth += [[round(t + at, 2), *shape] for t, *shape in lips] + [[round(now - speech, 2), 0, 0]]
            else:
                quiet(beat.get("wait", 1))
            beats.append({"start": round(at, 3), "end": round(now - speech, 3), "words": words})
            quiet(beat.get("pause", L.PAUSE))
        scenes.append({"at": round(begin, 3), "seconds": round(now - speech, 3), "beats": beats, "mouth": mouth or None})
        quiet(scene.get("tail", L.TAIL))
    whole = np.concatenate(sounds)
    subprocess.run([binaries.require_tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "-",
                    "-c:a", "libopus", "-b:a", "28k", "-ar", "48000", str(out / f"{topic}.ogg")], input=whole.astype("<f4").tobytes(), check=True)
    voice = {"key": L._key(lesson), "voice": packo_voice.NAME, "file": f"{topic}.ogg", "seconds": round(len(whole) / RATE, 3), "scenes": scenes}
    (out / f"{topic}.json").write_text(json.dumps(voice, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return voice


if __name__ == "__main__":
    ask = argparse.ArgumentParser()
    ask.add_argument("who", choices=["teacher", "packo"])
    ask.add_argument("--part", type=int, default=0)
    ask.add_argument("--of", type=int, default=1)
    ask.add_argument("--out", type=Path, default=L.VOICE)
    ask.add_argument("--only", nargs="*")
    want = ask.parse_args()
    want.out.mkdir(parents=True, exist_ok=True)
    if not teacher.available():
        teacher.install()
    begun, names = time.time(), want.only or shared(missing(want.who), want.part, want.of)
    print(len(names), "lessons", flush=True)
    for name in names:
        made = L.record(name, folder=want.out) if want.who == "teacher" else record(name, want.out)
        print(f"{name}: {made['seconds']:.0f} s of speech, {time.time() - begun:.0f} s so far", flush=True)
