"""Drafts lesson plans (lesson_plans.py) with Gemini, from the course's own slides.

    python make_lesson_plans.py --list                     the topics (sections) of each chapter's slides
    python make_lesson_plans.py "web caching" "RSA"        drafts these topics' plans
    python make_lesson_plans.py --chapter 2                drafts every topic of chapter 2
    python make_lesson_plans.py --five                     the first five: web caching, IP subnetting,
                                                           DNS, TCP 3-way handshake, RSA
    add --force to draft a topic again (its draft is replaced; a reviewed plan never is)

It reads the slide titles of each chapter from the course database and groups them into
topics (a run of slides about one subject), then asks Gemini for one plan per topic,
using ONLY those slides, the app's figures and calculators, and key_facts.json. Drafts
go to lesson_plans/drafts/. A plan is used for videos only after it is reviewed and
moved to lesson_plans/ (by hand: read it, fix it, move it).

The course database is the app's (ROUSANGPT_DATA_DIR, the installed app's data by default).
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if not os.environ.get("ROUSANGPT_DATA_DIR"):
    os.environ["ROUSANGPT_DATA_DIR"] = str(Path.home() / ".local/share/RouSanGPT/data")
sys.path.insert(0, str(HERE))
os.chdir(os.environ["ROUSANGPT_DATA_DIR"])

from pydantic import BaseModel  # noqa: E402

import course_facts  # noqa: E402
import knowledge  # noqa: E402
import lesson_plans  # noqa: E402
import topic_scope  # noqa: E402
import video_rules  # noqa: E402
import video_tools  # noqa: E402

FIVE = ["web caching", "IP subnetting", "DNS", "TCP 3-way handshake", "RSA"]
CALCULATOR_OF = {"web caching": "web_caching", "ip subnetting": "ip_subnet", "tcp 3-way handshake": "tcp_handshake",
                 "rsa": "rsa"}
_NOT_A_TOPIC = re.compile(r"\boutline\b|^chapter \d|^\s*$|^next\b|^summary\b|^roadmap\b|questions?\s*$|^P\d+\b|"
                          r"\bhomework\b|^q\d|^[\w ]+ \d+-\d+\s*$|^R\d+\b|^[a-z]\.\s|^quiz|^animation|"
                          r"\banswer\b|red notes|^[A-Za-z_]+\s*=", re.I)   # (footers, homework, answers)


class DraftScene(BaseModel):
    title: str
    slides: list[str]
    picture: str
    inputs: list[str]
    calculator: str
    must_say: list[str]


class DraftPrediction(BaseModel):
    before_scene: int
    question: str
    answer: str


class DraftPause(BaseModel):
    question: str
    answer: str
    answer_from: str


class DraftPlan(BaseModel):
    topic: str
    aliases: list[str]
    scenes: list[DraftScene]
    prediction: DraftPrediction
    pause_question: DraftPause
    never_say: list[str]


# ---------- the topics of each chapter ----------
def _root(title):
    """A slide title without its "(more)", "example", "cont." and numbering: slides with the
    same root are one topic."""
    t = re.sub(r"\(.*?\)|\bcont(?:inued|\.)?\b|\bmore (?:about|on)\b|\bexample\b|[:\-–…].*$|\.\.\.+", " ", title,
               flags=re.I)
    return re.sub(r"\s+", " ", t).strip().lower()


def chapter_topics():
    """{deck: [(topic title, [slide numbers])]}: runs of slides with the same title root."""
    out = {}
    for deck in knowledge.SOURCES.get("slides") or []:
        runs = []
        for number, title, _ in topic_scope._deck(deck):
            if _NOT_A_TOPIC.search(title.strip()):
                continue
            root = _root(title)
            if runs and (runs[-1][0] == root or root in runs[-1][0] or runs[-1][0] in root) and \
                    number - runs[-1][2][-1] <= 2:
                runs[-1][2].append(number)
            else:
                runs.append((root, title.strip(), [number]))
        out[deck] = [(title, numbers) for _, title, numbers in runs]
    return out


ALIASES = {"web caching": ["web cache", "proxy server", "caching example", "conditional GET"],
           "ip subnetting": ["subnet", "subnets", "CIDR", "subnet mask", "hierarchical addressing"],
           "dns": ["DNS", "domain name system", "name resolution"],
           "tcp 3-way handshake": ["3-way handshake", "three-way handshake", "connection management"],
           "rsa": ["RSA", "public-key encryption", "public key cryptography"]}


_HOMEWORK = re.compile(r"^(?:P|R|Q)\d+\b|^quiz|\banswer\b|^[a-z]\.\s", re.I)


def topic_slides(topic, most=12):
    """[(deck, number, title, text)] of the slides about a topic: its section in its
    chapter (topic_scope), and the slides of that chapter whose title names the topic or
    one of its aliases. Never a homework or quiz slide, and none at all for a topic that
    is not in the slides' chapters (a cryptography topic: figures and bullets instead)."""
    chapter = topic_scope.topic_chapter(topic)
    words = [topic, *ALIASES.get(topic.lower(), [])]
    found = set(topic_scope.section_slides(topic) or ())
    for name in knowledge.SOURCES.get("slides") or []:
        if chapter is None or not re.search(rf"chapter[_ ]?{chapter}(?!\d)", name, re.I):
            continue
        for number, title, _ in topic_scope._deck(name):
            if any(re.search(rf"\b{re.escape(w)}", title, re.I) for w in words):
                found.add((name, number))
    out = []
    for name, number in sorted(found):
        deck = {n: (t, x) for n, t, x in topic_scope._deck(name)}
        title, text = deck.get(number, ("", ""))
        if _HOMEWORK.search(title.strip()) or (_NOT_A_TOPIC.search(title.strip()) and not any(
                re.search(rf"\b{re.escape(w)}", title, re.I) for w in words)):
            continue                              # a homework, quiz or footer slide
        out.append((name, number, title, text))
    return out[:most]


# ---------- the prompt ----------
PROMPT = """You are a university teacher planning a short teaching video about "{topic}" for
the course's students. Plan it as a LESSON PLAN: its scenes in teaching order, and for
each scene which of the course's slides or which of the app's figures it shows, and the
facts it MUST SAY. Another step writes the sentences later; you only plan.

Use ONLY these sources:
THE COURSE'S SLIDES about this topic (refer to one as "file#number", exactly as listed):
{slides}

THE APP'S FIGURES (picture "explainer:<kind>" or "anim_explainer:<kind>", with their inputs):
{kinds}

THE APP'S MESSAGE EXCHANGES (picture "sequence:<name>" or "anim_message_exchange:<name>"):
{sequences}

THE CALCULATOR of this topic ("{calculator}"), its facts and values (a "{{name}}" in inputs,
must_say, questions or answers is replaced by the value; use that, never compute a number):
{facts}

THE KEY FACTS the course says students must hear (key_facts.json):
{key_facts}

The rules every video follows:
{rules}

Plan rules:
- 4 to 7 scenes: a short introduction first (picture "none" or the topic's first slide),
  a short summary last (picture "none"); every other scene teaches ONE part of the topic.
- picture: "course_slide" with "slides": ["file#number"] when a listed slide shows the
  scene's subject; else a figure or message exchange that shows exactly the scene's
  subject; else "none" (bullets). Never a slide of another topic.
- calculator: "{calculator}" for a scene that works out numbers, else "".
- must_say: 1 to 4 short facts per scene (at most 15 words each), taken from the slides,
  the key facts or the calculator; with their exact numbers. Every key fact appears in
  one scene's must_say.
- prediction: before the scene that works out the main result, a question the student
  can guess ("Will the cache be faster or slower than the 154 Mbps link?"), and its
  answer. They must be able to reason it out from the question alone: never a detail of
  an analogy or a name to remember. pause_question: a question about the main idea that needs a number when the
  topic has a calculation, with "answer_from": "calculator" and an answer made of
  calculator values ({{name}}), else "answer_from": "".
- never_say: 1 to 4 statements that are WRONG and that students often believe.
- aliases: other names a student uses for this topic (3 to 6)."""


def draft(topic, force=False):
    """Drafts one topic's plan into lesson_plans/drafts/ (the file), or None."""
    slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")
    target = lesson_plans.DRAFTS_DIR / f"{slug}.json"
    if (lesson_plans.PLANS_DIR / f"{slug}.json").exists():
        print(f"  {topic}: has a reviewed plan, not drafted again")
        return None
    if target.exists() and not force:
        print(f"  {topic}: a draft exists ({target.name}); --force drafts it again")
        return target
    slides = topic_slides(topic)
    calculator = CALCULATOR_OF.get(topic.lower(), "")
    facts, values = course_facts.calculate(calculator) if calculator else ({}, {})
    import video_tools as vt
    entry = course_facts.key_facts(topic) or {}
    prompt = PROMPT.format(
        topic=topic,
        slides="\n".join(f"- {name}#{n}: {title}\n    {re.sub(r'\s+', ' ', text)[:500]}" for name, n, title, text in
                         slides) or "(none: this topic has no slides in the course; use figures, exchanges or "
                                    "bullets)",
        kinds=video_tools.visual_kit.kinds_text(),
        sequences="\n".join(f"- {name}: {seq[1]}: {'; '.join(seq[3])}" for name, seq in vt.SEQUENCES.items()),
        calculator=calculator or "none",
        facts="\n".join(f"- {n}: {v}" for n, v in facts.items()) +
              ("\nvalues: " + json.dumps(values) if values else "") if facts else "(none)",
        key_facts=json.dumps({k: entry.get(k) for k in ("facts", "must_cover", "conclusion") if entry.get(k)},
                             indent=1)[:4000] if entry else "(none)",
        rules=video_rules.VIDEO_RULES)
    got = video_tools._ask_json(prompt, DraftPlan, f"lesson plan of {topic}")
    if got is None:
        print(f"  {topic}: Gemini did not answer")
        return None
    plan = got.model_dump()
    plan["topic"] = topic if topic[0].isupper() else topic.capitalize() if topic.islower() else topic
    plan["chapter"] = topic_scope.topic_chapter(topic) or ""
    plan["calculator"] = calculator
    plan["slide_typos"] = []
    known = {f"{name}#{n}" for name, n, _, _ in slides}
    for scene in plan["scenes"]:                  # never a slide that was not offered
        bad = [s for s in scene["slides"] if s not in known]
        if bad:
            print(f"  {topic}: scene '{scene['title']}' named slides it was not given: {bad} (left out)")
        scene["slides"] = [s for s in scene["slides"] if s in known]
        if scene["picture"] == "course_slide" and not scene["slides"]:
            scene["picture"] = "none"
    if not plan["pause_question"]["question"]:
        plan["pause_question"] = None
    lesson_plans.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    checked = lesson_plans.load(target)
    print(f"  {topic}: drafted {target.relative_to(HERE)} ({len(plan['scenes'])} scenes)"
          + ("" if checked else " - BUT IT DOES NOT LOAD: fix it by hand"))
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topics", nargs="*")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--chapter", type=int)
    ap.add_argument("--five", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    if args.list:
        for deck, topics in chapter_topics().items():
            print(deck)
            for title, numbers in topics:
                print(f"  {title[:60]:60}  slides {numbers}")
        return
    topics = list(args.topics)
    if args.five:
        topics += FIVE
    if args.chapter:
        for deck, found in chapter_topics().items():
            if re.search(rf"chapter[_ ]?{args.chapter}(?!\d)|ch{args.chapter}(?!\d)", deck, re.I):
                topics += [title for title, _ in found]
    if not topics:
        ap.print_help()
        return
    for topic in dict.fromkeys(topics):
        draft(topic, args.force)


if __name__ == "__main__":
    main()
