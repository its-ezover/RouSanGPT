"""Text to speech: a text becomes an MP3, and the time of every word in it.

Two voices, chosen in Settings > Voice:
- natural (natural_voice.py): made on this computer, English, after one download;
- online (edge-tts): Microsoft's voices, for Arabic, and until the natural one is installed.

What is said is the same for both (spoken.py): "cwnd = 1 MSS" is said "the congestion
window is one maximum segment size", while the captions still show what was written.
"""
import asyncio
import difflib
import re
from pathlib import Path

import settings
import spoken

ARABIC = re.compile(r"[\u0600-\u06FF]")
SPEAK_TIMEOUT = 90       # seconds, plus a little per character


def arabic(text):
    """True for a text that is mostly Arabic."""
    text = text or ""
    return len(ARABIC.findall(text)) > 0.3 * len(re.findall(r"\w", text))


def engine(text=""):
    """The voice that reads this text: "natural" or "online"."""
    import natural_voice
    return "natural" if settings.voice() != "online" and not arabic(text) and natural_voice.available() else "online"


def reader(text=""):
    """Who reads this text now, in one word. Kept narrations and scenes are only used again while it is the same."""
    import natural_voice
    return (settings.voice_name() or natural_voice.VOICE) if engine(text) == "natural" else "online"


def _norm(text):
    return re.sub(r"[^0-9a-z]+", "", str(text).lower())


def _bare(written):
    """A written word without the marks around it: "(cwnd)," -> cwnd."""
    return re.sub(r"^[(\[{\"“'‘*_`]+|[)\]}\"”’*_`.,!?;:…]+$", "", written) or written


def align(found, words, bare=True):
    """The time of every written word. found: [(word as the voice said it, start_s, end_s)];
    words: spoken.read of the text. Returns [(written word, start_s, end_s)]; bare: without the marks around it."""
    mine = [(k, t) for k, w in enumerate(words) for t in re.findall(r"[0-9a-z]+", w.spoken.lower().replace("'", ""))]
    theirs = [(t, s, e) for w, s, e in found for t in re.findall(r"[0-9a-z]+", str(w).lower().replace("'", "")) or [""]]
    times = {}
    match = difflib.SequenceMatcher(a=[t for _, t in mine], b=[t for t, _, _ in theirs], autojunk=False)
    for a, b, n in match.get_matching_blocks():
        for i in range(n):
            k, (_, s, e) = mine[a + i][0], theirs[b + i]
            old = times.get(k)
            times[k] = (min(old[0], s), max(old[1], e)) if old else (s, e)
    said = [k for k, w in enumerate(words) if w.spoken]
    for i, k in enumerate(said):                 # a word the voice named in another way: between its neighbours
        if k not in times:
            start = times[said[i - 1]][1] if i and said[i - 1] in times else 0.0
            end = next((times[j][0] for j in said[i + 1:] if j in times), start + 0.3)
            times[k] = (start, max(start, end))
    return [(_bare(words[k].written) if bare else words[k].written, round(times[k][0], 3), round(times[k][1], 3)) for k in said]


async def _save(text, voice, rate, out_path, words=None):
    """Write the MP3 (online voice). With a words list, also fill it with (word, start_s,
    end_s) of every spoken word."""
    import edge_tts
    if words is None:
        await edge_tts.Communicate(text, voice, rate=rate).save(str(out_path))
        return
    found = []
    with open(out_path, "wb") as audio:
        async for chunk in edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary").stream():
            if chunk["type"] == "audio":
                audio.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7                  # in units of 100 ns
                found.append((chunk["text"], round(start, 3), round(start + chunk["duration"] / 1e7, 3)))
    words[:] = found


def _speed(rate):
    """edge-tts's "-10%" as a factor for the natural voice, which is already a little slow."""
    m = re.match(r"^([+-]\d+)%$", str(rate))
    return 1.0 if not m or int(m.group(1)) <= 0 else 1 + int(m.group(1)) / 100


def synthesize(text, out_path, voices, rate="+0%", words=None, who=None, known=(), bare=True):
    """Write `text`, read aloud, as an MP3 to out_path. voices: the online voices, tried in
    order. who: "online" for Microsoft's voice, whatever the settings say. known: the short forms whose
    full name was already said. Returns the voice used. words: an optional list, filled with (written word,
    start_s, end_s). Raises RuntimeError when no voice works."""
    if (who or engine(text)) == "natural":
        import natural_voice
        try:
            return natural_voice.synthesize(text, out_path, words=words, voice=settings.voice_name(), speed=_speed(rate))
        except Exception as e:
            print(f"  (the natural voice failed, using the online one: {str(e)[:120]})", flush=True)
    read = spoken.read(text, known=known) if not arabic(text) else None
    said = spoken.joined(read) if read else text
    last_error = ""
    limit = SPEAK_TIMEOUT + len(said) / 20         # a stalled connection must not hang a video for hours
    for voice in [v for v in voices for _ in range(2)]:      # each voice twice: a dropped stream is common
        try:
            asyncio.run(asyncio.wait_for(_save(said, voice, rate, out_path, words), limit))
            if Path(out_path).exists() and Path(out_path).stat().st_size > 0:
                if words and read:
                    words[:] = align(words, read, bare)
                return voice
        except asyncio.TimeoutError:
            last_error = f"no answer from the speech service in {limit:.0f} s"
        except Exception as e:
            last_error = str(e)[:200]
    raise RuntimeError("Text-to-speech failed (is the internet working?) " + last_error)
