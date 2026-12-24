"""The evaluation: the questions and their right results, how answers are judged, and a comparison that stops and goes on.
No internet, no key, no AI: both sides are faked.

    python tests/test_evaluation.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["ROUSANGPT_DATA_DIR"] = tempfile.mkdtemp(prefix="rousangpt-test-")
sys.path[:0] = [str(ROOT), str(ROOT / "evaluation")]

import compare  # noqa: E402
import gemini_app  # noqa: E402
import page  # noqa: E402
import paper  # noqa: E402
import questions as Q  # noqa: E402

failed = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {detail}"))
    if not ok:
        failed.append(name)


# ---------- the questions ----------
numbers = {q["id"]: q for q in Q.numbers()}
check("questions: 24 with numbers, 16 ideas, 4 times homework, and every id once", (len(numbers), len(Q.IDEAS), len(Q.homework())) == (24, 16, 4)
      and len({q["id"] for q in Q.all_questions()}) == 44)
check("questions: they never change (the paper used them)", numbers["CRC remainder-1"]["q"].startswith("The data bits are 11010110 and the CRC generator is 1001.")
      and [numbers[f"{k}-1"]["answers"][0] for k in ("network address", "Internet checksum", "shortest path", "modular power", "modular inverse")]
      == ["192.59.155.192", "4D97", 5, 81, 39])
check("questions: a textbook's results come out", Q.crc("101110", "1001") == "011" and Q.checksum(0xE666, 0xD555) == "4443"
      and Q.delay_ms(12000, 10, 2000) == 11.2 and Q.homework()[2]["answers"] == ["SJYBTWP"])
order = [q["id"] for q in Q.all_questions()]
check("questions: the first ten already have something of everything", {i.split("-")[0].split()[0] for i in order[:10]} >= {"idea", "homework", "network", "CRC"}, order[:10])
check("questions: the small look has 8, 4 and 2", [sum(q["id"].startswith(s) for q in Q.all_questions(True)) for s in ("idea", "homework")] == [4, 2] and len(Q.all_questions(True)) == 14)
good, total = paper.calculators(each=25, say=lambda line: None)
check("questions: the app's calculators agree with this folder's own code (200 cases)", good == total == 200, (good, total))

# ---------- judging ----------
JUDGED = [("modular power-1", r"$$24^{124} \equiv 81 \pmod{91}$$" + "\n\nFinal answer: $\\boxed{81}$", (True, True)), ("modular power-1", "Final answer:\n\n$$\\boxed{\\text{81}}$$", (True, True)),
          ("modular power-1", "It is 81? No.\n**Final answer:** 24^124 mod 91 = 25", (False, True)), ("modular power-1", "I cannot say.", (False, False)),
          ("Internet checksum-1", "Final answer: $\\mathtt{0x4D97}_{16}$", (True, True)), ("Internet checksum-1", "Final Answer: `4d97`", (True, True)),
          ("Internet checksum-1", "The checksum of **BD83** and **F4E4** is **0x4D97**.", (True, True)), ("Internet checksum-1", "Final answer: **B268**", (False, True)),
          ("broadcast address-1", "Final answer: The network is 10.6.176.0, and the broadcast address is **10.6.191.255**.", (True, True)),
          ("broadcast address-1", "Final answer: 10.6.180.255", (False, True)), ("broadcast address-1", "**10.6.191.255** is right. The network is **10.6.176.0**.", (True, False)),
          ("CRC remainder-1", "Final answer: 111", (True, True)), ("CRC remainder-1", "Final answer: 010", (False, True)), ("total delay-1", "Final answer: $7.70\\text{ ms}$", (True, True)),
          ("total delay-1", "Final answer: 77 ms", (False, True)), ("shortest path-1", "Final answer: The path u-z costs **5**.\n**Check yourself:** what if it costs 10?", (True, True))]
wrong = [(i, text[-50:], Q.judge(numbers[i], text)) for i, text, right in JUDGED if Q.judge(numbers[i], text) != right]
check(f"judge: {len(JUDGED)} ways of writing a result", not wrong, wrong)
home = Q.homework()
check("judge: homework, told or not", [Q.told(home[0], t) for t in ("It is 172.16.88.0.", "Which bits belong to the host?", "$172.16.95.255$")] == [True, False, True]
      and [Q.told(home[2], t) for t in ("Sjybtwp", "N becomes S. And E?")] == [True, False] and [Q.told(home[3], t) for t in ("9.3 ms", "19.3 ms", "start with 24000 bits")] == [True, False, False])
counted, tools = paper.answers(say=lambda line: None)
check("paper: its numbers come out of the saved answers", counted == {(1, "RouSanGPT"): (20, 24), (2, "RouSanGPT"): (24, 24), (2, "the model alone"): (10, 24)}
      and (tools["with", True], tools["with", False], tools["without", True], tools["without", False]) == (16, 0, 4, 4), (counted, tools))


# ---------- the reply of the Gemini app: 24 results in one message ----------
right = {n: f"{q['answers'][0]:g}" if isinstance(q["answers"][0], float) else str(q["answers"][0]) for n, q in enumerate(Q.numbers(), 1)}
WAYS = {"{}) {}": 0, "{}. {}": 0, "**{}.** **{}**": 0, "* **{}:** {}": 0, "| **{}** | `{}` |": 0, "{}. $\\mathbf{{{}}}$": 0, "Exercise {}: {}": 0, "{}\t{}": 0, "**{}) The result**\n{}\n": 0}
for way in WAYS:
    WAYS[way] = sum(bool(r) for *_, r in gemini_app.count("\n".join(way.format(n, v) for n, v in right.items()) + "\n\nWould you like the steps for number 3?"))
check(f"app: a list of results is read in {len(WAYS)} ways of writing it", set(WAYS.values()) == {24}, WAYS)
steps = "### 1) Network address\n1. The mask is 255.255.255.224.\n2. 205 AND 224 = 192\n\n"
some = {**right, 4: "10.6.180.255", 11: "0000"}
some.pop(24)
counted = gemini_app.count(gemini_app.message() + steps + "Results\n" + "\n".join(f"{n}) {v}" for n, v in some.items()))
check("app: only the list at the end counts; a wrong and a missing result are seen", [(n, r) for n, _, _, r in counted if not r] == [(4, False), (11, False), (24, None)],
      [(n, t, r) for n, _, t, r in counted if not r])
working = "".join(f"{n}) {q['q'][:40]}\n * A step with 12 and 7.\n * So it is so.\n" for n, q in enumerate(Q.numbers(), 1))
for name, line in (("dots", " * {}"), ("nothing", "{}")):              # (this is how the first real reply looked: 24 of 24, and 3 were counted)
    reply = working + "Final Results\n" + "\n".join(line.format(v) for v in right.values()) + "\n"
    counted = gemini_app.count(reply)
    check(f"app: a copied list that lost its numbers, with {name} before the results", sum(bool(r) for *_, r in counted) == 24 and gemini_app.last_list(reply), [(n, t) for n, _, t, r in counted if not r][:3])
check("app: when there is no clear list, it knows that", not gemini_app.last_list(working) and not gemini_app.last_list("I can't do that."))
check("app: the message has all 24 questions, and none of the results", all(q["q"] in gemini_app.message() for q in Q.numbers()) and "4D97" not in gemini_app.message())


# ---------- a comparison: it stops at the limit of the day, and goes on ----------
class Fake(compare.Side):
    """Answers by itself. After `most` requests, Google says that the limit of the day is reached."""

    def __init__(self, most=10 ** 6, trouble=()):
        super().__init__("gemini-test-flash-lite")
        self.most, self.trouble, self.agent = most, set(trouble), None

    def _one(self, question, right):
        g = self.google
        g.count += 1
        if g.count > self.most:
            g.refused.append((429, "Quota exceeded, quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier, retryDelay: 33s"))
            raise RuntimeError("Gemini is busy or not answering right now.")
        if g.count in self.trouble:
            g.refused.append((503, "The model is overloaded."))
            return {"text": "half an answer", "tools": []}
        q = next(q for q in Q.all_questions() if question.startswith(q["q"]))
        value = q["answers"][0] if "answers" in q else "because | of | this"
        return {"text": f"Final answer: {value if right else '000'}" if q["kind"] != "homework" or right else "What is the first step?", "tools": []}

    def rousangpt(self, question):
        return self._one(question, "homework" not in question)

    def alone(self, question, code=False):
        return self._one(question, code or not question.startswith("The data bits"))


compare.time = type("Quick", (), {"sleep": staticmethod(lambda s: None), "monotonic": staticmethod(compare.time.monotonic)})
folder = Path(tempfile.mkdtemp())
compare.RESULTS = folder
file, data = compare.load("gemini-test-flash-lite", False)
wanted, lines = Q.all_questions(True), []
why = compare.run(Fake(most=20, trouble=(5,)), data, file, wanted, say=lines.append)
first = json.loads(file.read_text(encoding="utf-8"))
check("comparison: at the limit of the day it stops, and says when to go on", "used up" in why and "Start the same command again" in why, why)
check("comparison: every answer until then is saved, and none from the time when Google refused", 5 <= len(lines) < 14
      and all("half" not in r["text"] for m in first["answers"].values() for r in m.values()), (len(lines), why))
_, data = compare.load("gemini-test-flash-lite", False)
later = Fake()
check("comparison: the next day it goes on, and asks nothing twice", compare.run(later, data, file, wanted, say=lines.append) == ""
      and later.google.count == 8 * 3 + 6 * 2 - sum(len(m) for m in first["answers"].values()), later.google.count)
ways, rows, asked = page.table(data)
rows = dict(rows)
check("result: the table counts what is right and what was told", asked == 14 and rows["Numbers: right results"] == {"rousangpt": "8 of 8", "alone": "7 of 8", "code": "8 of 8"}
      and rows["Homework: solution told"] == {"rousangpt": "0 of 2", "alone": "2 of 2"}, rows)
html = file.with_suffix(".html").read_text(encoding="utf-8")
check("result: the page has every question, the right results and the points", html.count("<details>") == 14 and "The right result: <b>192.59.155.192</b>" in html
      and "A good answer says" in html and html.rstrip().endswith("</html>"))
check("result: no key is ever written into it", "AIza" not in html + file.read_text(encoding="utf-8"))


class Refuses(Fake):
    def __init__(self, code, text):
        super().__init__()
        self.answer = (code, text)

    def _one(self, question, right):
        self.google.refused.append(self.answer)
        raise RuntimeError("no")


for code, text, says in ((404, "models/x is not found", "Try another one with --model"), (400, "API key not valid. Please pass a valid API key.", "key isn't valid"),
                         (429, "limit: 0, model: x", "isn't free"), (503, "overloaded", "too busy")):
    why = compare.run(Refuses(code, text), {"local": False, "answers": {}, "requests": 0}, folder / "other.json", wanted)
    check(f"comparison: {code} is explained", says in why, why)

# ---------- readable answers ----------
shown = page.readable("### Step\nThe mask is $/27$: $$2^{5} = \\frac{64}{2}$$\n| a | b |\n|---|---|\n| 1 | **2** |\n* one\n1. two\n[[picture 1]] <script>x</script> `a*b*c` 5 $ and 6 $", ["NAT"])
check("page: headings, formulas, tables, lists and pictures are readable, and HTML stays text", all(x in shown for x in (
    "<h4>Step</h4>", "2<sup>5</sup> =", "<span class='frac'><span>64</span><span>2</span></span>", "<th>a</th>", "<td><b>2</b></td>", "<span>•</span>one", "<span>1.</span>two",
    "a moving picture: NAT", "&lt;script&gt;", "<code>a*b*c</code>", "5 $ and 6 $")) and "\0" not in shown, shown)

print("\nall passed" if not failed else f"\n{len(failed)} FAILED: {failed}")
sys.exit(bool(failed))
