"""Text-to-speech with edge-tts (Python API, no extra process)."""
import asyncio
from pathlib import Path


async def _save(text, voice, rate, out_path, words=None):
    """Write the MP3. With a words list, also fill it with (word, start_s, end_s) of every
    spoken word, from edge-tts's word boundaries (the videos time their pictures by it)."""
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


def synthesize(text, out_path, voices, rate="+0%", words=None):
    """Write spoken `text` as an MP3 to out_path, trying the voices in order. Returns the
    voice used. words: an optional list, filled with (word, start_s, end_s).
    Raises RuntimeError if every voice fails."""
    last_error = ""
    for voice in voices:
        try:
            asyncio.run(_save(text, voice, rate, out_path, words))
            if Path(out_path).exists() and Path(out_path).stat().st_size > 0:
                return voice
        except Exception as e:
            last_error = str(e)[:200]
    raise RuntimeError("Text-to-speech failed (is the internet working?) " + last_error)
