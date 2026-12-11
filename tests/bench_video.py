"""How long a video takes to make, and how much memory it needs, with every video
feature on (beats, effects, pointers, diagrams, animations, the mascot, captions,
intro/question/end cards). Needs no Gemini key and no internet: the voice is a tone
as long as the words would take. Not part of the normal tests (it takes minutes).

    python tests/bench_video.py [--quality normal|light] [--cores N] [--look aero]

--cores N runs on N processor cores only, like a weaker laptop (FFmpeg too).
It also checks the finished video: picture and sound the same length, no black
frames, captions in order and inside the video, and it saves a sheet of frames
(frames.png) next to the video for a look by eye.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ROUSANGPT_DATA_DIR", tempfile.mkdtemp(prefix="rousangpt-bench-"))

import psutil  # noqa: E402

import binaries  # noqa: E402
import settings  # noqa: E402
import video_beats  # noqa: E402
import video_tools  # noqa: E402

Beat, Scene = video_tools.Beat, video_tools.Scene


def tone_voice(text, out_path):
    """A tone, on while each word is said (0.25 s a word, 0.5 s between sentences). The
    samples are written by numpy: an ffmpeg expression would be too long for long text."""
    import wave
    import numpy as np
    words, t, on = [], 0.1, []
    for sentence in video_beats.split_sentences(text):
        for w in sentence.split():
            words.append((w.strip(".,!?"), round(t, 3), round(t + 0.22, 3)))
            on.append((t, t + 0.22))
            t += 0.25
        t += 0.5
    rate = 24000
    clock = np.arange(int(t * rate)) / rate
    gate = np.zeros_like(clock)
    for a, b in on:
        gate[int(a * rate):int(b * rate)] = 0.5
    pcm = (np.sin(2 * np.pi * 220 * clock) * gate * 32767).astype("<i2")
    wav = Path(out_path).with_suffix(".tone.wav")
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(rate); f.writeframes(pcm.tobytes())
    binaries.run_ffmpeg(["-i", str(wav), "-c:a", "libmp3lame", "-q:a", "6", str(out_path)])
    wav.unlink(missing_ok=True)
    time.sleep(0.4)                       # about what the online voice takes to answer
    return words


def scene(title, sentences, beats=None, **fields):
    data = {**video_tools._BLANK_SCENE, "title": title, "narration": " ".join(sentences), "diagram_type": "none",
            **fields}
    made = Scene.model_validate(data)
    if beats:
        made = made.model_copy(update={"beats": [Beat(sentence=s, step=b.get("step", -1), mood=b.get("mood", "calm"),
                                                      point_at=b.get("point_at", ""), on_word=b.get("on_word", ""),
                                                      effect=b.get("effect", ""))
                                                 for s, b in zip(sentences, beats)]})
    return made


def storyboard():
    s1 = ["Welcome to a short tour of TCP.", "First, why do we need it at all?", "Then we'll set up a connection.",
          "Finally, we'll see how data flows."]
    s2 = ["Look at the three messages here.", "The client starts with a SYN.", "The server answers with a SYN ACK.",
          "Then the client confirms with an ACK."]
    s3 = ["This is the TCP header.", "Now look here, at the sequence number.", "Next to it is the ACK number.",
          "Every segment carries both of them."]
    s4 = ["Watch the window slide along.", "Each ACK moves it forward by one packet.",
          "The sender never has more than four packets in flight.", "That keeps the network from overflowing."]
    s5 = ["Now watch the messages move.", "First the SYN goes out.", "Back comes the SYN ACK.", "And the ACK closes it."]
    s6 = ["Let's sum it all up.", "TCP sets up a connection first.", "It numbers every byte it sends.",
          "And the window keeps the flow under control."]
    return [
        scene("Why TCP?", s1, [{"mood": "happy"}, {"step": 0, "effect": "fly_in"}, {"step": 1, "effect": "wipe"},
                               {"step": 2, "effect": "typewriter"}],
              bullets=["Reliable delivery", "Connection setup first", "Data flows in order"]),
        scene("The handshake", s2, [{"point_at": "picture"}, {"point_at": "message 1", "effect": "circle"},
                                    {"point_at": "message 2", "effect": "arrow"},
                                    {"point_at": "message 3", "effect": "laser"}],
              diagram_type="sequence", sequence_participants=["Client", "Server"],
              sequence_messages=["Client -> Server: SYN (seq=x)", "Server -> Client: SYN-ACK (seq=y, ack=x+1)",
                                 "Client -> Server: ACK (ack=y+1)"]),
        scene("The TCP header", s3, [{}, {"point_at": "Sequence number", "on_word": "here", "effect": "spotlight",
                                          "mood": "surprised"},
                                     {"point_at": "Acknowledgment number", "effect": "box"}, {"effect": "check"}],
              diagram_type="packet_header",
              header_fields=["Source port:16", "Destination port:16", "Sequence number:32",
                             "Acknowledgment number:32", "Header length:4", "Flags:12", "Window:16"]),
        scene("Sliding window", s4, None, diagram_type="anim_sliding_window", window_total=8, window_size=4),
        scene("Messages in motion", s5, [{}, {"step": 0, "point_at": "message 1"}, {"step": 1}, {"step": 2}],
              diagram_type="anim_message_exchange", sequence_participants=["Client", "Server"],
              sequence_messages=["Client -> Server: SYN", "Server -> Client: SYN-ACK", "Client -> Server: ACK"]),
        scene("Recap", s6, [{"mood": "proud"}, {"step": 0}, {"step": 1}, {"step": 2, "effect": "check"}],
              bullets=["Connection setup first", "Every byte numbered", "Window controls the flow"]),
    ]


EXTRAS = {"title": "TCP in six scenes", "question": "Why does TCP number every byte it sends?",
          "answer": "So the receiver can put data back in order and ask again for what is missing."}


class Watch:
    """Peak memory (this program and the FFmpeg it runs) and processor time."""

    def __init__(self):
        self.me, self.peak, self.stop = psutil.Process(), 0, threading.Event()

    def __enter__(self):
        self.cpu0, self.t0 = self._cpu(), time.perf_counter()
        threading.Thread(target=self._sample, daemon=True).start()
        return self

    def _family(self):
        try:
            return [self.me, *self.me.children(recursive=True)]
        except psutil.Error:
            return [self.me]

    def _cpu(self):
        total = 0.0
        for p in self._family():
            try:
                c = p.cpu_times()
                total += c.user + c.system
            except psutil.Error:
                pass
        return total

    def _sample(self):
        while not self.stop.wait(0.1):
            rss = 0
            for p in self._family():
                try:
                    rss += p.memory_info().rss
                except psutil.Error:
                    pass
            self.peak = max(self.peak, rss)

    def __exit__(self, *_):
        self.stop.set()
        self.seconds = time.perf_counter() - self.t0
        self.cpu = self._cpu() - self.cpu0     # children that ended are not counted: a lower bound


def streams(video):
    out = subprocess.run([binaries.find_tool("ffmpeg"), "-hide_banner", "-i", str(video), "-vf",
                          "blackdetect=d=0.3:pix_th=0.05", "-f", "null", "-"],
                         capture_output=True, text=True, check=False).stderr
    return out


def check_video(video, scenes):
    problems = []
    seconds = binaries.media_seconds(video)
    ffmpeg = Path(binaries.find_tool("ffmpeg"))
    probe = subprocess.run([str(ffmpeg.with_name("ffprobe" + ffmpeg.suffix)), "-v", "error",
                            "-show_entries", "stream=codec_type,duration,width,height,r_frame_rate",
                            "-of", "json", str(video)], capture_output=True, text=True, check=False)
    try:
        info = {s["codec_type"]: s for s in json.loads(probe.stdout)["streams"]}
        gap = abs(float(info["video"]["duration"]) - float(info["audio"]["duration"]))
        if gap > 0.15:
            problems.append(f"picture and sound differ by {gap:.2f} s")
        if (info["video"]["width"], info["video"]["height"]) != (1280, 720):
            problems.append(f"size {info['video']['width']}x{info['video']['height']}")
    except (ValueError, KeyError) as e:
        problems.append(f"could not read the streams: {e}")
    black = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", streams(video))
    if black:
        problems.append(f"black frames at {black}")
    srt = video.with_suffix(".srt")
    if srt.exists():
        times = [(int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000)
                 for h, m, s, ms in re.findall(r"(\d\d):(\d\d):(\d\d),(\d{3})", srt.read_text(encoding="utf-8"))]
        starts = times[0::2]
        if starts != sorted(starts) or (times and max(times) > seconds + 0.5):
            problems.append("captions out of order or after the end")
        expected = sum(len(video_beats.split_sentences(s.narration)) for s in scenes) + 2
        if len(starts) != expected:
            problems.append(f"{len(starts)} captions, expected {expected}")
    else:
        problems.append("no captions file")
    return seconds, problems


def frame_sheet(video, out_png, count=16):
    from PIL import Image
    seconds = binaries.media_seconds(video)
    tiles = []
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(count):
            t = seconds * (k + 0.5) / count
            png = Path(tmp) / f"{k}.png"
            binaries.run_ffmpeg(["-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=480:-1",
                                 str(png)])
            tiles.append(Image.open(png).convert("RGB"))
    sheet = Image.new("RGB", (4 * 480, (count + 3) // 4 * 270))
    for k, tile in enumerate(tiles):
        sheet.paste(tile, ((k % 4) * 480, (k // 4) * 270))
    sheet.save(out_png)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quality", default="normal", choices=settings.VIDEO_QUALITIES)
    parser.add_argument("--cores", type=int, default=0)
    parser.add_argument("--look", default="aero")
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    if args.cores:
        psutil.Process().cpu_affinity(list(range(args.cores)))
    settings.save({"video_quality": args.quality, "look": args.look, "mascot": True, "captions": True})
    video_tools.text_to_speech = tone_voice
    work = Path(args.out or tempfile.mkdtemp(prefix="rousangpt-bench-out-"))
    work.mkdir(parents=True, exist_ok=True)
    os.chdir(work)                        # the scene cache is ./videos/.cache
    scenes = storyboard()
    video = work.resolve() / f"bench_{args.quality}_{args.look}.mp4"
    shutil.rmtree(video_tools._cache_dir(), ignore_errors=True)
    with Watch() as first:
        video_tools._render(scenes, video, extras=EXTRAS)
    with Watch() as again:
        video_tools._render(scenes, video, extras=EXTRAS)
    seconds, problems = check_video(video, scenes)
    frame_sheet(video, video.with_name(video.stem + "_frames.png"))
    report = {"quality": args.quality, "look": args.look, "cores": args.cores or os.cpu_count(),
              "video_seconds": round(seconds, 1), "make_seconds": round(first.seconds, 1),
              "x_real_time": round(first.seconds / seconds, 2), "cpu_seconds_at_least": round(first.cpu, 1),
              "peak_memory_mb": round(first.peak / 2**20), "again_from_cache_seconds": round(again.seconds, 1),
              "problems": problems, "video": str(video)}
    print("BENCH " + json.dumps(report))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
