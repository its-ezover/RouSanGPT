"""The course guide: every topic of the course in order, each with a full explanation to read,
its figures, what to remember and a question. All of it is in the app: no AI, no internet.

    overview()                  the chapters and their topics, with the student's progress
    page("go_back_n")           one topic: sections, figures, points to remember, a question
    picture("go_back_n", 5)     the PNG of a section's figure (drawn once, then kept)

The words are the lesson plans' (lesson_plans/), written for students; their numbers come
from the calculators (plan_router.concrete).
"""
import random
import re
import threading
from functools import lru_cache

import course_map
import courses
import guide_films
import lesson_player
import needs
import plan_router
import practice
import progress
import settings
from app_paths import DATA_DIR

PICTURES = DATA_DIR / "guide_pictures"
WORDS_A_MINUTE = 170                    # reading in a second language, with a figure now and then
_draw_lock = threading.Lock()

# one plain sentence for every chapter: what it is about
ABOUT = {
    ("networks", 1): "What the Internet is made of, how data travels through it, and why it is sometimes slow.",
    ("networks", 2): "What the programs you use every day say to each other: the web, e-mail, DNS, downloads and streaming.",
    ("networks", 3): "How two programs talk reliably over a network that loses, delays and mixes up packets.",
    ("networks", 4): "How one router moves a packet to the right door, and how every device gets its address.",
    ("networks", 5): "How routers find the best paths, inside one network and between all networks of the world.",
    ("networks", 6): "How a frame gets over one single link, and how switches build a local network.",
    ("crypto", 1): "What we protect, from whom, and which services help.",
    ("crypto", 2): "The numbers behind the ciphers: remainders, primes and inverses, step by step.",
    ("crypto", 3): "The old ciphers, how they work, and how to break them.",
    ("crypto", 4): "How a cipher works on whole blocks of bits, and DES, the standard for more than 20 years.",
    ("crypto", 5): "The world in which AES calculates: groups, fields and polynomials.",
    ("crypto", 6): "The cipher that protects almost everything today, one step after the other.",
    ("crypto", 7): "How to use a block cipher for a long message, and which way is dangerous.",
    ("crypto", 8): "Where a computer gets random numbers from, and how a stream cipher uses them.",
    ("crypto", 9): "How two people who have never met can share a secret, while everybody listens.",
    ("crypto", 11): "The fingerprint of a message: what it is good for, how to attack it, and how SHA-512 works inside.",
    ("crypto", 12): "How to prove that a message is real, and that nobody changed it: HMAC, CMAC and GCM.",
    ("crypto", 13): "Who are you, and what may you do? Passwords and how they are cracked, fingerprints, codes and rights.",
    ("crypto", 40): "OpenSSL, CrypTool, GPG and a few lines of Python, step by step.",
    ("security", 1): "Why attacks work although the ciphers are strong, and how to build things that are hard to attack.",
    ("security", 10): "How two strangers agree on a secret key while everybody listens, and how to keep a third one out.",
    ("security", 13): "How to sign a message, so that everybody can check it and nobody can copy it.",
    ("security", 15): "How keys get to the right people, and how you know whose key it is.",
    ("security", 16): "How to prove who you are without sending your password: challenges, tickets and Kerberos.",
    ("security", 17): "The lock in your browser: TLS, HTTPS and SSH, and what the web needs besides.",
    ("security", 19): "How to protect a mail from the sender to the reader, and how to notice a false sender.",
    ("security", 20): "How to protect every packet between two places. This is what a VPN does.",
    ("security", 21): "Who may come in, how to notice an intruder, and what malware does.",
    ("netlab", 1): "Build your first networks, configure a router, and watch every single packet.",
    ("netlab", 2): "Static routes, RIP, OSPF and BGP, then DHCP, FTP and NAT, all with real Cisco commands.",
    ("netlab", 3): "The long addresses, and two networks on one switch.",
    ("netlab", 4): "Look into real packets: DNS, HTTP, TCP, UDP, ARP and DHCP.",
    ("netlab", 5): "The same work on real routers, and how to find out why a network doesn't work.",
    ("infolab", 1): "Your own lab in a virtual machine, how to write a report, the commands of Linux, and who may do what.",
    ("infolab", 2): "Ciphers and their modes, keys that nobody can guess, two files with one hash, and RSA by hand.",
    ("infolab", 3): "How a small mistake in a program opens the whole system, and how to close the hole.",
    ("infolab", 4): "How data from a form becomes a command, and how to stop it: SQL injection, XSS, CSRF and Shellshock.",
    ("seclab", 1): "Build a firewall, write your own alarms, and make your own certificate authority.",
    ("seclab", 2): "Sniffing, ARP, ICMP, TCP and DNS: how the attacks work, how you see them, and how to stop them.",
    ("seclab", 3): "Which doors are open, a trap for attackers, and the line that shook the whole Internet.",
    ("seclab", 4): "Wi-Fi that nobody can read, a login for every person, your own VPN, and rules that people really follow.",
    **courses.chapter_words("about"),
}


@lru_cache(maxsize=None)
def _plan(topic):
    entry = course_map.by_id(topic)
    if entry is None or plan_router.exercise(entry):
        return None                                    # the course's own exercises stay hidden
    plan, _ = plan_router.plan_of(entry)
    try:
        return plan_router.concrete(plan, strict=False) if plan else None
    except Exception as e:                             # one broken plan must not hide the whole guide
        print(f"  (guide: {topic} left out: {str(e)[:100]})", flush=True)
        return None


def topics():
    """The topics of the guide, in the order of the course."""
    return [t for t in course_map.topics() if _plan(t["id"])]


def _summary(plan):
    last = plan.scenes[-1]
    return last if last.title.lower().startswith("summary") else None


def _clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


_TERM = r"(?:-?\d[\d.,]*\d|-?\d|[cDpd]\([^()]*\)|\([^()]*\)|[A-Za-z]′?(?![\w'’]))"
_OP = r" (?:minus|plus|times|divided by|over|to the) "
_CHAIN = re.compile(rf"(?<![\w.]){_TERM}(?:{_OP}{_TERM})+(?!\w)")
_SIGNS = {" minus ": " − ", " plus ": " + ", " times ": " × ", " divided by ": " / "}


def _signs(m):
    """"n minus 1" -> "n − 1". A mix ("N times 1 minus p") stays in words: without brackets, signs would be wrong."""
    if re.search(r"(?:\b(?:minus|plus|times|by|over|the)|[+×−^*/])\s*$", m.string[:m.start()]) or \
            re.match(r"\s*(?:[+×−^*/]|(?:minus|plus|times|over|to the|divided|factorial|squared)\b)", m.string[m.end():]):
        return m[0]                                        # part of something longer
    words = re.findall(_OP, m[0])
    if set(words) <= {" minus ", " plus "} or set(words) == {" times "} or words == [" divided by "]:
        return re.sub(_OP, lambda w: _SIGNS[w[0]], m[0])
    return m[0]


def readable(text):
    """The lessons were written to be spoken ("c of w, z is 5"). On a page, signs are easier: c(w, z) is 5."""
    s = re.sub(r"\b([B-Zb-z]) prime\b", r"\1′", text)
    s = re.sub(r"(?<=[a-z,:] )A prime\b(?! (?:number|factor|p\b|q\b))", "A′", s)          # ("a prime number" is something else)
    s = re.sub(r"\bd ([a-z]) of ([a-z])\b(?! \w+ing\b)", r"d_\1(\2)", s)
    s = re.sub(r"\b([cDpd]) of ([a-z]′?)(?:, ([a-z]′?))?(?![\w])", lambda m: f"{m[1]}({m[2]}{', ' + m[3] if m[3] else ''})", s)
    s = re.sub(r"\b([A-Z]{1,2}) to the minus 1\b", r"\1⁻¹", s)
    return _CHAIN.sub(_signs, s)


def _first_sentences(text, most=170):
    """The start of a text, whole sentences, at most `most` letters."""
    out = ""
    for s in re.split(r"(?<=[.?!])\s+", _clean(text)):
        if out and len(out) + len(s) > most:
            break
        out = f"{out} {s}".strip()
    return out


def minutes(plan):
    return max(1, round(sum(len(" ".join([s.narration, *s.steps]).split()) for s in plan.scenes) / WORDS_A_MINUTE))


def overview():
    """[{course, title, chapters: [{chapter, title, about, topics: [...], known, count}]}] and what to review."""
    import chapter_lessons
    import new_slides
    rows, lessons, courses = progress.everything(), lesson_player.minutes(), {}
    for t in topics():
        plan = _plan(t["id"])
        course = courses.setdefault(t["course"], {"course": t["course"], "title": course_map.COURSES[t["course"]], "code": course_map.CODES[t["course"]], "chapters": {}})
        chapter = course["chapters"].setdefault(t["chapter"], {"chapter": t["chapter"], "title": t["chapter_title"], "topics": [],
                                                               "about": ABOUT.get((t["course"], t["chapter"]), "")})
        chapter["topics"].append({"id": t["id"], "title": t["title"], "section": t.get("section") or "", "minutes": minutes(plan),
                                  "lesson": lessons.get(t["id"]), "status": progress.status(t["id"], rows)})
    out = []
    for course in sorted(courses.values(), key=lambda c: list(course_map.COURSES).index(c["course"])):
        course["chapters"] = [course["chapters"][k] for k in sorted(course["chapters"])]
        for c in course["chapters"]:
            c["count"], c["known"], c["practical"] = len(c["topics"]), sum(t["status"] == "know" for t in c["topics"]), int(c["chapter"]) >= course_map.HANDS_ON
            c["number"] = str(c["chapter"]) if int(c["chapter"]) < course_map.HANDS_ON else ""
            for own in reversed(new_slides.placed(course["course"], c["chapter"])):      # the lessons from the student's own slides
                k = 0 if own["after"] == "" else next((k for k, t in enumerate(c["topics"], 1) if t["id"] == own["after"]), len(c["topics"]))
                c["topics"].insert(k, {"id": own["id"], "title": own["title"], "section": "", "minutes": own["minutes"], "lesson": (lesson_player.card(own["id"]) or {}).get("minutes"), "status": progress.status(own["id"], rows), "own": True})
            c["lesson"], c["name"] = chapter_lessons.minutes([t["id"] for t in c["topics"]]), course_map.chapter_name({"chapter": c["chapter"], "chapter_title": c["title"]})
        if course["course"] in course_map.LABS:                    # a lab is short enough to play it as a whole
            course["whole"] = chapter_lessons.minutes([t["id"] for c in course["chapters"] for t in c["topics"]])
        out.append(course)
    names = {t["id"]: t["title"] for t in course_map.topics()}
    return {"courses": out, "review": [{"id": i, "title": names[i], "status": progress.status(i, rows)} for i in progress.review() if i in names]}


def _figure(scene):
    """A section's drawn figure as (kind, inputs), or None (a lecture slide is shown by its number)."""
    kind = scene.picture.split(":", 1)[-1]
    import visual_kit
    if scene.picture.startswith(("explainer:", "anim_explainer:")) and kind in visual_kit.KINDS:
        return kind, [str(x) for x in scene.inputs]
    return None


def _slide(ref):
    m = re.match(r"^(.*?)#(\d+)$", str(ref))
    if not m:
        return None
    ch = re.search(r"chapter[_ ]?(\d+)", m.group(1), re.I)
    return {"chapter": int(ch.group(1)), "slide": int(m.group(2))} if ch else None


def _slide_file(scene):
    """(file, number) of the lecture slide that a section talks about, when the student has that file."""
    m = re.match(r"^(.*?)#(\d+)$", str(scene.slides[0])) if scene.picture == "course_slide" and scene.slides else None
    if not m:
        return None
    import slide_images
    return (m[1], int(m[2])) if (slide_images.MATERIALS / m[1]).is_file() else None


def points(topic):
    """{number of a section: its points}, as they stand in the written lesson."""
    plan = _plan(topic)
    return {i: [readable(_clean(b)) for b in s.bullets if _clean(b)] for i, s in enumerate(plan.scenes)} if plan else {}


def slide(topic, index):
    """The PNG of a section's lecture slide, or None (no such file, or it could not be converted)."""
    plan = _plan(topic)
    if plan is None or not 0 <= index < len(plan.scenes) or not (found := _slide_file(plan.scenes[index])):
        return None
    name, number = found
    PICTURES.mkdir(parents=True, exist_ok=True)
    path = PICTURES / f"slide-{re.sub(r'[^A-Za-z0-9]+', '_', name)}-{number}.png"
    if not path.is_file():
        import slide_images
        png = slide_images.slide_png(name, number)
        if not png:
            return None
        path.write_bytes(png)
    return path


def _in_full(topic):
    """How many minutes the topic takes with everything the short lesson leaves out, or None: nothing is left out."""
    import chapter_lessons
    return chapter_lessons.minutes([topic]) if lesson_player.load(topic + chapter_lessons.ENDING) else None


def page(topic, lesson=True):
    """One topic, ready to show, or None. lesson: also name its lesson (short_lessons.py reads the page to make one)."""
    entry, plan = course_map.by_id(topic), _plan(topic)
    if plan is None:
        return None
    order = [t["id"] for t in topics() if t["course"] == entry["course"]]
    k, names = order.index(topic), {t["id"]: t["title"] for t in course_map.topics()}
    summary = _summary(plan)
    live = lesson_player.written(topic)
    sections = []
    for i, s in enumerate(plan.scenes):
        if s is summary or not _clean(s.narration):
            continue
        sections.append({"index": i, "title": s.title, "text": paragraphs(readable(_clean(s.narration))), "picture": i if _figure(s) else None, "slide": i if _slide_file(s) else None, "film": guide_films.of(topic, i, s),
                         "steps": s.steps, "code": s.code, "slides": [x for x in map(_slide, s.slides) if x]})
    question = plan.pause_question
    return {
        "id": topic, "title": entry["title"], "course": entry["course"], "course_title": course_map.COURSES[entry["course"]],
        "chapter": entry["chapter"], "chapter_title": entry["chapter_title"], "chapter_name": course_map.chapter_name(entry), "place": course_map.place(entry), "section": entry.get("section") or "", "minutes": minutes(plan),
        "intro": _first_sentences(plan.scenes[0].narration), "sections": sections,
        "first": [{"id": t, "title": names[t]} for t in needs.first(topic) if t in names], "leads": [{"id": t, "title": names[t]} for t in needs.leads_to(topic) if t in names],
        "remember": live["remember"] if live else [_clean(b) for b in summary.bullets] if summary else [],
        "mistake": live["mistake"] if live else "",
        "question": {"question": live["check"]["question"], "answer": live["check"]["answer"]} if live
        else {"question": question.question, "answer": question.answer} if question else None,
        "lesson": lesson_player.card(topic) if lesson else None, "full": _in_full(topic) if lesson else None, "status": progress.status(topic), "practice": topic in practice.topics(),
        "before": {"id": order[k - 1], "title": names[order[k - 1]]} if k else None,
        "next": {"id": order[k + 1], "title": names[order[k + 1]]} if k + 1 < len(order) else None,
    }


def practice_round(what, count=5, level=0, name=None):
    """Practice questions. what: a topic, a chapter ("networks-3"), a whole course as in an exam
    ("exam-networks", or only some of its chapters: "exam-networks-3.4"), or "mixed": what needs another look, then what was read, then anything.
    level 0: by what the student knows."""
    titles = {t["id"]: t["title"] for t in topics()}
    if what in titles:
        level = level or (2 if progress.status(what) == "know" else 1)
        if name:
            q = practice.question(what, None, level, name)
            questions = [q] if q else []
        else:
            questions = practice.round_of(what, count, None, level)
        return {"topic": what, "title": titles[what], "level": level, "mixed": False, "questions": questions}
    chapter = re.fullmatch(r"([a-z][a-z0-9_]*)-(\d+)", what)
    if chapter and chapter[1] in course_map.COURSES:
        course, number = chapter[1], int(chapter[2])
        wanted = [t for t in topics() if course_map.inside(t, course, number)]
        if not wanted:
            return None
        title, ids = course_map.chapter_name(wanted[0]) if number else course_map.COURSES[course], [t["id"] for t in wanted]
    elif (exam := re.fullmatch(r"exam-([a-z][a-z0-9_]*)(?:-(\d+(?:\.\d+)*))?", what)) and exam[1] in course_map.COURSES:         # every chapter has its turn, in a new order each time
        chapters, chosen = {}, {int(n) for n in (exam[2] or "").split(".") if n}
        for t in topics():
            if t["course"] == exam[1] and (int(t["chapter"]) in chosen if chosen else int(t["chapter"]) < course_map.HANDS_ON):         # (an exam asks for tools only when the student wants it)
                chapters.setdefault(t["chapter"], []).append(t["id"])
        if not chapters:
            return None
        for ids in chapters.values():
            random.shuffle(ids)
        ids = [ids[k] for k in range(max(map(len, chapters.values()))) for ids in chapters.values() if k < len(ids)][:count]
        title, level = "Exam practice" if level != 1 else course_map.COURSES[exam[1]], level or 2
    elif what == "mixed":
        rows = progress.everything()
        again = [t for t in progress.review(most=20) if t in titles]
        seen = [t for t in titles if t in rows and t not in again]
        random.shuffle(seen)
        start = [t["id"] for t in topics() if (t["course"], t["chapter"]) == ("networks", 1)]     # nothing read yet: chapter 1
        title, ids = "Mixed practice", ((again + seen)[:count] or start)
    else:
        return None
    level = level or 1
    questions = [{**q, "title": titles[q["topic"]]} for q in practice.mixed(ids, count, None, level)]
    return {"topic": what, "title": title, "level": level, "mixed": True, "questions": questions}


def paragraphs(text, most=3):
    """A narration as short paragraphs: a new one about every three sentences, best before a
    sentence that starts something new ("Now", "But", "So", a question)."""
    out, now = [], []
    for s in re.split(r"(?<=[.?!])\s+", _clean(text)):
        starts = re.match(r"^(?:Now|But|So|Then|Next|Finally|First|Second|Third|Let's|What|Why|How|Look|Here|Notice|In (?:short|general))\b", s)
        if now and (len(now) >= most and starts or len(now) >= most + 2):
            out.append(" ".join(now))
            now = []
        now.append(s)
    return out + ([" ".join(now)] if now else [])


def shown(topic, index):
    """What a section shows: {"film": ...}, {"image": the address of its figure}, or None."""
    plan = _plan(topic)
    if plan is None or not 0 <= index < len(plan.scenes):
        return None
    film = guide_films.of(topic, index, plan.scenes[index])
    if film:
        return {"film": film}
    return {"image": f"/api/guide/{topic}/picture/{index}?look={settings.look()}"} if _figure(plan.scenes[index]) else None


def picture(topic, index):
    """The PNG of a section's figure in the app's look, or None."""
    plan = _plan(topic)
    if plan is None or not 0 <= index < len(plan.scenes) or not (found := _figure(plan.scenes[index])):
        return None
    kind, inputs = found
    PICTURES.mkdir(parents=True, exist_ok=True)
    path = PICTURES / f"{topic}-{index}-{settings.look()}.png"
    with _draw_lock:
        if not path.is_file():
            import visual_kit
            visual_kit.draw_to(kind, inputs, path)
    return path
