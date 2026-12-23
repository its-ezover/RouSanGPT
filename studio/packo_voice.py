"""Packo's own voice: Supertonic 3 (voice M1), and then a little smaller, so it sounds young and quick.

    speak(text, known, reference) -> (sound, words, mouth)

The model gives only sound. The captions, the animations and the mouth need the time of every word, so the same
sentence in the teacher's voice (natural_voice.py), where every sound has its time, is laid over it: `align`
finds which moment of one belongs to which moment of the other. On average, it is 0.02 seconds off.
"""
import ctypes
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lesson_player  # noqa: E402
import natural_voice as teacher  # noqa: E402
import spoken  # noqa: E402

NAME, STYLE, SMALLER = "packo", "M1", 1.25           # as large as a small character: everything 1.25 times higher
RATE, HOP = teacher.RATE, 240                         # sounds per second; one step of the alignment is 0.01 s


@lru_cache(maxsize=1)
def _model():
    from supertonic import TTS                        # downloads the model once (383 MB), or takes it from this folder
    folder = os.environ.get("SUPERTONIC_MODEL")
    tts = TTS(model_dir=folder, auto_download=False) if folder else TTS(model="supertonic-3")
    return tts, tts.get_voice_style(STYLE)


# ---------- which moment belongs to which ----------
@lru_cache(maxsize=1)
def _aligner():
    here = Path(__file__).resolve().parent
    if not (here / "align.so").exists():
        subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", "-o", str(here / "align.so"), str(here / "align.c"), "-lm"], check=True)
    return ctypes.CDLL(str(here / "align.so"))


@lru_cache(maxsize=1)
def _ears(n=40, size=1024, low=100, high=7000):
    def mel(f):
        return 2595 * np.log10(1 + f / 700)
    edges = 700 * (10 ** (np.linspace(mel(low), mel(high), n + 2) / 2595) - 1)
    f = np.fft.rfftfreq(size, 1 / RATE)
    return np.array([np.clip(np.minimum((f - a) / (b - a), (c - f) / (c - b)), 0, None) for a, b, c in zip(edges, edges[1:], edges[2:])], np.float32)


def _heard(sound):
    """What an ear hears in every 0.01 seconds: the colour of the sound, how loud it is, and if it gets louder."""
    from scipy.fft import dct
    pieces = np.lib.stride_tricks.sliding_window_view(np.pad(sound, (300, 300)), 600)[::HOP] * np.hanning(600).astype(np.float32)
    energy = np.log(np.abs(np.fft.rfft(pieces, 1024)) ** 2 @ _ears().T + 1e-6)
    loud = energy.mean(1, keepdims=True)
    colour = dct(energy, norm="ortho", axis=1)[:, 1:14].astype(np.float32)
    colour = (colour - colour.mean(0)) / (colour.std(0) + 1e-3)
    loud = (loud - loud.mean()) / (loud.std() + 1e-3)
    return np.ascontiguousarray(np.concatenate([colour, loud * 2, np.gradient(loud, axis=0) * 2], 1).astype(np.float32))


def align(a, b):
    """For every 0.01 seconds of the sound a: which 0.01 seconds of b belong to it."""
    x, y = _heard(a), _heard(b)
    out, at = np.zeros(len(x), np.int32), ctypes.c_void_p
    _aligner().dtw(x.ctypes.data_as(at), len(x), y.ctypes.data_as(at), len(y), x.shape[1], out.ctypes.data_as(at))
    return out


# ---------- speaking ----------
def _say(text, pace):
    from scipy.signal import resample_poly
    tts, style = _model()
    sound, _ = tts.synthesize(text, voice_style=style, lang="en", speed=1.05 * pace / teacher.SPEED / SMALLER, total_steps=8)
    sound = resample_poly(np.asarray(sound).squeeze().astype(np.float32), 80, 147).astype(np.float32)      # 44100 -> 24000
    a, b = teacher._loud(sound)
    sound = sound[a:b]
    sound = np.interp(np.arange(0, len(sound) - 1, SMALLER), np.arange(len(sound)), sound).astype(np.float32)
    f = min(240, len(sound) // 4)
    sound[:f] *= np.linspace(0, 1, f)
    sound[-f:] *= np.linspace(1, 0, f)
    return sound


def _sound(text, known):
    """The words of a caption, with the app's own pauses between the sentences."""
    sentences, out = teacher._sentences(spoken.read(text, True, known)), []
    for n, sentence in enumerate(sentences):
        pace, parts = teacher.SPEED * teacher._pace(sentence, n == len(sentences) - 1, len(sentences)), teacher._parts(sentence)
        for k, part in enumerate(parts):
            sounds, _ = teacher.phonemes(part)
            if not sounds.strip(" .,!?;:…"):
                continue
            out.append(_say(re.sub(r"\s+", " ", " ".join(w.spoken for w in part if w.spoken)).strip(), pace))
            gap = .12 if k + 1 < len(parts) else teacher.PAUSES.get(sounds.rstrip()[-1:], .12) if n + 1 < len(sentences) else 0
            out.append(np.zeros(int(gap * RATE), np.float32))
    sound = np.concatenate(out) if out else np.zeros(RATE // 10, np.float32)
    voiced = sound[np.abs(sound) > .01]
    loud = np.sqrt(np.mean(voiced ** 2)) if len(voiced) else 1
    return sound * min(.095 / loud, .97 / max(np.abs(sound).max(), 1e-4))


def speak(text, known=(), reference=None):
    """(sound, [[word, start, end]], [[time, open, round]]). reference: the same text in the teacher's voice, as
    (sound, words, mouth). Without one, the teacher says it first."""
    if reference is None:
        lips = []
        sound, _, times = teacher.speak(text, known=known, mouth=lips)
        reference = np.asarray(sound, np.float32), lesson_player.caption_words(text, [(w.written, s, e) for w, s, e in times]), teacher.mouth_track(lips)
    old, words, mouth = reference
    new = _sound(text, known)
    there, end = align(old, new), len(new) / RATE

    def at(t):
        return float(min(end, max(0, np.interp(t * RATE / HOP, np.arange(len(there)), there) * HOP / RATE)))
    said, last = [], 0.0
    for word, start, stop in words:
        start = max(last, at(start))
        said.append([word, round(start, 3), round(max(at(stop), start + .02), 3)])
        last = start
    return new, said, [[round(at(t), 2), *shape] for t, *shape in mouth]
