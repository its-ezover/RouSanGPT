"""The app calculates the numbers of a question itself, and shows the exact steps (calc_steps.py). The right results come from
evaluation/questions.py, which has its own code for all of them.

    python tests/test_calc_steps.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp(prefix="rousangpt-test-")
sys.path[:0] = [str(ROOT), str(ROOT / "evaluation")]

import calc_steps as C  # noqa: E402
import questions as Q  # noqa: E402
import tool_choice  # noqa: E402

failed = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {detail}"))
    if not ok:
        failed.append(name)


wrong, count = [], 0
for seed in range(40):
    for q in Q.numbers(3, seed):
        count += 1
        found = C.read(q["q"])
        text = C.steps(found[0][0], found[0][2]).replace("*", "").replace(",", "") if len(found) == 1 else ""
        right = q["answers"][0]
        if (C._g(right).replace(",", "") if isinstance(right, float) else str(right)) not in text:
            wrong.append(q["q"])
check(f"steps: read from the question, and they end with the right result ({count} questions of 8 kinds)", not wrong, wrong[:3])
check("steps: nothing is calculated when a number is missing, or when it is another kind of question", not any(C.read(q) for q in (
    "What is CRC?", "The received frame is 11010110111 and the generator is 1001. Is there an error?", "Find the CRC for 1101011011 with generator x^4+x+1",
    "Verify the checksum of E666 and D555", "How long does it take to put a 1500-byte packet on a 10 Mbps link?", "What is a /24 network?",
    "A packet of 1500 bytes passes two routers, 10 Mbps, 2000 km, 2*10^8 m/s, delay?", "links a-b 1, b-c 2, c-d x, a-d 9; cheapest path from a to d")))
power = C.steps("modular_power", {"base": "56", "exponent": "104", "modulus": "187"})
check("steps: the squares under 56^104 mod 187 are right (a big chat app wrote six wrong ones)", "56² = 3136 → 144" in power and power.endswith("= **67**."), power)
division = C.steps("crc_calculate", {"data_bits": "11010110", "generator_bits": "1001"})
check("steps: the division has all 6 XOR steps", division.count("\n") > 18 and "After 6 XOR steps" in division and "**111**" in division, division)
check("steps: no digit stands directly at a **, or the page reads it as a power", not any(C.re.search(r"\d\*\*\d", C.steps(n, i)) for q in Q.numbers(3, 7) for n, _, i in C.read(q["q"])))
real = C.result
C.result = lambda name, inputs: {"result": 1}
check("steps: when the calculator says something else, no steps are shown", C.steps("modular_power", {"base": "56", "exponent": "104", "modulus": "187"}) == "")
C.result = real
ask = "The result is 65.\n\n**Check yourself:** What is 3^4 mod 5?"
shown = C.under(ask, C.blocks(C.read("What is 54^89 mod 187?")))
check("answer: the steps stand above the question for the student", shown.index("Step by step") < shown.index("Check yourself") and shown.endswith("mod 5?"))
check("answer: without steps it stays as it is", C.under(ask, "") == ask)
check("answer: in Arabic the title is Arabic", "خطوة بخطوة" in C.blocks(C.read("احسب 7^100 mod 13"), "arabic"))
check("calls of the AI: only with the student's own numbers", C.from_question({"data_bits": "1101011", "generator_bits": "1011"}, "CRC of 1101011 with 1011")
      and not C.from_question({"words": ["0110011001100000"]}, "What is flow control?"))

import topic_pack  # noqa: E402
films = topic_pack.Pack("x", "x", "x", [{"topic": "x", "index": 0, "title": "t", "kind": "film"}], {})
short = "The idea in one paragraph, and it is long enough. " * 9 + "\n\n**Check yourself:** Why?"
check("answer: an animation never comes below the question for the student", topic_pack.place(short, films, "how")[0].endswith("**Check yourself:** Why?"))

kinds = [("why", "Why is ECB mode a bad choice for encrypting a picture?", set()), ("compare", "What is the difference between TCP and UDP?", set()),
         ("calculate", "What is 54^89 mod 187?", set()), ("how", "Draw how DNS works", None), ("other", "Make a quiz about routing", None), ("calculate", "How many hosts are in 10 subnets?", None)]
got = [(q, tool_choice.few(q, kind, tool_choice.calculated(q), set())) for kind, q, _ in kinds]
check("tools: a small model gets none for an explanation or for a finished calculation, and the subject's for the rest", [g for _, g in got] == [w for *_, w in kinds], got)
check("tools: the one that is needed comes", tool_choice.few("animate TCP", "other", [], {"show_animation"}) == {"show_animation"})

print("\nall passed" if not failed else f"\n{len(failed)} FAILED: {failed}")
sys.exit(bool(failed))
