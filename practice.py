"""Practice questions that know the typical mistakes.

    question("go_back_n", seed=5, level=1)      one question, ready to show
    round_of("go_back_n", 5)                    five questions, never the same one twice
    topics()                                    the topics that have questions

Two kinds. Number questions are made fresh every time: the numbers are random, the answer is
calculated by code, never by an AI. Their wrong answers are not random: each one is what you get
with one typical mistake, so the app can say which mistake it was. Questions about ideas are
written by hand (lesson_plans/questions/*.txt), with a reason for every choice.

At level 2 the numbers are harder and the student types the answer instead of choosing it.

A maker is a function (rng, hard) -> ask(...), listed under its topic with @makes("topic").
"""
import random
import re
from functools import lru_cache
from pathlib import Path

import courses

HERE = Path(__file__).resolve().parent
BANK = HERE / "lesson_plans" / "questions"
MAKERS = {}                             # topic -> [maker, ...]


class Again(Exception):
    """These random numbers make a bad question: try the next ones."""


def makes(*topics):
    def keep(f):
        for t in topics:
            MAKERS.setdefault(t, []).append(f)
        return f
    return keep


def number(v, digits=2):
    """1500 -> "1,500", 0.0266 -> "0.027": never more digits than a student needs."""
    v = float(v)
    if v and abs(v) < 1:
        import math
        digits = max(digits, digits - 1 - math.floor(math.log10(abs(v))))
    return f"{v:,.{digits}f}".rstrip("0").rstrip(".") if digits else f"{v:,.0f}"


def ask(skill, text, right, wrong, hint, steps, unit="", typed=True, table=None, picture=None, digits=2, plain=False):
    """right = (value, why); wrong = [(value, why), ...], one typical mistake each. A value is a
    number (shown with the unit) or a text. table = [head, rows]; picture = one scene for the stage.
    plain: 1500, not 1,500 (sequence numbers)."""
    def option(v, why):
        if not isinstance(v, (int, float)):
            return {"text": str(v), "value": v, "why": why}
        said = unit[:-1] if v == 1 and unit.endswith("s") and unit not in ("ms", "s", "µs", "Mbps") else unit
        return {"text": (str(v) if plain else number(v, digits)) + (said if said == "%" else f" {said}" if said else ""), "value": v, "why": why}

    good, bad, seen = option(*right), [], set()
    seen.add(good["text"].lower())
    for w in wrong:
        o = option(*w)
        near = isinstance(o["value"], (int, float)) and isinstance(good["value"], (int, float)) and \
            not (isinstance(o["value"], int) and isinstance(good["value"], int)) and abs(o["value"] - good["value"]) <= .012 * abs(good["value"])
        if o["text"].lower() in seen or near or isinstance(o["value"], (int, float)) and o["value"] < 0 <= good["value"]:
            continue
        seen.add(o["text"].lower())
        bad.append(o)
    if len(bad) < 2:
        raise Again(f"{skill}: only {len(bad)} wrong answers")
    return {"skill": skill, "question": text, "right": good, "wrong": bad, "hint": hint, "steps": steps, "unit": unit, "typed": typed,
            "table": table, "picture": picture}


@lru_cache(maxsize=1)
def bank():
    """{topic: [{"q", "right": (text, why), "wrong": [(text, why), ...], "hint"}]} from the text files."""
    out = {}
    for path in [*sorted(BANK.glob("*.txt")), *courses.files("questions.txt")]:
        topic = q = None
        for line in path.read_text(encoding="utf-8").splitlines():
            kind, text = line[:2], line[2:].strip()
            if re.fullmatch(r"# [a-z0-9_]+", line.rstrip()):
                topic, q = text, None
            elif topic and kind == "? ":
                q = {"q": text, "right": None, "wrong": [], "hint": ""}
                out.setdefault(topic, []).append(q)
            elif q and kind == "+ ":
                q["right"] = tuple(p.strip() for p in text.split(" | ", 1))
            elif q and kind == "- ":
                q["wrong"].append(tuple(p.strip() for p in text.split(" | ", 1)))
            elif q and kind == "! ":
                q["hint"] = text
    return out


def _load():
    import practice_crypto  # noqa: F401
    import practice_networks  # noqa: F401


@lru_cache(maxsize=1)
def topics():
    _load()
    return frozenset(MAKERS) | frozenset(bank())


def _ready(topic, q, kind, rng, level):
    """The question as the page needs it: choices in a random order, or a box to type in."""
    wrong = q["wrong"]
    wrong = wrong if len(wrong) <= 3 else [wrong[i] for i in sorted(rng.sample(range(len(wrong)), 3))]
    choices = [q["right"], *wrong]
    rng.shuffle(choices)
    return {"topic": topic, "skill": q["skill"], "kind": kind, "question": q["question"], "choices": choices, "answer": choices.index(q["right"]),
            "known_mistakes": q["wrong"], "hint": q["hint"], "steps": q["steps"], "unit": q.get("unit", ""), "typed": bool(level > 1 and q.get("typed")), "exact": isinstance(q["right"]["value"], int),
            "table": q.get("table"), "picture": q.get("picture")}


def _written(topic, k):
    b = bank()[topic][k]
    options = [{"text": text, "value": text, "why": why} for text, why in [b["right"], *b["wrong"]]]
    return {"skill": f"{topic}/{k}", "question": b["q"], "right": options[0], "wrong": options[1:], "hint": b["hint"], "steps": []}


def makers(topic):
    """Every source of questions of a topic: (name, "number" | "idea", make)."""
    _load()
    out = [(f.__name__, "number", f) for f in MAKERS.get(topic, [])]
    out += [(f"{topic}/{k}", "idea", (lambda rng, hard, k=k: _written(topic, k))) for k in range(len(bank().get(topic, [])))]
    return out


def question(topic, seed=None, level=1, name=None):
    """One question about a topic, or None. The same seed always gives the same question.
    name: ask the same thing again, with new numbers (after a mistake)."""
    all_makers = makers(topic)
    if not all_makers:
        return None
    seed = random.randrange(1 << 30) if seed is None else seed
    pick = [m for m in all_makers if m[0] == name] or all_makers
    for k in range(60):
        rng = random.Random(f"{topic}/{seed}/{k}")
        name_, kind, make = pick[rng.randrange(len(pick))]
        try:
            q = make(rng, level > 1)
        except Again:
            continue
        return {**_ready(topic, q, kind, rng, level), "name": name_, "seed": seed}
    return None


def round_of(topic, count=5, seed=None, level=1):
    """A practice round: every source of the topic once before any comes twice, ideas and numbers mixed."""
    seed = random.randrange(1 << 30) if seed is None else seed
    all_makers = makers(topic)
    if not all_makers:
        return []
    rng, order = random.Random(seed), []
    numbers, ideas = [m[0] for m in all_makers if m[1] == "number"], [m[0] for m in all_makers if m[1] == "idea"]
    rng.shuffle(numbers)
    rng.shuffle(ideas)
    while len(order) < count and (numbers or ideas):       # an idea first: what it means before what it costs
        if ideas:
            order.append(ideas.pop())
        if numbers and len(order) < count:
            order.append(numbers.pop())
    again = [m[0] for m in all_makers if m[1] == "number"]
    while len(order) < count and again:                    # number questions are new each time; written ones are not repeated
        order.append(again[len(order) % len(again)])
    out, seen = [], set()
    for k, n in enumerate(order):
        for extra in range(20):
            q = question(topic, seed * 31 + k * 101 + extra, level if k < 3 else max(level, 2), n)
            key = q and f"{q['question']}{q['table']}{q['picture']}"
            if q and key not in seen:
                seen.add(key)
                out.append(q)
                break
    return out


def mixed(wanted, count=5, seed=None, level=1):
    """One question from each of these topics (a chapter, or what needs another look)."""
    rng = random.Random(random.randrange(1 << 30) if seed is None else seed)
    have = [t for t in wanted if t in topics()]
    pick = have if len(have) <= count else rng.sample(have, count)
    while pick and len(pick) < count:
        pick = pick + have[: count - len(pick)]
    out = [question(t, rng.randrange(1 << 30), level) for t in pick]
    return [q for q in out if q]
