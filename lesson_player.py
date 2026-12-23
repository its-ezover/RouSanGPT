"""The live lessons: one file per topic in lesson_plans/live/, drawn by web/player while the
voice talks.

A lesson file:
    {"topic": "go_back_n",            the topic's id in course_map.json
     "title": "Go-Back-N",
     "source": "Chapter 3, slides 47-58",
     "data": {"cwnd": ["tcp_cwnd", 8, 15, "8:3dup", "reno"]},     numbers from the calculators; "$cwnd" uses them
     "scenes": [{"title", "stage", "setup", "beats": [{"say", "do", "question"}], "continues"}],
     "mistake": "...", "check": {"question", "answer"}, "remember": ["..."]}
What a stage can do is in web/player/stages/*.js; docs/lessons.md explains how to write one. A topic
without a file gets a short lesson made of its animations (short_lessons.py).

    ids(), every()              -> the topics with a file of their own; every topic of the guide
    ready("go_back_n")          -> the lesson with its numbers and, when it is recorded, its voice
    problems(lesson)            -> what is wrong with a lesson file (tests/check_pictures.py draws it too)

For the author (needs the natural voice, see Settings > Voice):
    python lesson_player.py record go_back_n      records its voice: lesson_plans/live/voice/
    python lesson_player.py record                records every lesson that has no voice yet, or has changed
    python lesson_player.py check                 checks every lesson
"""
import hashlib
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import course_map
from app_paths import CODE_DIR, DATA_DIR

LIVE = CODE_DIR / "lesson_plans" / "live"
VOICE = LIVE / "voice"                  # recorded once, part of the app
MADE = DATA_DIR / "lesson_voice"        # made on this computer, for a lesson without a recording
AT_ONCE = 6                             # sentences that the online voice says at the same time
PAUSE = 0.45                            # the quiet moment after a beat
LEAD, TAIL = 0.5, 0.7                   # and before and after a scene: the same as in web/player/engine.js (a test checks it)
STAGES = ("network", "timeline", "packet", "wire", "bus", "board", "table", "hello", "talk", "terminal")


# ---------- numbers ----------
def _tcp_cwnd(ssthresh, rounds, events, variant="reno"):
    import net_visuals
    found = {int(r): "3dup" if k.startswith("3") else "timeout" for r, k in re.findall(r"(\d+):(3dup|timeout)", events)}
    return [int(v) for _, v, _ in net_visuals._cwnd_trace(ssthresh, rounds, found, variant)]


DATA = {"tcp_cwnd": _tcp_cwnd}


def _filled(value, data):
    """The value with every "$name" replaced by its data."""
    if isinstance(value, str) and value.startswith("$"):
        return data[value[1:]]
    if isinstance(value, list):
        return [_filled(v, data) for v in value]
    if isinstance(value, dict):
        return {k: _filled(v, data) for k, v in value.items()}
    return value


# ---------- the files ----------
def ids():
    """The topics with a lesson file of their own: the long lessons, in the order of the course."""
    have = {p.stem for p in LIVE.glob("*.json")} if LIVE.is_dir() else set()
    return [t["id"] for t in course_map.topics() if t["id"] in have]


@lru_cache(maxsize=64)
def _read(path, changed):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def every():
    """Every topic that has a lesson: all of the course guide."""
    import course_guide
    return [t["id"] for t in course_guide.topics()]


def every_more():
    """The second recordings: what a whole chapter says about the sections without an animation, and how it starts and ends."""
    import chapter_lessons
    return [name for name in chapter_lessons.extras() if load(name)]


@lru_cache(maxsize=None)
def _short(topic):
    import chapter_lessons
    import short_lessons
    return json.dumps(chapter_lessons.extra(topic) or short_lessons.lesson(topic))


def load(topic):
    """The lesson of a topic: its own file, or the short one made of its animations. None: no such topic."""
    if str(topic).startswith("own_"):                              # made by the AI on request
        import own_lessons
        return own_lessons.load(topic)
    own = written(topic)
    if own:
        import short_lessons
        return short_lessons.woven(own)
    return json.loads(_short(topic)) if re.fullmatch(r"[a-z0-9_]{1,60}", str(topic)) else None


def written(topic):
    """The lesson file of a topic, with its numbers worked out, or None."""
    if not re.fullmatch(r"[a-z0-9_]{1,60}", str(topic)):
        return None
    path = LIVE / f"{topic}.json"
    if not path.is_file():
        return None
    lesson = json.loads(json.dumps(_read(str(path), path.stat().st_mtime_ns)))
    data = {name: DATA[spec[0]](*spec[1:]) for name, spec in lesson.get("data", {}).items()}
    lesson["scenes"] = _filled(lesson["scenes"], data)
    lesson["topic"] = topic
    return lesson


def _key(lesson):
    """Changes when a word or a pause of the lesson changes: its recording no longer fits then."""
    said = [[s.get("tail", TAIL), *([b.get("say", ""), b.get("pause", PAUSE)] for b in s["beats"])] for s in lesson["scenes"]]
    return hashlib.sha256(json.dumps(said, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _voice(lesson):
    """Its recorded voice: {"key", "file", "seconds", "scenes": [{"at", "seconds", "beats", "mouth"}]}, or None."""
    for folder in (VOICE, MADE):
        path = folder / f"{lesson['topic']}.json"
        if path.is_file():
            voice = json.loads(path.read_text(encoding="utf-8"))
            if voice.get("key") == _key(lesson) and voice.get("file") and (folder / voice["file"]).is_file():
                return voice
    return None


def voice_file(name):
    """The path of a lesson's sound file, or None."""
    if not re.fullmatch(r"[a-z0-9_]{1,60}\.ogg", str(name)):
        return None
    return next((folder / name for folder in (VOICE, MADE) if (folder / name).is_file()), None)


def ready(topic):
    """A lesson as the player needs it, or None. Without a recording it is still complete: the
    player shows it with captions, at reading speed."""
    lesson = load(topic)
    if lesson is None:
        return None
    lesson["voice"] = _voice(lesson)
    entry = course_map.by_id(topic) or {}
    lesson["chapter"], lesson["course"] = entry.get("chapter"), entry.get("course")
    return lesson


def _reading(lesson):
    """How many seconds a lesson takes without a voice (animations and captions only)."""
    return sum(len(b.get("say", "").split()) for s in lesson["scenes"] for b in s["beats"]) / 2.4


@lru_cache(maxsize=4096)
def _reading_time(topic, changed):
    lesson = load(topic)
    return _reading(lesson) if lesson else 0


def card(topic):
    """What the chat and the course guide show of a lesson, or None: {"topic", "title", "source", "minutes"}."""
    lesson = load(topic)
    if lesson is None:
        return None
    voice = _voice(lesson)
    seconds = voice["seconds"] if voice else _reading(lesson)
    return {"topic": topic, "title": lesson["title"], "source": lesson.get("source", ""), "minutes": max(1, round(seconds / 60)), "short": bool(lesson.get("short")),
            **({"own": True} if lesson.get("own") else {})}


@lru_cache(maxsize=4096)
def _seconds(path, changed):
    return json.loads(Path(path).read_text(encoding="utf-8")).get("seconds", 0)


def seconds():
    """{topic: seconds} of all lessons that come with the app: of their recording, or of their captions if they have no voice."""
    listed = VOICE / "to_record.txt"
    changed = listed.stat().st_mtime_ns if listed.is_file() else 0
    made = {t: MADE / f"{t}.json" for t in waiting()}          # (the voice may have been made on this computer since)
    return {**{t: _seconds(str(p), p.stat().st_mtime_ns) if p.is_file() else _reading_time(t, changed) for t, p in made.items()}, **{p.stem: _seconds(str(p), p.stat().st_mtime_ns) for p in VOICE.glob("*.json")}}


def minutes():
    """{topic: minutes}, for the list of the course guide."""
    return {t: max(1, round(s / 60)) for t, s in seconds().items()}


# ---------- recording ----------
def caption_words(text, times):
    """[[what the caption shows, start, end]] with every word of the text. The voice says "it's" for "it is",
    and nothing for a dash: such a word belongs to the one before it."""
    out, tokens, j = [], text.split(), 0
    for written, start, end in times:
        k = j
        while k < len(tokens) and tokens[k] != written:
            k += 1
        silent = " ".join(tokens[j:k]) if k < len(tokens) else ""
        if silent and out:
            out[-1][0] += " " + silent
        out.append([f"{silent} {written}" if silent and not out else written, start, end])
        j = k + 1 if k < len(tokens) else j
    if out and tokens[j:]:
        out[-1][0] += " " + " ".join(tokens[j:])
    return out


def _online(text, rate, known=()):
    """A sentence from the online voice: (sound, None, [(written word, start, end)])."""
    import subprocess
    import tempfile
    from types import SimpleNamespace

    import numpy as np

    import binaries
    import tts
    import video_tools
    words = []
    with tempfile.TemporaryDirectory(prefix="rousangpt_voice_") as folder:
        path = Path(folder) / "voice.mp3"
        tts.synthesize(text, str(path), video_tools.VOICES, rate=video_tools.VOICE_RATE, words=words, who="online", known=known, bare=False)
        raw = subprocess.run([binaries.require_tool("ffmpeg"), "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(rate), "-"],
                             capture_output=True, timeout=120, check=True, **binaries.NO_WINDOW).stdout
    sound = np.frombuffer(raw, dtype="<f4").astype(np.float32)
    if words:                                                  # it leaves almost a second of silence behind every sentence
        sound = sound[:int((words[-1][2] + .2) * rate)]
    return sound, None, [(SimpleNamespace(written=w), s, e) for w, s, e in words]


def _all_online(lesson, rate, progress=None):
    """Every sentence of a lesson from the online voice, some at the same time: {(scene, beat): _online(...)}."""
    from concurrent.futures import ThreadPoolExecutor

    import spoken
    known, jobs, out = set(), {}, {}
    pool = ThreadPoolExecutor(max_workers=AT_ONCE)
    try:
        for k, scene in enumerate(lesson["scenes"]):
            for i, beat in enumerate(scene["beats"]):
                if beat.get("say"):
                    jobs[k, i] = pool.submit(_online, beat["say"], rate, frozenset(known))
                    known |= {a for a in spoken.FIRST if re.search(rf"\b{a}\b", beat["say"])}
        for at, job in jobs.items():
            out[at] = job.result()
            if progress:
                progress(len(out), len(jobs))
    finally:                                                   # stopped, or no internet: don't ask for the rest
        pool.shutdown(wait=True, cancel_futures=True)
    return out


def record(topic, folder=VOICE, voice=None, progress=None, online=False):
    """Say a lesson with the natural voice. One sound file, as long as the lesson itself: when it plays, its
    clock is the lesson's clock. With it the time of every word and mouth shape. online: with Microsoft's voice
    instead, for a computer without the natural one (then the mouth moves with the words, and progress counts sentences)."""
    import subprocess

    import numpy as np

    import binaries
    import natural_voice
    import spoken
    lesson, rate = load(topic), natural_voice.RATE
    folder.mkdir(parents=True, exist_ok=True)
    known, scenes, sounds, now = set(), [], [], 0.0            # now: where the sound file has come to
    ahead = _all_online(lesson, rate, progress) if online else {}

    def quiet(seconds):
        nonlocal now
        sounds.append(np.zeros(int(seconds * rate), dtype=np.float32))
        now += len(sounds[-1]) / rate

    for k, scene in enumerate(lesson["scenes"]):
        beats, lips, begin = [], [], now
        quiet(LEAD)
        speech = now                                           # the times in a scene count from its first word
        for i, beat in enumerate(scene["beats"]):
            text, at = beat.get("say", ""), now - speech
            if text:
                mouth = []
                sound, _, times = ahead.pop((k, i)) if online else natural_voice.speak(text, voice, known=known, mouth=mouth)
                known |= {a for a in spoken.FIRST if re.search(rf"\b{a}\b", text)}
                words = caption_words(text, [(w.written, round(s + at, 3), round(e + at, 3)) for w, s, e in times])
                lips += [(c, t + at) for c, t in mouth]
                sounds.append(sound)
                now += len(sound) / rate
            else:
                words = []
                quiet(beat.get("wait", 1))
            beats.append({"start": round(at, 3), "end": round(now - speech, 3), "words": words})
            quiet(beat.get("pause", PAUSE))
        scenes.append({"at": round(begin, 3), "seconds": round(now - speech, 3), "beats": beats, "mouth": natural_voice.mouth_track(lips) if lips else None})
        quiet(scene.get("tail", TAIL))
        if progress and not online:
            progress(k + 1, len(lesson["scenes"]))
    whole = np.concatenate(sounds)
    run = subprocess.run([binaries.require_tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1",
                          "-i", "-", "-c:a", "libopus", "-b:a", "28k", "-ar", "48000", str(folder / f"{topic}.ogg")],
                         input=whole.astype("<f4").tobytes(), capture_output=True, timeout=300, **binaries.NO_WINDOW)
    if run.returncode:
        raise RuntimeError(run.stderr.decode(errors="replace")[-300:])
    out = {"key": _key(lesson), "voice": "online" if online else voice or natural_voice.VOICE, "file": f"{topic}.ogg", "seconds": round(len(whole) / rate, 3), "scenes": scenes}
    part = folder / f"{topic}.part"                            # last, and in one step: a lesson is only "recorded" with a complete list
    part.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    part.replace(folder / f"{topic}.json")
    return out


def waiting():
    """The lessons whose words are newer than their recording, and that are known to play with captions only until
    somebody records them (the list is written by "python lesson_player.py waiting")."""
    path = VOICE / "to_record.txt"
    return set(path.read_text(encoding="utf-8").split()) if path.is_file() else set()


def set_aside():
    """Throw away the recordings that no longer fit their words, and write down which lessons wait for a new one."""
    names = [*every(), *every_more()]
    old = [n for n in names if _voice(load(n)) is None]
    for path in VOICE.iterdir():
        if path.suffix in (".ogg", ".json") and (path.stem in old or path.stem not in names):
            path.unlink()
    (VOICE / "to_record.txt").write_text("\n".join(old) + "\n" if old else "", encoding="utf-8")
    return old


# ---------- checks that need no browser ----------
_ACTION_AT = re.compile(r"^(@[^#+]*)?(?:#(\d+))?(?:\+(\d+(?:\.\d+)?))?$")


def _bare(word):
    return re.sub(r"[\W_]+", "", word.lower())


def problems(lesson):
    """What is wrong with a lesson, in words for its author. (tests/check_pictures.py also draws
    it and finds cut text, overlaps and pictures that stand still.)"""
    out, part = [], re.search(r"_more$|^chapter_", str(lesson.get("topic", "")))      # part: only a piece of a whole chapter
    for need in ("title", "scenes") if part else ("title", "source", "scenes", "remember", "check"):
        if not lesson.get(need):
            out.append(f'"{need}" is missing')
    if not part and not any(b.get("question") for s in lesson.get("scenes", []) for b in s["beats"]):
        out.append("there is no question to click")
    for k, scene in enumerate(lesson.get("scenes", []), 1):
        where = f"scene {k} ({scene.get('title', 'no title')})"
        if scene.get("stage") not in STAGES:
            out.append(f"{where}: unknown stage {scene.get('stage')!r}")
        for i, beat in enumerate(scene.get("beats", []), 1):
            said = [_bare(w) for w in beat.get("say", "").split()]
            if len(said) > 48:
                out.append(f"{where}, sentence {i}: {len(said)} words in one beat; split it")
            for action in beat.get("do", []):
                at = action[-1] if len(action) > 1 and isinstance(action[-1], str) and re.match(r"^(@.+|\+\d.*)$", action[-1]) else ""
                m = _ACTION_AT.match(at)
                if at and not m:
                    out.append(f"{where}, sentence {i}: cannot read {at!r}")
                elif at and m.group(1) and m.group(1) != "@end" and said.count(_bare(m.group(1))) < int(m.group(2) or 1):
                    out.append(f"{where}, sentence {i}: {at!r} is not said in {beat.get('say')!r}")
            q = beat.get("question")
            if q and not (2 <= len(q.get("choices", [])) <= 4 and 0 <= q.get("answer", -1) < len(q["choices"])
                          and all(c.get("text") and c.get("why") for c in q["choices"])):
                out.append(f"{where}, sentence {i}: a question needs 2 to 4 choices, each with a text and a why, and the number of the right one")
    return out


if __name__ == "__main__":
    what, names = (sys.argv[1:2] or ["check"])[0], sys.argv[2:] or [*every(), *every_more()]
    if what == "waiting":
        print(len(set_aside()), "lessons wait for their voice")
        sys.exit()
    if what == "record" and not sys.argv[2:]:
        names = [n for n in names if _voice(load(n)) is None]
    for name in names:
        if what == "record":
            made = record(name, progress=lambda k, n: print(f"  {name}: scene {k} of {n}", flush=True))
            print(f"{name}: {made['seconds']:.0f} s", flush=True)
        else:
            found = problems(load(name) or {})
            if not found and _voice(load(name)) is None:
                found = [f"its voice is not recorded, or a sentence has changed since: python lesson_player.py record {name}"]
            print(name, "ok" if not found else "\n   " + "\n   ".join(found))
