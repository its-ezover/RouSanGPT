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

# addresses said in parts (any number with two or more dots), decimals left alone
check("address: three parts", spoken("Host 23.75.3245 answers."), "Host 23 dot 75 dot 3245 answers.")
check("address: a network prefix", spoken("The prefix 223.1.1 is shared."), "The prefix 223 dot 1 dot 1 is shared.")
check("address: a wildcard part", spoken("subnet 223.1.1.x"), "subnet 223 dot 1 dot 1 dot x")
check("address: a port", spoken("address 1.2.3.4:80"), "address 1 dot 2 dot 3 dot 4, port 80")
check("address: a range", spoken("the range 10.0.0.0-10.0.0.255"),
      "the range 10 dot 0 dot 0 dot 0 to the one ending in 255")
check("near twins: only the part that differs", spoken("Packets go from 223.1.1.1 to 223.1.1.4."),
      "Packets go from 223 dot 1 dot 1 dot 1 to the one ending in 4.")
check("near twins: after a name ('the router')", spoken("Host 223.1.1.1 talks to the router 223.1.1.4."),
      "Host 223 dot 1 dot 1 dot 1 talks to the router ending in 4.")
check("near twins: blocks, across sentences",
      spoken("Organization 0 gets 200.23.16.0/23. Organization 1 gets 200.23.18.0/23."),
      "Organization 0 gets 200 dot 23 dot 16 dot 0 slash 23. Organization 1 gets the one ending in 18 dot 0 slash 23.")
check("near twins: the same address with another prefix",
      spoken("The ISP has 200.23.16.0/20 and gives 200.23.16.0/23."),
      "The ISP has 200 dot 23 dot 16 dot 0 slash 20 and gives the same address, slash 23.")
check("near twins: the same address again is said in full", spoken("Send 223.1.1.1 then 223.1.1.1 again."),
      "Send 223 dot 1 dot 1 dot 1 then 223 dot 1 dot 1 dot 1 again.")
check("near twins: other addresses are said in full", spoken("From 10.0.0.1 to 192.168.1.1."),
      "From 10 dot 0 dot 0 dot 1 to 192 dot 168 dot 1 dot 1.")
_twin = "From 223.1.1.1 to 223.1.1.4 now."
_twin_words = [(w, k * 0.3, k * 0.3 + 0.2) for k, w in enumerate(spoken(_twin).rstrip(".").split())]
check("near twins: the captions show the address as written",
      [w for w, _, _ in tts._restore(_twin_words, tts.say_in_full(_twin)[1])],
      ["From", "223.1.1.1", "to", "223.1.1.4", "now"])
check("address: a prefix after a space", spoken("Range 128.119.40.0 /23 here"),
      "Range 128 dot 119 dot 40 dot 0 slash 23 here")
check("decimals and years stay", spoken("the 1.54 Mbps link, HTTP 1.1, 0.6 x 2.01, in 2023-2024"),
      "the 1.54 Mbps link, HTTP 1.1, 0.6 x 2.01, in 2023-2024")
_ip_words = [(w, k * 0.3, k * 0.3 + 0.2) for k, w in enumerate(spoken("Host 23.75.3245 answers.").rstrip(".").split())]
check("address: the captions show it as written",
      [w for w, _, _ in tts._restore(_ip_words, tts.say_in_full("Host 23.75.3245 answers.")[1])],
      ["Host", "23.75.3245", "answers"])

print("\nall passed" if not failed else f"\n{failed} failed")
sys.exit(1 if failed else 0)
