"""The voice of a lesson without a recording (lesson_sound.py): made with the online voice when the lesson is opened,
kept, and stopped when another lesson is opened. A stand-in plays Microsoft's service, so this needs no internet.

    python tests/test_lesson_sound.py
"""
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp(prefix="rousangpt-sound-")
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

import binaries  # noqa: E402
import chapter_lessons  # noqa: E402
import course_guide  # noqa: E402
import lesson_player  # noqa: E402
import lesson_sound  # noqa: E402
import natural_voice  # noqa: E402
import server  # noqa: E402

bad = 0


def check(name, ok, more=""):
    global bad
    bad += not ok
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else f"\n        got: {more}"))


# ---------- the stand-in ----------
TONE = Path(tempfile.mkdtemp()) / "tone.mp3"
subprocess.run([binaries.require_tool("ffmpeg"), "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=200:duration=30", "-b:a", "24k", str(TONE)], check=True)
asked, busy, most, online, slow = [], 0, 0, True, 0.0
counting = threading.Lock()


class Communicate:
    def __init__(self, text, voice, rate="+0%", boundary=""):
        self.text = text
        with counting:
            asked.append((text, voice, rate))

    async def stream(self):
        global busy, most
        import asyncio
        if not online:
            raise OSError("no internet")
        with counting:
            busy += 1
            most = max(most, busy)
        await asyncio.sleep(.01 + slow)
        with counting:
            busy -= 1
        yield {"type": "audio", "data": TONE.read_bytes()}
        for k, word in enumerate(self.text.split()):
            yield {"type": "WordBoundary", "offset": int(k * .3 * 1e7), "duration": int(.25 * 1e7), "text": word}


sys.modules["edge_tts"] = types.SimpleNamespace(Communicate=Communicate)
natural_voice.available = lambda: False


def wait(name, seconds=240):
    end, seen = time.time() + seconds, []
    while time.time() < end:
        now = lesson_sound.state(name)
        seen.append(now["percent"])
        if now["state"] != "working":
            return now["state"], seen
        time.sleep(.05)
    return "too slow", seen


# ---------- one lesson ----------
# Two lessons play the part of lessons without a recording, so this also works when all of them have one.
real = lesson_player.VOICE
empty = Path(tempfile.mkdtemp())
lesson_player.VOICE = empty
app = TestClient(server.app, base_url="http://127.0.0.1:8765")
topic, other = "nat", "ipv6"
check("a lesson without a recording is noticed", lesson_sound.pieces(topic) == [topic], lesson_sound.pieces(topic))
check("before it is asked for, nothing happens", app.get(f"/api/lesson-sound/{topic}").json() == {"state": "stopped", "percent": 0} and not asked)
first = app.post(f"/api/lesson-sound/{topic}").json()
check("opening it begins in the background", first["state"] == "working" and first["percent"] < 100, first)
end, seen = wait(topic)
check("the voice gets ready, and says how far it is", end == "ready" and seen == sorted(seen) and len(set(seen)) > 3, (end, seen[-5:]))
lesson = app.get(f"/api/lesson/{topic}").json()
voice, says = lesson["voice"], [b["say"] for s in lesson["scenes"] for b in s["beats"] if b.get("say")]
check("the lesson has its voice now", voice and voice["voice"] == "online" and len(voice["scenes"]) == len(lesson["scenes"]))
check("every sentence was said once, by the voice and at the speed of the videos", len(asked) == len(says) and {a[1:] for a in asked} == {("en-US-AvaMultilingualNeural", "-10%")}, (len(asked), len(says), {a[1:] for a in asked}))
check("some sentences at the same time, but never too many", 1 < most <= lesson_player.AT_ONCE, most)
lost = [(b["say"], " ".join(w[0] for w in v["words"])) for s, vs in zip(lesson["scenes"], voice["scenes"]) for b, v in zip(s["beats"], vs["beats"]) if b.get("say") and " ".join(w[0] for w in v["words"]) != " ".join(b["say"].split())]
check("the captions show every word", not lost, lost[:2])
order = [w[1] for vs in voice["scenes"] for v in vs["beats"] for w in v["words"][:1]]
check("no long silence behind a sentence", all(v["end"] - v["words"][-1][2] < .3 for vs in voice["scenes"] for v in vs["beats"] if v["words"]))
sound = app.get(f"/api/lesson-voice/{voice['file']}")
check("the page can play it", sound.status_code == 200 and len(sound.content) > 10000)
check("the list knows its real length", topic not in lesson_player.waiting() or lesson_player.seconds()[topic] == voice["seconds"])
n = len(asked)
check("the next time it is there at once", app.post(f"/api/lesson-sound/{topic}").json() == {"state": "ready", "percent": 100} and len(asked) == n)

# ---------- another lesson, and no internet ----------
slow = .2
lesson_sound.start(other)
time.sleep(.4)
lesson_sound.start("subnetting" if "subnetting" in lesson_player.every() else "dhcp")
name = lesson_sound._now["name"]
check("another lesson: the first one stops", lesson_sound.state(other)["state"] == "stopped", lesson_sound.state(other))
slow = 0.0
end, _ = wait(name)
check("and the new one gets its voice", end == "ready" and lesson_player.ready(name)["voice"] and not lesson_player.ready(other)["voice"], end)
online = False
lesson_sound.start(other)
end, _ = wait(other, 60)
check("no internet: it says so, and the lesson plays with captions", end == "failed" and lesson_player.ready(other)["voice"] is None, end)
natural_voice.available = lambda: True
said = []
real_record = lesson_player.record


def record(topic, folder, progress=None, online=False):
    said.append((topic, online))
    if online:
        raise RuntimeError("no internet")


lesson_player.record = record
lesson_sound.start(other)
end, _ = wait(other, 60)
check("no internet, but the natural voice is installed: that one speaks", end == "ready" and said == [(other, True), (other, False)], (end, said))
lesson_player.record, natural_voice.available, online = real_record, lambda: False, True

# ---------- a whole chapter ----------
course, number = "networks", next(h["chapter"] for c in course_guide.overview()["courses"] if c["course"] == "networks" for h in c["chapters"])
name = f"chapter-{course}-{number}"
need = lesson_sound.pieces(name)
have = [t["id"] for t in course_guide.topics() if t["course"] == course and t["chapter"] == number]
check("a chapter: all its topics, its opening and its end", set(have) <= set(need) and f"{chapter_lessons.FIRST}{course}_{number}" in need and chapter_lessons.LAST in need, need)
check("one topic with everything", lesson_sound.pieces("full-aes_subbytes")[0] == "aes_subbytes", lesson_sound.pieces("full-aes_subbytes"))
whole_lab = lesson_sound.pieces("chapter-infolab-0")
check("a whole lab", len(whole_lab) > 10, whole_lab)
check("something that doesn't exist", lesson_sound.pieces("chapter-networks-99") == [] == lesson_sound.pieces("nothing_like_this") and lesson_sound.start("nothing_like_this")["state"] == "ready")
lesson_sound._now["stop"] = True

lesson_player.VOICE = real
silent = [t for t in lesson_player.every() if lesson_player.ready(t)["voice"] is None]
check("with the recordings of the app, only the lessons on the list ask for a voice", set(silent) <= lesson_player.waiting(), silent[:5])
check("a lesson with a recording never asks", lesson_sound.start("aes_subbytes") == {"state": "ready", "percent": 100})

print("\n" + ("Everything is ok." if not bad else f"{bad} problems."))
sys.exit(bool(bad))
