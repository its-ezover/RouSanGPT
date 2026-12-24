"""Ask the real AI 30 questions and keep the answers, to see how well the tutor explains. It needs your own
API key and uses your own course files (the ones you added in the app), so it is not part of the tests.

    python tests/ask_questions.py                 all 30 (about 5 minutes): chat_answers.md
    python tests/ask_questions.py 7 20 27         only these
    python tests/ask_questions.py --to after.md

To compare with the version before the overhaul: copy this file, `git switch --detach before-overhaul`, run the
copy with `--to before.md`, and go back with `git switch -`.

Give every answer 0, 1 or 2 points for each line:
1. Everything in it is right.   2. The first two sentences already answer the question.   3. It says why, not only what.
4. It follows one example.   5. The length fits the question.   6. The picture is at the right place (or none is needed).
"""
import re
import sys
import time
from pathlib import Path

ROOT = Path.cwd() if (Path.cwd() / "agent.py").is_file() else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# (question, a pattern the answer must have, asked in the same chat as this question before)
QUESTIONS = [
    ("What is a socket?", "", 0), ("What is NAT and why do we need it?", "", 0), ("What is head-of-line blocking?", "", 0),
    ("What is a VLAN?", "", 0), ("What is BGP?", "", 0),
    ("How does slow start work?", "", 0), ("How does Go-Back-N recover from a lost packet?", "", 0),
    ("How does a switch learn MAC addresses?", "", 0), ("How does DHCP give my laptop an IP address?", "", 0),
    ("How does DNS find the address of a website?", "", 0), ("How is the timeout calculated in TCP?", "", 0),
    ("What happens when I open a website?", "", 0), ("What does a router do inside?", "", 0),
    ("Why does TCP need three messages to connect, and not two?", "", 0), ("Why does UDP exist if TCP is reliable?", "", 0),
    ("Why does distance vector count to infinity?", "", 0), ("Why do we need both a MAC address and an IP address?", "", 0),
    ("Why does Ethernet wait a random time after a collision?", "", 0),
    ("Go-Back-N or selective repeat: what is the difference?", "", 0), ("What is the difference between TCP and UDP?", "", 0),
    ("Packet switching vs circuit switching", "", 0), ("Link state vs distance vector routing", "", 0),
    ("How many hosts fit in 192.168.10.0/26, and what is the broadcast address?", r"\b62\b.*192\.168\.10\.63|192\.168\.10\.63.*\b62\b", 0),
    ("How long does it take to put a 1500-byte packet on a 10 Mbps link?", r"1\.2\s*(ms|milli)|0\.0012", 0),
    ("EstimatedRTT is 100 ms, SampleRTT is 120 ms, alpha is 0.125. What is the new EstimatedRTT?", r"102\.5", 0),
    ("اشرحلي كيف بشتغل ال DHCP", "", 0), ("شو الفرق بين TCP و UDP؟", "", 0),
    ("Why does UDP guarantee delivery?", r"(?i)\b(doesn't|does not|no guarantee|never guarantee|not guarantee|isn't|unreliable)\b", 0),
    ("I still don't get it.", "", 7), ("Can you explain it more simply?", "", 22)]


def main(args):
    target = Path(args[args.index("--to") + 1]) if "--to" in args else Path("chat_answers.md")
    wanted = [int(a) for a in args if a.isdigit()] or list(range(1, len(QUESTIONS) + 1))
    from agent import Session
    chats, out = {}, ["# The tutor's answers", ""]
    for n in wanted:
        question, must, after = QUESTIONS[n - 1]
        if after and after not in chats:                      # a follow-up needs the answer before it
            chats[after] = Session()
            chats[after].ask(QUESTIONS[after - 1][0])
        chats[n] = chats[after] if after else Session()
        started = time.time()
        try:
            reply = chats[n].ask(question)
            text = reply.get("reply", "") if isinstance(reply, dict) else str(reply)
        except Exception as error:
            reply, text = {}, f"(no answer: {error})"
        extra = reply if isinstance(reply, dict) else {}
        notes = [f"{len(re.findall(r'[^\W_]+', text))} words", f"{time.time() - started:.0f} s", str(extra.get("backend") or extra.get("model") or "")]
        if extra.get("topic"):
            notes.append("lesson: " + str(extra["topic"].get("id")))
        if must:
            notes.append("the result is right" if re.search(must, text, re.S) else "**THE RESULT IS MISSING OR WRONG**")
        print(f"{n:>2}. {question[:60]:60} {', '.join(x for x in notes if x)}", flush=True)
        out += [f"## {n}. {question}", "", "*" + ", ".join(x for x in notes if x) + "*", "", text, "", "Points: 1 __  2 __  3 __  4 __  5 __  6 __", ""]
        target.write_text("\n".join(out), encoding="utf-8")
        time.sleep(4)                                         # the free key allows only a few questions a minute
    print(f"\nThe answers are in {target.resolve()}")


if __name__ == "__main__":
    main(sys.argv[1:])
