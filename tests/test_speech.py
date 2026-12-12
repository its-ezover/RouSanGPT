"""Checks of what the voice says: listed abbreviations in full, protocol names as letters,
and word timings that still name the abbreviation the script wrote.

    python tests/test_speech.py

No internet needed (the voice itself is not called). Exit code 0 means every check passed.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import tts  # noqa: E402
import video_beats  # noqa: E402

failed = 0


def check(name, got, want):
    global failed
    if got != want:
        failed += 1
        print(f"FAIL {name}\n  got:  {got!r}\n  want: {want!r}")
    else:
        print(f"ok   {name}")


def spoken(text):
    return tts.say_in_full(text)[0]


# said in full
check("SYN", spoken("The client sends a SYN."), "The client sends a synchronize.")
check("SYN-ACK before SYN", spoken("The server replies with a SYN-ACK."),
      "The server replies with a synchronize acknowledgment.")
check("SYNACK", spoken("then SYNACK"), "then synchronize acknowledgment")
check("plural", spoken("Three ACKs arrive"), "Three acknowledgments arrive")
check("RTT", spoken("One RTT later"), "One round trip time later")
check("cwnd math", spoken("cwnd = cwnd/2"), "congestion window = congestion window/2")
check("FIN and RST", spoken("FIN, then RST"), "finish, then reset")

# left as they are: protocol names, other words, lower case, parts of words
for text in ("TCP and UDP over IP", "HTTP uses DNS", "ARP finds the MAC address",
             "a fin of a fish", "the ack was sent", "SYNC", "ACKNOWLEDGE", "ASYN",
             "ACK-based", "TCP/IP", ""):
    check(f"unchanged: {text!r}", spoken(text), text)

# the swaps, in order
check("swaps", tts.say_in_full("SYN then RTT")[1],
      [("SYN", "synchronize"), ("RTT", "round trip time")])

# word timings come back under the abbreviation
script = "Send a SYN now. Wait one RTT."
voice = [("Send", 0.0, 0.2), ("a", 0.2, 0.3), ("synchronize", 0.3, 0.9), ("now", 0.9, 1.1),
         ("Wait", 1.5, 1.7), ("one", 1.7, 1.9), ("round", 1.9, 2.1), ("trip", 2.1, 2.3),
         ("time", 2.3, 2.6)]
restored = tts._restore(voice, tts.say_in_full(script)[1])
check("restored timings", restored,
      [("Send", 0.0, 0.2), ("a", 0.2, 0.3), ("SYN", 0.3, 0.9), ("now", 0.9, 1.1),
       ("Wait", 1.5, 1.7), ("one", 1.7, 1.9), ("RTT", 1.9, 2.6)])
check("cue word on an abbreviation", video_beats.word_time(script, restored, 0, "SYN"), 0.3)
check("sentence times", video_beats.sentence_times(script, restored),
      [("Send a SYN now.", 0.0, 1.1), ("Wait one RTT.", 1.5, 2.6)])

# voice splits a word differently (round-trip as one word): still restored
check("restored, other split",
      tts._restore([("round-trip", 0.0, 0.4), ("time", 0.4, 0.6)],
                   [("RTT", "round trip time")]),
      [("RTT", 0.0, 0.6)])
# nothing to swap: the timings are untouched
check("no swaps", tts._restore(voice[:2], []), voice[:2])

print("\nall passed" if not failed else f"\n{failed} failed")
sys.exit(1 if failed else 0)
