"""Checks of what the voices say (spoken.py), how the natural voice pronounces it
(natural_voice.py) and that every written word gets its time (tts.py).

    python tests/test_speech.py

No internet and no voice model needed. Exit code 0 means every check passed.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import natural_voice as nv  # noqa: E402
import spoken  # noqa: E402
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


SAID = {
    # abbreviations: the way people say them
    "The client sends a SYN.": "The client sends a sin.",
    "The server replies with a SYN-ACK.": "The server replies with a sin ack.",
    "Three ACKs arrive, then ACK300.": "Three acks arrive, then ack three hundred.",
    "an unACKed packet": "an unacked packet",
    "One RTT later, the RTT grows.": "One round trip time later, the RTT grows.",
    "cwnd = 1 MSS. Every ACK adds 1 MSS to cwnd.":
        "the congestion window is one maximum segment size. Every ack adds one MSS to the congestion window.",
    "It starts with cwnd = 1 MSS.": "It starts with the congestion window equal to one maximum segment size.",
    "The new cwnd is cwnd/2.": "The new congestion window is the congestion window over two.",
    "TCP and UDP over IP": "TCP and UDP over IP",
    "HTTP/1.1, HTTP/2 and IPv6": "HTTP one point one, HTTP two and IP V six",
    "CSMA/CD, 802.11 and P2P": "CSMA CD, eight oh two dot eleven and peer to peer",
    "a server in WAIT, a GET message": "a server in wait, a get message",
    # numbers and units
    "A 1500-byte packet on a 10 Mbps link takes 1.2 ms.":
        "A fifteen hundred byte packet on a ten megabit per second link takes one point two milliseconds.",
    "10 Mbps, 1 Mbps, 97.4%, 1st": "ten megabits per second, one megabit per second, ninety-seven point four percent, first",
    "1,024 and 65535": "one thousand twenty-four and sixty-five thousand five hundred thirty-five",
    "port 80, port 443, port 8080": "port eighty, port four four three, port eighty eighty",
    "In 1970 it was 1970 bytes.": "In nineteen seventy it was one thousand nine hundred seventy bytes.",
    "packets 0-3, 1/2 of them": "packets zero to three, one half of them",
    # addresses and bits
    "Host 192.168.10.1/26 answers.": "Host one ninety-two dot one sixty-eight dot ten dot one, slash twenty-six answers.",
    "from 10.0.0.1 to 10.0.0.254": "from ten dot zero dot zero dot one to dot two fifty-four",
    "the generator 1001": "the generator one zero zero one",
    "XOR with 0001 1011": "ex or with zero zero zero one one zero one one",
    "It wants 00010, but the byte is 01.": "It wants zero zero zero one zero, but the byte is zero one.",
    "The data has three 1s, and 0s after them. It took 1s.": "The data has three ones, and zeros after them. It took one second.",
    "slash x, as in a.b.c.d/x": "slash x, as in a dot b dot c dot d, slash x",
    "RCPT TO: <bob@hamburger.edu>.": "recipient to: bob at hamburger dot edu.",
    "In the 1970s and 1990s": "In the nineteen seventies and nineteen nineties",
    # formulas
    "N/2 + 1": "N over two plus one",
    "2^9 - 2 hosts, or 2^(host bits) - 2": "two to the power of nine minus two hosts, or two to the power of, host bits, minus two",
    "0 to n - 1": "zero to n minus one",
    "2 RTT, then 1 RTT, then 3 RTT": "two round trip times, then one RTT, then three RTTs",
    "buffer = RTT x C": "buffer equals round trip time times C",
    "2^4 x 3^2, a 4 x 4 State, y = a x + b": "two to the power of four times three squared, a four by four State, y equals a x plus b",
    "There are 26! keys. I have 26!": "There are twenty-six factorial keys. I have twenty-six!",
    "1480 / 8 = 185": "one thousand four hundred eighty divided by eight equals one hundred eighty-five",
    "networks - the basics": "networks the basics",
    "10²⁶ keys in GF(2⁸)": "ten to the power of twenty-six keys in GF of two to the power of eight",
    "La/R and N′": "L A over R and N prime",
    "L/R = 0.008 ms": "L over R equals zero point zero zero eight milliseconds",
    "2^r − 1": "two to the power of r minus one",
    "seq=5000, ACKnum=5001": "sequence number five thousand, ack number five thousand one",
    "x ≡ 2 (mod 3)": "x is congruent to two, mod three,",
    # spoken English
    "It is late. Yes, it is.": "It's late. Yes, it is.",
    "It does not wait. We have to wait.": "It doesn't wait. We have to wait.",
    "What is NAT?": "What is nat?",
    "e.g. a router, i.e. a box vs. a host": "for example a router, that is a box versus a host",
    "the ack was sent": "the ack was sent",
    "": "",
}
for text, want in SAID.items():
    check(f"said: {text!r}", spoken.speech(text), want)
check("nothing written gets lost", [w.written for w in spoken.read("It is not (yet) lost.")], ["It", "is", "not", "(yet)", "lost."])

# an answer of the tutor
answer = """## Go-Back-N 📡
It sends **several** packets.

1. The sender sends 0 and 1.
2. Packet 1 is lost.

- one thing
```
x = 1
```
| Protocol | Reliable |
|---|---|
| TCP | yes |
| UDP | no |
See https://example.com/a?b=1 now"""
check("an answer as sentences", spoken.plain(answer).split("\n"),
      ["Go-Back-N.", "It sends several packets.", "First, the sender sends 0 and 1.", "Second, packet 1 is lost.".replace("packet", "Packet"),
       "one thing.", "The example is on the screen.", "TCP: yes.", "UDP: no.", "See the link on the screen now."])
long = " ".join(f"This is sentence number {k} of a long answer." for k in range(80))
cut = spoken.pieces(long)
check("a long answer is read to its last word", " ".join(cut), long)
check("the first piece is short, the others are not long", (len(cut[0]) <= 140, max(map(len, cut)) <= 320), (True, True))

# pronunciation
for text, want in {"the end of the packet": "ði ˈɛnd ʌv ðə pˈækət", "SYN-ACK": "sˈɪn ˈæk", "TCP": "tˌisˌipˈi", "ISPs": "ˌIˌɛspˈiz",
                   "Dijkstra's datagram": "dˈIkstɹəz dˈATəɡɹˌæm", "the use of it": "ðə jˈus ʌv ɪt", "to use it": "tə jˈuz ɪt",
                   "duplicate ACKs": "dˈupləkət ˈæks", "it retransmits": "ɪt ɹˌitɹænzmˈɪts"}.items():
    check(f"sounds: {text}", nv.phonemes(spoken.read(text, known=("ISP",)))[0], want)
check("every sound is one the model knows", [c for c in nv.phonemes(spoken.read(" ".join(SAID)))[0] if c not in nv._VOCAB], [])
check("no word of the course is silent", [w for w in ("bufferbloat", "xyzzy", "tcpdump", "kbits") if not nv.sounds(w)], [])

# the time of every written word, from what the voice said
script = "Send a SYN now. Wait one RTT."
voice = [("Send", 0.0, 0.2), ("a", 0.2, 0.3), ("sin", 0.3, 0.9), ("now", 0.9, 1.1), ("Wait", 1.5, 1.7), ("one", 1.7, 1.9),
         ("round", 1.9, 2.1), ("trip", 2.1, 2.3), ("time", 2.3, 2.6)]
timed = tts.align(voice, spoken.read(script))
check("times under the written words", timed,
      [("Send", 0.0, 0.2), ("a", 0.2, 0.3), ("SYN", 0.3, 0.9), ("now", 0.9, 1.1), ("Wait", 1.5, 1.7), ("one", 1.7, 1.9), ("RTT", 1.9, 2.6)])
check("cue word on an abbreviation", video_beats.word_time(script, timed, 0, "SYN"), 0.3)
check("sentence times", video_beats.sentence_times(script, timed), [("Send a SYN now.", 0.0, 1.1), ("Wait one RTT.", 1.5, 2.6)])
check("a voice that joins or skips words", tts.align([("round-trip", 0.0, 0.4), ("time", 0.4, 0.6), ("later", 0.8, 1.0)],
                                                     spoken.read("RTT later")), [("RTT", 0.0, 0.6), ("later", 0.8, 1.0)])
check("Arabic goes to the online voice", (tts.arabic("شو الفرق بين TCP و UDP؟"), tts.engine("شو الفرق بين TCP و UDP؟")), (True, "online"))

print("\nproblems:", failed or "none")
sys.exit(1 if failed else 0)
