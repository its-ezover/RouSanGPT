"""Checks that explanations are written for a complete beginner (plain_words.py): the
reading grade, long sentences, code and tables left out of the measure, and the tutor's
answer made simpler when it is too hard (only when the simpler one keeps every number).

    python tests/test_plain.py

No Gemini and no internet. Exit code 0 means every check passed.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

DATA = tempfile.mkdtemp(prefix="rousangpt-plain-")
atexit.register(shutil.rmtree, DATA, ignore_errors=True)
os.environ["ROUSANGPT_DATA_DIR"] = DATA
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(DATA)

import plain_words  # noqa: E402

failed = 0


def check(name, ok):
    global failed
    print(("PASS  " if ok else "FAIL  ") + name)
    failed += 0 if ok else 1


EASY = ("An IP address is like a home address for a computer. It tells other computers where to send "
        "messages. It has 4 numbers, like 192.168.1.5. Each number goes from 0 to 255.")
HARD = ("Classless Inter-Domain Routing facilitates hierarchical aggregation of contiguous address blocks, "
        "consequently diminishing routing table proliferation throughout autonomous systems. Utilization of "
        "variable-length subnet masking enables administrators to allocate address space commensurate with "
        "organizational requirements, thereby optimizing utilization efficiency considerably.")

check("grade: an easy explanation reads at a low grade", plain_words.grade(EASY) < 6)
check("grade: dense jargon reads far too high", plain_words.grade(HARD) > 15)
check("too hard: the easy one passes", plain_words.too_hard(EASY) == "")
check("too hard: the dense one is caught", "grade" in plain_words.too_hard(HARD))
check("measure: code, tables and numbers are not prose",
      plain_words.too_hard(EASY + "\n```\n11001000 00010111 00010000 00000000 extraordinarily\n```\n"
                                  "| field | value |\n|---|---|\n| broadcast | 200.23.17.255 |") == "")
long_one = " ".join(["the message goes on and on"] * 6) + "."
check("long sentences: caught when many are too long",
      "words" in plain_words.too_hard(" ".join([long_one] * 4) + " " + EASY))

# the tutor makes a too-hard answer simpler, only when the simpler one keeps every number
import agent  # noqa: E402

simple = ("CIDR is a way to write how big a network is. 200.23.16.0/23 means the first 23 bits name the "
          "network. Think of it like a street name. The other 9 bits number the houses.")
hard_answer = HARD + " For example 200.23.16.0/23 keeps 23 network bits and 9 host bits."
fake = SimpleNamespace(_rewrite=lambda instruction: simple)
check("tutor: a too-hard answer is made simpler",
      agent.Session._check_plain(fake, hard_answer, "english", True) == simple)
fake = SimpleNamespace(_rewrite=lambda instruction: "CIDR is easy. It is like a street name. Bits name networks.")
check("tutor: never when the simpler one loses a number",
      agent.Session._check_plain(fake, hard_answer, "english", True) == hard_answer)
check("tutor: an easy answer is left as it is",
      agent.Session._check_plain(SimpleNamespace(_rewrite=lambda i: "x"), EASY, "english", True) == EASY)
check("tutor: the beginner style is part of its instructions",
      "Never\nassume any prior knowledge" in agent.TUTOR_PERSONALITY or "Never assume any prior knowledge"
      in " ".join(agent.TUTOR_PERSONALITY.split()))


# videos are made from the tutor's own explanation (one teaching style for chat and video)
import teaching_style  # noqa: E402
import video_tools  # noqa: E402

check("one style: the tutor and the video script rules use the same teaching style",
      teaching_style.BEGINNER in agent.TUTOR_PERSONALITY and teaching_style.BEGINNER in
      video_tools._script_rules("IP subnetting"))

# the whole answer is shown: what the tutor wrote before it called a tool is kept
P = lambda **k: SimpleNamespace(**{"text": None, "function_call": None, "function_response": None, "thought": False, **k})
C = lambda role, *parts: SimpleNamespace(role=role, parts=list(parts))
history = [C("user", P(text="an old question")), C("model", P(text="An old answer.")),
           C("user", P(text="what is CRC")),
           C("model", P(text="## Why it matters\nBits can flip on a wire."), P(function_call="draw_explainer")),
           C("user", P(function_response={"saved_to": "crc.png"})),
           C("model", P(text="Here is the example."))]
check("whole answer: the lesson written before the tool call is kept, an old answer is not",
      agent.said_before_tools(history, "Here is the example.") == "## Why it matters\nBits can flip on a wire.\n\n")
check("whole answer: nothing added when no tool was called",
      agent.said_before_tools([C("user", P(text="hi")), C("model", P(text="Hello."))], "Hello.") == "")

print("all passed" if not failed else f"{failed} failed")
sys.exit(1 if failed else 0)
