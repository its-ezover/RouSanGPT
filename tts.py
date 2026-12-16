"""Text-to-speech with edge-tts (Python API, no extra process)."""
import asyncio
import re
from pathlib import Path

# ---------- Abbreviations said in full ----------
# Only the abbreviations listed here are said as words; everything else is left to the
# voice. Protocol and network names (TCP, UDP, IP, HTTP, DNS, ARP, LAN, MAC ...) are known
# by their letters, so they are NOT here and stay as they are. What is here: TCP flags,
# header fields and variables, which the slides write short but mean as words.
# Matching is exact (case included) on whole words, so "FIN" changes but "fin" does not.
# A plural with "s" (ACKs, RTTs) gets the plural of the full words.
SAY_IN_FULL = {
    "SYNACK": "synchronize acknowledgment",
    "SYN-ACK": "synchronize acknowledgment",
    "SYN/ACK": "synchronize acknowledgment",
    "SYN": "synchronize",
    "ACK": "acknowledgment",
    "NAK": "negative acknowledgment",
    "NACK": "negative acknowledgment",
    "FIN": "finish",
    "RST": "reset",
    "PSH": "push",
    "URG": "urgent",
    "RTT": "round trip time",
    "MSS": "maximum segment size",
    "MTU": "maximum transmission unit",
    "TTL": "time to live",
    "cwnd": "congestion window",
    "rwnd": "receive window",
    "ssthresh": "slow start threshold",
    "EstimatedRTT": "estimated round trip time",
    "SampleRTT": "sample round trip time",
    "DevRTT": "deviation of the round trip time",
    "TimeoutInterval": "timeout interval",
}
# longest first, so SYN-ACK wins over SYN
_FULL = re.compile(
    r"(?<![\w-])(" + "|".join(re.escape(k) for k in sorted(SAY_IN_FULL, key=len, reverse=True))
    + r")(s?)(?![\w-])")


def _norm(text):
    return re.sub(r"[^0-9a-z]+", "", str(text).lower())


# ---------- Numbers said the way a teacher reads them ----------
# A voice reads "200.23.16.0/23" as one long decimal and "11001000" as eleven million.
# These are spoken in parts instead; the captions still show them as written.
# an address: two or more dots ("223.1.1.1", "223.1.1", "23.75.3245", "223.1.1.x"), so a
# decimal ("1.54") never is one; with its prefix ("/24") or port (":80")
_IP = r"(?<![\w.])(?:\d{1,4}\.){2,3}(?:\d{1,4}|[xX*])(?:\s?/\d{1,2})?(?::\d{1,5})?(?![\w.]*\d)"
_IP_DASH = r"(?<=\d)[-\u2013](?=(?:\d{1,4}\.){2,3}\d)"       # a range: "10.0.0.0-10.0.0.255"
_MAC = r"(?<![\w-])[0-9A-Fa-f]{2}(?:[-:][0-9A-Fa-f]{2}){5}(?![\w-])"
_BITS = r"(?<![\w.])[01]{4,}(?: [01]{4,})*(?!\w|\.\d)"      # bytes in a row: one match
_PREFIX = r"(?<![\w./])/\d{1,2}(?!\w|\.\d)"           # "a /24 prefix"
_BIT_WORDS = re.compile(r"\b(?:bits?|binary|generator|remainder|pattern|string|code|crc|(?-i:[GDR])|xor|mask|"
                        r"checksum|sum|word|key|plaintext|ciphertext|bytes?)\b\W*(?:\w+\W+){0,3}$", re.I)
_HEX = r"\{[0-9A-Fa-f]{1,4}\}|\b0[xX][0-9A-Fa-f]{1,8}\b"     # a GF(2^8) value: {8A}, 0x57 -> "hex 8 A"
_SPOKEN = re.compile("|".join(f"(?P<{n}>{p})" for n, p in
                              (("hex", _HEX), ("ip", _IP), ("dash", _IP_DASH), ("mac", _MAC), ("bits", _BITS),
                               ("prefix", _PREFIX))))
_ENDS_IN_IP = re.compile(r"(?:\d{1,4}\.){2,3}\d{1,4}$")


def _shared_parts(address, earlier):
    """How many leading parts the address shares with the closest address said before it
    (only whole parts, and never all of them: the same address again is said in full)."""
    parts = address.split(".")
    best = 0
    for other in earlier:
        theirs = other.split(".")
        n = 0
        while n < min(len(parts), len(theirs)) and parts[n] == theirs[n]:
            n += 1
        if n < len(parts) or address.split("/")[-1] != other.split("/")[-1]:
            best = max(best, min(n, len(parts) - 1))
    return best


def _spoken_number(m, text, earlier=None):
    """How one matched number is said, or None to leave it to the voice. earlier: the
    addresses said before it in the text; one that shares its first 2 or more parts with
    one of them is said by the part that differs ("223.1.1.1, then 223.1.1.4": "ending in 4")."""
    found = m.group(0)
    if m.lastgroup == "hex":
        return "hex " + " ".join(found.strip("{}")[2 if found.lower().startswith("0x") else 0:].upper())
    if m.lastgroup == "ip":
        found, _, port = found.partition(":")
        address, _, prefix = found.partition("/")
        address = address.strip()
        parts = ["x" if p in "xX*" else p for p in address.split(".")]
        shared = _shared_parts(address + (f"/{prefix.strip()}" if prefix else ""), earlier or [])
        if earlier is not None:
            earlier.append(address + (f"/{prefix.strip()}" if prefix else ""))
        if shared >= 2:                        # only the part that differs from the one said before
            named = re.search(r"\b(?:the|an?|this|that|address(?:es)?|IP|host|router|block|subnet|network)\s*$",
                              text[:m.start()], re.I)
            lead = "" if named else "the one "
            if shared == len(parts) - 1 and any(a.split("/")[0] == address for a in earlier[:-1]):
                said = (f"the same address, slash {prefix.strip()}" if not named else f"slash {prefix.strip()}")
            else:
                said = lead + "ending in " + " dot ".join(parts[shared:]) + \
                    (f" slash {prefix.strip()}" if prefix else "")
            return said + (f", port {port}" if port else "")
        return (" dot ".join(parts) + (f" slash {prefix.strip()}" if prefix else "")
                + (f", port {port}" if port else ""))
    if m.lastgroup == "dash":                 # between two addresses: "to"
        return " to " if _ENDS_IN_IP.search(text[:m.start()]) else None
    if m.lastgroup == "mac":
        return ", ".join(" ".join(pair.upper()) for pair in re.split(r"[-:]", found))
    if m.lastgroup == "prefix":
        return "slash " + found[1:]
    # bits: 8 or more are always bits; 4 to 7 only when the words before say so ("the generator 1001")
    if len(found) < 8 and not _BIT_WORDS.search(text[max(0, m.start() - 40):m.start()]):
        return None
    groups = [run[k:k + 4] for run in found.split() for k in range(0, len(run), 4)]
    return ", ".join(" ".join(g) for g in groups)


def say_in_full(text):
    """The text as it should be spoken: listed abbreviations replaced by their full words,
    and addresses and bit strings said in parts. Returns (spoken_text, swaps), swaps
    being [(original, spoken_words)] in text order."""
    text = text or ""
    found = [(m.start(), m.end(), SAY_IN_FULL[m.group(1)] + m.group(2)) for m in _FULL.finditer(text)]
    addresses = []                            # said so far: a near twin is said by its own part
    for m in _SPOKEN.finditer(text):
        said = _spoken_number(m, text, addresses)
        if said and not any(a < m.end() and m.start() < b for a, b, _ in found):
            found.append((m.start(), m.end(), said))
    found.sort()
    out, swaps, at = [], [], 0
    for a, b, said in found:
        out.append(text[at:a] + said)
        swaps.append((text[a:b], said))
        at = b
    return "".join(out) + text[at:], swaps


def _restore(found, swaps):
    """Word timings come back for the full words ("round", "trip", "time"); give them back
    under the abbreviation the script wrote ("RTT"), as one word spanning them, so the
    videos can still match the voice to their script."""
    out, i, q = [], 0, 0
    while i < len(found):
        if q < len(swaps):
            want, got, j = _norm(swaps[q][1]), "", i
            while j < len(found) and len(got) < len(want):
                got += _norm(found[j][0])
                j += 1
            if got == want:
                out.append((swaps[q][0], found[i][1], found[j - 1][2]))
                i, q = j, q + 1
                continue
        out.append(found[i])
        i += 1
    return out


SPEAK_TIMEOUT = 90       # seconds, plus a little per character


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
    Listed abbreviations are said in full (SAY_IN_FULL); the words list still names them
    as written. Raises RuntimeError if every voice fails."""
    spoken, swaps = say_in_full(text)
    last_error = ""
    limit = SPEAK_TIMEOUT + len(spoken) / 20       # a stalled connection must not hang a video for hours
    for voice in [v for v in voices for _ in range(2)]:      # each voice twice: a dropped stream is common
        try:
            asyncio.run(asyncio.wait_for(_save(spoken, voice, rate, out_path, words), limit))
            if Path(out_path).exists() and Path(out_path).stat().st_size > 0:
                if words is not None and swaps:
                    words[:] = _restore(words, swaps)
                return voice
        except asyncio.TimeoutError:
            last_error = f"no answer from the speech service in {limit:.0f} s"
        except Exception as e:
            last_error = str(e)[:200]
    raise RuntimeError("Text-to-speech failed (is the internet working?) " + last_error)
