"""A chapter in the chat, one slide at a time: "explain chapter 6", then "next", "next", ...

The tutor explains one slide with everything on it, and stops. The student asks something in between, goes on, goes
back, jumps ("slide 27") or stops, and can go on another day: the chat remembers the place.

When the student has added the slides of the chapter, the steps are the slides. Without slides, they are the parts of
the course guide, which need no AI. This file decides what a message wants and what the steps are; agent.py asks the AI.
"""
import re

import chapter_lessons
import course_guide
import course_map
import detail_check
import knowledge
import slide_images
import slide_prints
import topic_pack

# how one slide is explained: the pattern of a good tutor
NOTE = """You take the student through the lecture slides, ONE slide at a time. Explain only this slide now: {place}, "{title}". Take your time. This is
a full explanation, not a summary.
First look at the slide and at every picture on it, and write one line that the app takes away again:
[[seen: every point; every label, number, name and formula, also the small ones inside the pictures; separated by semicolons]]
Then explain ALL of them. The app compares this list with your explanation, so that no detail gets lost.
Use this pattern, and leave out a part that does not fit this slide (a title slide needs three sentences):
1. "# <the name of the slide> ({where})"
2. The main idea in one or two short sentences, with the key words in bold.
3. How it works: everything on the slide, in its order, each term, each row, each arrow of a figure.
4. "**Example ({example})**": worked out completely with the slide's own numbers, or the numbers of an earlier slide. Show the numbers in a small
   table, and do one step in every detail, for example in bits. Use a calculator tool for every calculation.
5. If the slide has a phrase that a student can't understand ("column by column", "inverse"), quote it as a bold line and say what it means here, with
   something the student already knows, for example 2 * 4 = 1 in mod 7. Check a claim with numbers, and end with ✅ when it is right.
6. The questions a good student would ask, each as a bold line with a short answer: Why is it needed? What happens without it? How do we undo it? If something has to be learned by heart, say the smallest part that is enough.
7. "**For the exam**": two to four short bullets to know by heart.{exam}
8. "**Your turn:** " and one small question with new numbers, as the last line. Never give its answer.
Picture: if the slide shows a process, an exchange, a path or a structure, put one ready picture that shows exactly this, or call an animation tool.
Never draw with letters and dashes. Say nothing about the next slide: the app does that. {before}"""
# when something of the slide is not in the explanation
LEFT = """(The app: your explanation of this slide leaves these out:
{left}
Explain each of them now, as a bullet with one to three short sentences: what it is, and why it stands on the slide. Use the language of your explanation.
Only these bullets: no heading, no greeting, no picture, no question at the end, and nothing that you have explained already. If one of them is only
a page number, a name of a person or a part of the design, leave it out.)"""
SAYS_EXAM = " Past exams asked about this. Say exactly what they asked, and how to answer it. The questions:\n{questions}\n  "


# ---------- the steps ----------
_GOES_ON = re.compile(r"(?:[&,:–-]|\b(?:and|or|of|the|a|an|in|for|with|to|on|by|vs\.?|over|using|between))$", re.I)      # a title that was cut between two lines


_BULLET = re.compile("[\uf000-\uf0ff\u2022\u25aa\u25a1\u25cf]")                                    # the signs in front of a point


def _title(lines, most=70):
    """The name of a slide: its first line that can be one, and the next line when the name goes on there."""
    for k, raw in enumerate(lines):
        line = _BULLET.split(raw.lstrip("\uf000\uf0a7\u2022 "))[0].strip(" -:#") if not _BULLET.match(raw) else ""
        if len(re.sub(r"[\W\d_]", "", line)) >= 3 and not re.match(r"[*(a-z]", line):         # (a note, a remark, the middle of a sentence)
            after = lines[k + 1].strip() if k + 1 < len(lines) and not _BULLET.match(lines[k + 1]) else ""
            if after and len(line) + len(after) < most and (_GOES_ON.search(line) or len(line.split()) <= 2 and len(after.split()) <= 3 and re.match(r"[A-Z][a-z]", after)):
                line += " " + after.strip(" -#")
            return line if len(line) <= most else line[:most].rsplit(" ", 1)[0] + "…"
    return ""


def _section_title(file, n):
    """A slide that is only a picture gets the name of the lesson's section about it."""
    topic, sections = slide_prints.lesson(file, n)
    return course_guide._plan(topic["id"]).scenes[sections[0]].title if topic else ""


def slides(file):
    """The slides of a file worth explaining: [{"n", "title", "text", "same"}]. Empty slides and outlines are left out, and
    slides that build up one picture step by step count as one: the last of them has everything ("same": their numbers)."""
    texts, lines, out = slide_prints.texts(file), slide_prints.lines(file), []
    for n in range(1, max(slide_images.slide_count(file) or 0, max(texts, default=0)) + 1):
        text = texts.get(n, "")
        if not text.strip() and slide_images.is_blank(file, n) or n > 1 and text and knowledge.is_toc(text):
            continue
        step = {"n": n, "title": _title(lines.get(n, [])) or _section_title(file, n) or "a picture", "text": text, "same": [n]}
        old, new = set(knowledge.words(out[-1]["text"])) if out else set(), set(knowledge.words(text))
        if out and not text.startswith("(Page ") and len(old) >= 4 and out[-1]["title"] == step["title"] and len(old & new) >= .9 * len(old):
            step["same"] = [*out.pop()["same"], n]
        out.append(step)
    return out


def parts(course, chapter):
    """The parts of the course guide for a chapter: [{"n", "title", "topic", "index", "last"}]"""
    out = []
    for t in course_guide.topics():
        if course_map.inside(t, course, chapter):
            sections = course_guide.page(t["id"], lesson=False)["sections"]
            out += [{"n": len(out) + k + 1, "title": s["title"], "topic": t["id"], "index": s["index"], "last": s is sections[-1]} for k, s in enumerate(sections)]
    return out


def deck(course, chapter):
    """The student's slides of a chapter, or None. Two courses can both have a chapter 6: the words of the slides decide."""
    if course in course_map.LABS or not chapter or chapter >= course_map.HANDS_ON:
        return None
    having = {t["course"] for t in course_map.topics() if t["chapter"] == chapter and t["course"] not in course_map.LABS}
    about = {c: set(knowledge.words(" ".join(t["title"] + " " + t["chapter_title"] for t in course_map.chapter_topics(c, chapter)))) for c in having}
    found = []
    for file in sorted(knowledge.SOURCES.get("slides", [])):
        if knowledge.chapter_reference(file) == chapter:
            said = set(knowledge.words(file + " " + " ".join(knowledge._headings(file))))
            points = {c: len(said & words) / max(1, len(words)) for c, words in about.items()}
            if points.get(course, 0) >= max(points.values(), default=0):
                found.append(file)
    # last year's slides and the new ones: the file that was added last, but not a small extra file with a few pages
    long = max((knowledge.PIECES.get(f, 0) for f in found), default=0)
    return max((f for f in found if knowledge.PIECES.get(f, 0) * 2 >= long), key=_added, default=None)


def _added(file):
    try:
        return (slide_images.MATERIALS / file).stat().st_mtime
    except OSError:
        return 0


def steps(tour):
    return slides(tour["file"]) if tour.get("file") else parts(tour["course"], tour["chapter"])


def nothing_lost(text, step, again, language="english"):
    """The explanation of a slide, with everything that stands on the slide. The app compares the words of the slide, and what the
    AI has read in its pictures, with the explanation. What is missing is explained in a second answer, and if that doesn't work, it is
    shown as it stands on the slide. again(request): one more answer of the AI; None: a model on this computer, too slow for that."""
    text, seen = detail_check.split_seen(text)
    if len(knowledge.words(text)) < 15 or len(knowledge.words(step["text"])) < 8 and not seen:          # a title slide, or no explanation at all
        return text
    lines = slide_prints.clean({1: step["text"]})[1]
    left = detail_check.missed([*lines, *seen], text)[:12]
    if not left:
        return text
    print(f"  (slide {step['n']}: {len(left)} details are missing)", flush=True)
    try:
        more = detail_check.split_seen(again(LEFT.format(left="\n".join(f"- {x}" for x in left))) or "")[0].strip() if again else ""
    except Exception as e:                                # too many requests just now: the explanation is still good
        print(f"  (no second answer: {str(e)[:120]})", flush=True)
        more = ""
    points = [x for x in more.splitlines() if re.match(r"\s*[-*\u2022] ", x)]
    if not points or re.search(r"^#|\*\*(?:Your turn|For the exam)", more, re.M):       # (an excuse, or a new explanation of everything)
        more = "\n".join(f"- {x}" for x in left)
    title = "**كمان على هاد السلايد**" if language == "arabic" else "**Also on this slide**"
    at = min((k for k in (text.rfind("**For the exam"), text.rfind("**Your turn")) if k > 0), default=len(text))
    return "\n\n".join(x for x in (text[:at].rstrip(), f"{title}\n\n{more}", text[at:].strip()) if x)


# ---------- what does the message want? ----------
_EXPLAIN = r"(?:explain|teach me|go (?:through|over)|walk me through|take me through|help me (?:understand|study)|study|learn|cover|understand)"
_START = re.compile(rf"\b{_EXPLAIN}\b[^.?!\n]{{0,70}}\b(?:chapter|chap|ch\.? ?\d|lab)\b|(?:اشرح|إشرح|شرح|علمني|فهمني)[^.؟!\n]{{0,50}}(?:شابتر|تشابتر|الفصل|الوحدة|لاب)", re.I)
_BY_SLIDE = re.compile(r"\bslides? (?:by|after|for) slides?\b|\b(?:one|each|every) slide(?: at a time| in order)?\b|\bone slide\b|سلايد (?:سلايد|ورا سلايد|بسلايد)|كل سلايد", re.I)
_NOT_THIS = re.compile(r"\b(?:summar\w*|quiz|test me|practi[cs]e|questions?|cheat ?sheet|video|lesson|watch|play|mp4)\b|ملخص|لخص|فيديو|كويز|أسئلة", re.I)
_NEXT = re.compile(r"\W*(?:(?:ok(?:ay)?|yes|sure|great|thanks|now|and)[\s,.!]+)*(?:next|go on|continue|move on|go ahead|keep going|carry on)(?: (?:slide|one|part|please|to the next(?: (?:slide|one|part))?))*\W*|\W*(?:التالي|الجاي|اللي بعده|كمل|كملي|يلا كمل)(?: (?:سلايد|لو سمحت))?\W*", re.I)
_YES = re.compile(r"\W*(?:yes|yeah|yep|yup|ok(?:ay)?|sure|of course|let'?s go|go|y|اه|آه|أيوه|ايوا|نعم|يلا|طيب|ماشي|أكيد)(?:[\s,.!]*(?:please|لو سمحت))?\W*", re.I)
_BACK = re.compile(r"\W*(?:go )?(?:back|previous)(?: (?:slide|one|part|please))*\W*|\W*(?:السابق|ارجع|اللي قبله)\W*", re.I)
_STOP = re.compile(r"\W*(?:no(?:pe)?(?:[\s,.!]*(?:thanks?|thank you|not now))?|stop(?: here)?|enough|not now|later|that'?s (?:all|enough)|pause|لا|خلص|بكفي|بعدين)\W*", re.I)
_RESUME = re.compile(r"\b(?:continue|go on|resume|carry on)\b[^.?!\n]{0,30}\b(?:chapter|slides?|lab|where)\b|كمل[^.؟!\n]{0,20}(?:شابتر|سلايد|لاب)", re.I)
_JUMP = re.compile(r"\W*(?:(?:go|jump|skip|take me) to |show me |explain )?(?:slide|page|part|سلايد) ?#?(\d{1,3})\W*", re.I)


def wanted(text, tour, waiting=False):
    """What a message wants from the tour: "next", "back", "stop", "resume", a number to jump to, or None.
    waiting: the last answer has just asked "next?", so a plain "yes" or "no" is the answer to that."""
    text = str(text or "").strip()
    if not tour or len(text) > 90:
        return None
    if _RESUME.search(text) and (not tour["on"] or not _NEXT.fullmatch(text)):
        named = chapter_lessons.asked(text)
        return "resume" if not named or named == (tour["course"], tour["chapter"]) else None
    if not tour["on"]:
        return None
    if _NEXT.fullmatch(text) or waiting and _YES.fullmatch(text):
        return "next"
    if _BACK.fullmatch(text):
        return "back"
    if waiting and _STOP.fullmatch(text) or re.fullmatch(r"\W*stop(?: here)?\W*", text, re.I):
        return "stop"
    jump = _JUMP.fullmatch(text)
    return int(jump[1]) if jump else None


def starts(text, earlier=()):
    """(course, chapter) or a file of the student that a message wants explained slide by slide; "" when it does not say
    which one; None when it wants something else ("explain NAT", "a video about chapter 3", "explain chapter 4 slide 14")."""
    text = re.sub(r"\s+", " ", str(text or ""))
    if _NOT_THIS.search(text) or not (_START.search(text) or _BY_SLIDE.search(text)):
        return None
    if knowledge.slide_reference(text) and not _BY_SLIDE.search(text):
        return None
    named = re.sub(r"[\W_]+", " ", text.lower())
    for file in sorted(knowledge.SOURCES.get("slides", []), key=len, reverse=True):
        stem = re.sub(r"[\W_]+", " ", re.sub(r"\.\w+$", "", file).lower()).strip()
        if len(stem) > 5 and stem in named:
            return file
    lab = next((c for c in course_map.named(text) if c in course_map.LABS), None)
    if lab and not chapter_lessons._CHAPTER.search(text):
        return lab, 0
    text = _BY_SLIDE.sub(" ", text)                       # ("slide by slide" names no slide)
    return chapter_lessons.asked(text if chapter_lessons._SAYS_CHAPTER.search(text) or chapter_lessons._CHAPTER.search(text) else text + " chapter", earlier)


def begin(which):
    """A new tour, or None when there is nothing to explain."""
    if isinstance(which, str):
        chapter = knowledge.chapter_reference(which)
        tour = {"course": "", "chapter": chapter or 0, "file": which, "title": re.sub(r"[_\s]+", " ", re.sub(r"\.\w+$", "", which))}
    else:
        course, chapter = which
        topics = course_map.chapter_topics(course, chapter)
        if not topics:
            return None
        tour = {"course": course, "chapter": chapter, "file": deck(course, chapter), "title": chapter_lessons._title(course, chapter)}
    all_ = steps(tour)
    return {**tour, "at": all_[0]["n"], "on": True, "shown": []} if all_ else None


def move(tour, want):
    """The step that the message leads to (and the tour stands there now), or None at the end."""
    all_ = steps(tour)
    k = next((i for i, s in enumerate(all_) if s["n"] >= tour["at"] or tour["at"] in s.get("same", ())), len(all_) - 1)
    if isinstance(want, int):
        k = next((i for i, s in enumerate(all_) if want in s.get("same", [s["n"]]) or s["n"] >= want), len(all_) - 1)
    elif want == "next":
        k += 1
    elif want == "back":
        k = max(0, k - 1)
    if k >= len(all_):
        return None
    tour["at"], tour["on"] = all_[k]["n"], True
    return {**all_[k], "k": k + 1, "of": len(all_), "next": all_[k + 1] if k + 1 < len(all_) else None, "before": all_[max(0, k - 3):k]}


# ---------- the lesson and the pictures that belong to a slide ----------
def lesson(tour, step):
    """The course's own lesson for a slide (topic_pack.Pack), its pictures first that fit this slide best, or None."""
    entry, sections = slide_prints.lesson(tour["file"], *step["same"])
    if entry is None and step["n"] in slide_prints.known(tour["file"]):
        return None                                      # a slide of the course that needs no lesson: a title, an outline
    if entry is None:
        entry = topic_pack.find(step["title"]) or topic_pack.find(step["text"][:400])
    if entry is None:
        return None
    pack = topic_pack.pack(entry, topic_pack.MOST // 2, about=step["title"] + " " + step["text"])
    said, plan = set(knowledge.words(step["title"] + " " + step["text"])), course_guide._plan(entry["id"])

    def fits(p):
        words = set(knowledge.words(p["title"] + " " + " ".join(plan.scenes[p["index"]].bullets)))
        return len(words & said) / max(1, len(words))
    seen = {tuple(x) for x in tour["shown"]}
    left = [p for p in pack.pictures if (p["topic"], p["index"]) not in seen]
    if sections:                                         # the slide is known: only the pictures about it, in their order
        pack.best = min((p for p in left if p["index"] in sections), key=lambda p: p["index"], default=None)
    else:
        pack.best = max(left, key=fits, default=None)
        if pack.best and fits(pack.best) < .3:
            pack.best = None
    return pack


# ---------- a part of the guide, without the AI ----------
def part(step):
    """(text, pictures, the check question or None) of one part of the course guide."""
    page = course_guide.page(step["topic"], lesson=False)
    s = next(x for x in page["sections"] if x["index"] == step["index"])
    first, *rest = s["text"]
    code = ["```\n" + "\n".join(c[2:] if c[:2] == "| " else c.strip("|") for c in s["code"]) + "\n```"] if s["code"] else []
    listed = ["\n".join(f"{k}. {x}" for k, x in enumerate(s["steps"], 1))] if s["steps"] else []
    shows = s["film"] or s["picture"] is not None
    text = [f"# {s['title']}", f"*{page['title']}*", *listed, first, *(["[[picture 1]]"] if shows else []), *rest, *code]
    ask = None
    if step["last"]:
        text += ["**For the exam**\n\n" + "\n".join(f"- {r}" for r in page["remember"][:4])]
        if page["mistake"]:
            text += [f"**A common mistake:** {page['mistake']}"]
        ask = page["question"]
        text += [f"**Your turn:** {ask['question']}"]
    return "\n\n".join(text), [{"topic": step["topic"], "index": step["index"], "title": s["title"], "kind": "film" if s["film"] else "figure"}] if shows else [], ask


# ---------- the app's own words ----------
def hello(tour, step, language):
    """What stands above the first slide."""
    ar, count = language == "arabic", step["of"]
    if tour["file"]:
        return f"يلا نمشي على **{tour['title']}** سلايد سلايد ({count} سلايد)." if ar else f"Let's go through **{tour['title']}**, one slide at a time ({count} slides)."
    if ar:
        return f"يلا نمشي على **{tour['title']}** جزء جزء ({count} جزء). ما عندي سلايدات لهاد الشابتر، فرح أستخدم دليل المادة. إذا ضفت السلايدات من **Materials** بشرحهم واحد واحد."
    return (f"Let's go through **{tour['title']}**, one part at a time ({count} parts). I don't have your slides for this, so I use the course guide. "
            "Add them under **Materials**, and I explain them one by one.")


def goodbye(tour, step, language):
    """The last line: is the student ready for the next one?"""
    word = ("سلايد" if tour["file"] else "الجزء") if language == "arabic" else ("slide" if tour["file"] else "part")
    n = step["next"]
    if language == "arabic":
        return f"جاهز للي بعده؟ اكتب **\"التالي\"** عشان {word} {n['n']}: {n['title']}." if n else "🎉 هاد كان آخر واحد. جرّب **Practise** لهاد الشابتر، أو اسألني عن أي إشي مش واضح."
    return f"Ready to go on? Say **\"next\"** for {word} {n['n']}: {n['title']}." if n else "🎉 That was the last one. Now practise this chapter, or ask me about anything that isn't clear."


def stopped(tour, language):
    word = "slide" if tour["file"] else "part"
    where = "the lab" if tour["course"] in course_map.LABS and not tour["chapter"] else "the chapter"
    if language == "arabic":
        return f"تمام، وقفنا عند {'سلايد' if tour['file'] else 'الجزء'} {tour['at']} من **{tour['title']}**. لما بدك نكمل، اكتب **\"كمل الشابتر\"**."
    return f"OK, we stop at {word} {tour['at']} of **{tour['title']}**. When you want to go on, write **\"continue {where}\"**."


def card(tour, step):
    """What the page shows with an answer of the tour."""
    word = "Slide" if tour["file"] else "Part"
    return {"on": tour["on"], "title": tour["title"], "word": word, "n": step["n"], "k": step["k"], "of": step["of"], "name": step["title"], "file": tour["file"], "back": step["k"] > 1,
            "next": {"n": step["next"]["n"], "title": step["next"]["title"]} if step["next"] else None, "practice": f"{tour['course']}-{tour['chapter']}" if tour["course"] else ""}
