"""A voice for the lessons that come without a recording.

Most lessons bring their voice with them (lesson_plans/live/voice). For the others, the app does what it always
did for its videos: it lets Microsoft's online voice (edge-tts, free, no account) read the sentences when the
lesson is opened, and keeps the sound in the student's data folder. So it takes a moment once, and never again.
Without the internet the natural voice does it, if it is installed. Without both, the lesson plays with captions.

    pieces("nat"), pieces("chapter-networks-3")   -> the lessons without a voice that this one is made of
    start(name)                                   -> begins in the background (and stops what is no longer wanted)
    state(name)                                   -> {"state": "working" | "ready" | "failed", "percent": 0-100}
"""
import re
import threading

import chapter_lessons
import lesson_player

_now = None                                  # the one that is being made: {"name", "state", "percent", "stop"}
_changing, _working = threading.Lock(), threading.Lock()


class _Stopped(Exception):
    """The student opened another lesson."""


def pieces(name):
    """The lessons without a voice that a topic, "full-topic" or "chapter-course-number" is made of."""
    long = re.fullmatch(r"(full|chapter)-([a-z0-9_]+?)(?:-(\d+))?", str(name))
    if not long:
        found = [lesson_player.ready(name)]
    else:
        made = chapter_lessons.full(long[2]) if long[1] == "full" else chapter_lessons.chapter(long[2], int(long[3] or 0))
        if not made:
            return []
        found = [made.get("first"), *(x for i in made["items"] for x in (i["lesson"], i["more"])), made.get("last")]
    return [x["topic"] for x in found if x and not x["voice"]]


def _sentences(topic):
    return sum(bool(b.get("say")) for s in lesson_player.load(topic)["scenes"] for b in s["beats"])


def _make(job, todo):
    import natural_voice
    topic = job["name"]
    with _working:                                             # (the one before stops at its next sentence)
        size, done, everything = {}, 0, 1

        def said(k, n):
            if job["stop"]:
                raise _Stopped
            job["percent"] = min(99, int(100 * (done + size[topic] * k / n) / everything))
        try:
            size = {t: _sentences(t) for t in todo}
            everything = max(1, sum(size.values()))
            for topic in todo:
                said(0, 1)
                try:
                    lesson_player.record(topic, folder=lesson_player.MADE, progress=said, online=True)
                except _Stopped:
                    raise
                except Exception as e:
                    if not natural_voice.available():
                        raise
                    print(f"  (the online voice failed, using the natural one: {str(e)[:120]})", flush=True)
                    lesson_player.record(topic, folder=lesson_player.MADE, progress=said)
                done += size[topic]
            job |= {"state": "ready", "percent": 100}
        except _Stopped:
            job["state"] = "stopped"
        except Exception as e:
            print(f"  (no voice for {topic}: {str(e)[:200]})", flush=True)
            job["state"] = "failed"


def start(name):
    """Begin to make the missing voice of a lesson or a chapter. Returns its state."""
    global _now
    with _changing:
        if _now and _now["name"] == name and _now["state"] == "working":
            return state(name)
        todo = pieces(name)
        if _now:
            _now["stop"] = True
        _now = {"name": name, "state": "working" if todo else "ready", "percent": 0 if todo else 100, "stop": False}
        if todo:
            threading.Thread(target=_make, args=(_now, todo), daemon=True, name="lesson-sound").start()
        return state(name)


def state(name):
    """How far it is."""
    job = _now
    if job and job["name"] == name:
        return {"state": job["state"], "percent": job["percent"]}
    return {"state": "stopped", "percent": 0}
