"""Save a live lesson as an MP4: the page draws every picture and sends it here, FFmpeg joins
the pictures with the lesson's voice.

    job = Export("go_back_n", fps=30, seconds=180)      (a whole chapter: also parts=, the pieces of its recordings)
    job.add([jpeg, jpeg, ...])     the next pictures, in order
    job.finish()                -> "lesson_go_back_n.mp4", in the videos folder
"""
import re
import subprocess
import tempfile
import threading
import time
import uuid
import wave
from pathlib import Path

import binaries
import lesson_player
from app_paths import DATA_DIR

VIDEOS = DATA_DIR / "videos"
IDLE = 300                       # an export nobody adds to for this long is forgotten
_jobs, _lock = {}, threading.Lock()


class Export:
    def __init__(self, topic, fps, seconds, parts=()):
        long = re.fullmatch(r"(?:chapter-[a-z][a-z0-9_]{0,40}-\d{1,2}|full-[a-z0-9_]{1,60})", topic)
        lesson = None if long else lesson_player.ready(topic)
        if lesson is None and not long:
            raise ValueError("There is no such lesson.")
        self.id, self.topic, self.seconds, self.used = uuid.uuid4().hex, topic.replace("-", "_"), seconds, time.time()
        self.folder = tempfile.TemporaryDirectory(prefix="rousangpt_lesson_")
        if long:
            self.sound = joined(parts, Path(self.folder.name)) if parts else None
        else:
            self.sound = lesson_player.voice_file(lesson["voice"]["file"]) if lesson["voice"] else None      # as long as the lesson
        self.silent = Path(self.folder.name) / "silent.mp4"
        self.ffmpeg = subprocess.Popen(
            [binaries.require_tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(int(fps)), "-i", "-",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", str(self.silent)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **binaries.NO_WINDOW)
        with _lock:
            for old in [j for j in _jobs.values() if time.time() - j.used > IDLE]:
                old._end()
                _jobs.pop(old.id, None)
            _jobs[self.id] = self

    def add(self, pictures):
        self.used = time.time()
        for p in pictures:
            if not p.startswith(b"\xff\xd8"):
                raise ValueError("That is not a picture.")
            self.ffmpeg.stdin.write(p)

    def finish(self):
        """Join the pictures with the voice. Returns the file's name in the videos folder."""
        self.ffmpeg.stdin.close()
        self.ffmpeg.stdin = None
        errors = self.ffmpeg.communicate(timeout=900)[1]
        if self.ffmpeg.returncode:
            raise RuntimeError("the pictures could not be joined: " + errors.decode(errors="replace")[-200:])
        VIDEOS.mkdir(parents=True, exist_ok=True)
        name = f"lesson_{self.topic}.mp4"
        target, part = VIDEOS / name, VIDEOS / f"lesson_{self.topic}.part.mp4"
        command = [binaries.require_tool("ffmpeg"), "-y", "-loglevel", "error", "-i", str(self.silent)]
        if self.sound:
            command += ["-i", str(self.sound), "-map", "0:v", "-map", "1:a", "-af", "apad", "-c:a", "aac", "-b:a", "128k"]
        command += ["-c:v", "copy", "-t", f"{self.seconds:.3f}", "-movflags", "+faststart", str(part)]
        run = subprocess.run(command, capture_output=True, timeout=900, **binaries.NO_WINDOW)
        self._end()
        if run.returncode:
            part.unlink(missing_ok=True)
            raise RuntimeError("the voice could not be added: " + run.stderr.decode(errors="replace")[-200:])
        part.replace(target)
        return name

    def _end(self):
        if self.ffmpeg.poll() is None:
            self.ffmpeg.kill()
            self.ffmpeg.wait(timeout=20)
        for pipe in (self.ffmpeg.stdin, self.ffmpeg.stderr):
            if pipe:
                try:
                    pipe.close()
                except OSError:
                    pass
        self.folder.cleanup()


def joined(parts, folder):
    """One sound file from pieces of several: parts is [{"file", "from", "to", "shift"}], as web/player/chapter.js
    made it (the second t of the lesson is the second t + shift of the file). Returns its path."""
    rate, sounds, target = 24000, {}, folder / "voice.wav"
    with wave.open(str(target), "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        written = 0
        for p in parts:
            path = lesson_player.voice_file(p["file"])
            if path is None:
                raise ValueError(f"There is no recording {str(p['file'])[:60]!r}.")
            if path not in sounds:                               # the file as plain numbers
                run = subprocess.run([binaries.require_tool("ffmpeg"), "-loglevel", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(rate), "-"],
                                     capture_output=True, timeout=120, **binaries.NO_WINDOW)
                if run.returncode:
                    raise RuntimeError("a recording could not be read: " + run.stderr.decode(errors="replace")[-200:])
                if len(sounds) > 2:
                    sounds.pop(next(iter(sounds)))
                sounds[path] = run.stdout
            until = round(float(p["to"]) * rate)                 # counted from the start, so nothing adds up
            begin, count = max(0, round((float(p["from"]) + float(p["shift"])) * rate)), until - written
            piece = sounds[path][2 * begin:2 * (begin + max(0, count))]
            out.writeframes(piece + bytes(2 * max(0, count) - len(piece)))
            written = max(written, until)
    return target


def find(job_id):
    with _lock:
        return _jobs.get(job_id) if re.fullmatch(r"[0-9a-f]{32}", job_id or "") else None


def drop(job_id):
    """Forget an export (it was stopped, or it is finished)."""
    with _lock:
        job = _jobs.pop(job_id, None)
    if job:
        job._end()
