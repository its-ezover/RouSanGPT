"""The three tests of the paper (24 December 2026), so that everybody can repeat them.

    python evaluation/paper.py answers         counts the right results in the saved answers (Table III)
    python evaluation/paper.py calculators     eight calculators against the code of this folder: 8,000 cases, some seconds
    python evaluation/paper.py search          which search finds the right chapter (Table II), and the topic finder: about a minute

The saved answers are in results/paper-answers.json: 24 of version 3.1 (round 1), and 48 to new questions (round 2), half of
them by the corrected app and half by the same small model alone. The model was granite4:tiny-h, on a computer without a
graphics card. The model alone had the instruction to be a helpful tutor and to work step by step.
"""
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import questions as Q  # noqa: E402


def answers(say=print):
    """{(round, way): (right, all)}, and what a calculator changes."""
    saved = json.loads((HERE / "results" / "paper-answers.json").read_text(encoding="utf-8"))["answers"]
    asked = {(1, q["id"]): q for q in Q.numbers(5, 2026)} | {(2, q["id"]): q for q in Q.numbers()}
    right, total, tools = Counter(), Counter(), Counter()
    for a in saved:
        ok, _ = Q.judge(asked[a["round"], a["id"]], a["text"])
        total[a["round"], a["way"]] += 1
        right[a["round"], a["way"]] += ok
        if a["round"] == 1:
            tools["with" if a["tools"] else "without", ok] += 1
    for (number, way), n in sorted(total.items()):
        say(f"round {number}, {way}: {right[number, way]} of {n} right")
    say(f"round 1, answers with a calculator: {tools['with', True]} of {tools['with', True] + tools['with', False]} right, "
        f"without one: {tools['without', True]} of {tools['without', True] + tools['without', False]}")
    return {k: (right[k], n) for k, n in total.items()}, tools


def by_calculator(question):
    """The app's own calculator for a question with numbers: it reads the numbers out of the text, as the AI has to."""
    import extra_tools
    import more_tools
    import number_theory_tools
    import tools
    text, kind = question["q"], question["kind"]
    if "address" in kind:
        return tools.subnet_info(re.search(r"\d+\.\d+\.\d+\.\d+/\d+", text)[0])["network_address" if "network" in kind else "broadcast_address"]
    if kind == "total delay":
        bits, mbps, km = map(int, re.search(r"of (\d+) bits.*?of (\d+) Mbps and (\d+) km", text).groups())
        return tools.delay_calculation(bits, mbps * 1e6, km * 1000, 2e8)["total_delay_ms"]
    if kind == "CRC remainder":
        return more_tools.crc_calculate(*re.findall(r"\b[01]{4,8}\b", text)[:2])["crc_remainder"]
    if kind == "Internet checksum":
        both = [format(int(word, 16), "016b") for word in re.search(r"words (\w{4}) and (\w{4})", text).groups()]
        return extra_tools.internet_checksum_calculate(both)["checksum_hex"][2:].zfill(4)
    if kind == "shortest path":
        return more_tools.dijkstra_shortest_paths([f"{a}-{b}:{c}" for a, b, c in re.findall(r"(\w)-(\w) (\d+)", text)], "u")["shortest_distances"]["z"]
    if kind == "modular power":
        return number_theory_tools.modular_power(*re.search(r"(\d+)\^(\d+) mod (\d+)", text).groups())["result"]
    return number_theory_tools.modular_inverse(*re.search(r"of (\d+) modulo (\d+)", text).groups())["inverse"]


def calculators(each=1000, say=print):
    good, total = Counter(), Counter()
    for q in Q.numbers(each, 7):
        total[q["kind"]] += 1
        good[q["kind"]] += Q.same(q, by_calculator(q))
    for kind, n in total.items():
        say(f"{kind}: {good[kind]} of {n} the same")
    return sum(good.values()), sum(total.values())


def bank():
    """[(topic, question)]: the questions about ideas of the app's practice."""
    out = []
    for file in sorted((ROOT / "lesson_plans" / "questions").glob("*.txt")):
        topic = None
        for line in file.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                topic = line[2:].split()[0]
            elif line.startswith("? ") and topic:
                out.append((topic, line[2:].strip()))
    return out


def search(say=print):
    import agent
    import knowledge as K
    import topic_pack
    topics = {t["id"]: t for t in json.loads((ROOT / "course_map.json").read_text(encoding="utf-8"))["topics"]}
    asked = bank()
    first = sum([t["id"] for _, t in topic_pack.candidates(q)][:1] == [topic] for topic, q in asked)
    nothing = sum(not topic_pack.candidates(q) for _, q in asked)
    say(f"topic finder: the exact topic for {first} of {len(asked)} questions ({100 * first / len(asked):.1f}%), no topic for {nothing}")
    agent.warm_up()
    until = time.time() + 1200
    while K._sync_state["started"] and not K._sync_state["done"] and time.time() < until:
        time.sleep(.3)
    files = [f for f in K.PIECES if "study notes" in f]

    def notes(topic):
        t = topics.get(topic) or {}
        course = {"networks": "Networks Ch", "crypto": "Crypto Ch"}.get(t.get("course"))
        return next((f for f in files if course and f.startswith(f"{course}{t['chapter']} ")), None)
    wanted = [(q, notes(topic)) for topic, q in asked if notes(topic)]
    hits = {way: [0, 0, 0.0] for way in ("words only", "meaning only", "both")}
    for q, right in wanted:                      # the same steps as knowledge.search
        by_words = [p for p in K._keyword(q, files, 15) if not K.is_toc(p[3]) and K.coverage(q, p[3]) >= .5][:10]
        by_meaning = [p for p in K._meaning(K._chroma["embedder"]([q]), files, 10) if not K.is_toc(p[3])]
        for way, found in (("words only", by_words), ("meaning only", by_meaning), ("both", K._fuse([by_meaning, by_words], 10))):
            place = next((i for i, p in enumerate(found) if p[1] == right), None)
            if place is not None:
                hits[way][0] += place == 0
                hits[way][1] += place < 3
                hits[way][2] += 1 / (place + 1)
    n = len(wanted)
    for way, (one, three, rank) in hits.items():
        say(f"{way}: the right chapter first for {100 * one / n:.1f}% of {n} questions, in the first three for {100 * three / n:.1f}%, MRR {rank / n:.3f}")
    return hits, n


if __name__ == "__main__":
    from compare import right_python
    right_python()
    os.environ["ROUSANGPT_DATA_DIR"] = str(HERE / "data")          # its own folder, so your chats and files stay as they are
    (HERE / "data").mkdir(exist_ok=True)
    sys.path.insert(0, str(ROOT))
    parts = {"answers": answers, "calculators": calculators, "search": search}
    chosen = [a for a in sys.argv[1:] if a in parts] or list(parts)
    for part in chosen:
        print(f"\n{part.upper()}", flush=True)
        parts[part]()
