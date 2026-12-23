"""The course map (course_map.json): every topic of the course, chapter by chapter, in
course order, with its sources (slides, PDF pages, or "textbook needed") and the status
of its lesson plan: reviewed (lesson_plans/<id>.json), draft or auto (lesson_plans/
drafts/<id>.json; auto = made on the spot for a request), or none.

Every video request is routed here first (route()):
    plan      a topic with a plan (its numbers replaced by the student's, when given)
    chapter   a whole chapter, or several topics: their plans in course order
    narrow    a question inside a planned topic: only its matching scenes
    auto      a course topic with no plan: one is drafted on the spot (plan_router.auto_plan, kept in the data folder)
    outside   not in the course material: no video, and the closest course topic offered
"""
import json
import os
import re
import threading

import app_paths
import courses

MAP_FILE = app_paths.CODE_DIR / "course_map.json"
OVERLAY_FILE = app_paths.DATA_DIR / "course_map_overlay.json"   # topics added at runtime; the shipped map stays as shipped
_overlay_lock = threading.Lock()
COURSES = {"networks": "Computer Networks", "netlab": "Computer Networks Lab", "crypto": "Cryptography",
           "infolab": "Information Security Lab"}      # in the order of the study plan. (Network Security and its lab wait in later/)
CODES = {"networks": "NES 312", "netlab": "NES 413", "crypto": "NES 352", "infolab": "NES 455"}
COURSES.update({c["id"]: c["title"] for c in courses.new()})             # the courses that students added (courses.py)
CODES.update({c["id"]: c["code"] or c["title"] for c in courses.new()})
LABS = {"netlab", "infolab", *(c["id"] for c in courses.new() if c["kind"] == "lab")}    # a lab is a course of its own: weeks in place of sections of a book, and number 0 means the whole lab
SECRETS = {"crypto", "infolab"}          # the courses whose pictures and tools are those of cryptography
_STOP = set("""a an the and or of to in on for with by from at as is are be it its this that these those how what why
when which who does do did can could will would should explain explaining explained show me make
video videos about please teach tell walk through lesson simple quick short long full detailed
work works working into using use used i you we my our your give us part""".split())


def load():
    """The shipped map plus the topics added at runtime (the DATA_DIR overlay), in course order."""
    data = json.loads(MAP_FILE.read_text(encoding="utf-8"))
    for entry in [*courses.entries({t["id"] for t in data["topics"]}), *_added()]:
        before = [k for k, t in enumerate(data["topics"]) if t["course"] == entry["course"] and t["chapter"] <= entry["chapter"]]
        same = next((t for k in reversed(before) if (t := data["topics"][k])["chapter"] == entry["chapter"]), None)
        if same:
            entry = {**entry, "chapter_title": same["chapter_title"]}
        data["topics"].insert(before[-1] + 1 if before else len(data["topics"]), entry)
    for k, t in enumerate(data["topics"]):
        t["order"] = k + 1
    return data


def _added():
    """The topics added at runtime, or [] (a broken overlay is reported and left out)."""
    if not OVERLAY_FILE.is_file():
        return []
    try:
        return json.loads(OVERLAY_FILE.read_text(encoding="utf-8")).get("topics", [])
    except Exception as e:
        print(f"  (course map overlay {OVERLAY_FILE.name} not used: {str(e)[:120]})", flush=True)
        return []


def topics():
    return load()["topics"]


HANDS_ON = 40   # from 40 on, a chapter is not from the book or the slides: practical work with a tool


def from_book(course, chapter):
    """Do the sections of this chapter stand in the textbook?"""
    return course not in LABS and int(chapter) < HANDS_ON


def chapter_name(entry):
    """"Chapter 4: The Network Layer", or only its title for the practical parts ("Hands-on: ...")."""
    return entry["chapter_title"] if int(entry["chapter"]) >= HANDS_ON else f"Chapter {entry['chapter']}: {entry['chapter_title']}"


def place(entry):
    """Where to read about a topic: "Textbook section 4.3", "Week 8 of the Information Security Lab", or ""."""
    section = entry.get("section") or ""
    if entry["course"] in LABS:
        return f"{section} of the {COURSES[entry['course']]}" if re.match(r"Weeks?\b|Lab\b", section) else COURSES[entry["course"]]
    if not from_book(entry["course"], entry["chapter"]):
        return section
    return f"Textbook section {section}" if section else ""


def by_id(topic_id):
    return next((t for t in topics() if t["id"] == topic_id), None)


def refresh():
    """Each topic's status from the plan files (reviewed / draft / auto / none) — computed each
    time, never written: course_map.json stays as shipped."""
    import lesson_plans
    data = load()
    found = {}
    for f, plan, status in lesson_plans.all_plans(True):
        tid = plan.map_id or f.stem
        found.setdefault(tid, "auto" if status == "draft" and plan.auto else status)
        if status == "reviewed":
            found[tid] = "reviewed"
    for t in data["topics"]:
        t["status"] = found.get(t["id"], "none")
    return data["topics"]


def add_topic(entry):
    """A topic found for an auto plan that the shipped map does not have: stored in the DATA_DIR
    overlay (merged into load()), never written into the shipped course_map.json."""
    with _overlay_lock:
        if any(t["id"] == entry["id"] for t in load()["topics"]):
            return
        added = _added()
        added.append(entry)
        OVERLAY_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = OVERLAY_FILE.with_name(OVERLAY_FILE.name + ".tmp")
        tmp.write_text(json.dumps({"topics": added}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, OVERLAY_FILE)


def coverage_text():
    """What /plans shows: per chapter, how many topics have a reviewed plan, a draft
    (or auto), or none, and the overall coverage."""
    ts = refresh()
    lines = ["**Course map: lesson plan coverage**", "",
             "| Course | Chapter | Topics | Reviewed | Draft / auto | None |", "|---|---|---|---|---|---|"]
    chapters = {}
    for t in ts:
        chapters.setdefault((t["course"], t["chapter"], t["chapter_title"]), []).append(t)
    for (course, ch, title), items in chapters.items():
        n = len(items)
        rev = sum(t["status"] == "reviewed" for t in items)
        dra = sum(t["status"] in ("draft", "auto") for t in items)
        lines.append(f"| {COURSES[course]} | {ch}. {title} | {n} | {rev} | {dra} | {n - rev - dra} |")
    total = len(ts)
    rev = sum(t["status"] == "reviewed" for t in ts)
    dra = sum(t["status"] in ("draft", "auto") for t in ts)
    lines += ["", f"Coverage: **{rev}/{total} reviewed ({100 * rev / total:.0f}%)**, "
                  f"{rev + dra}/{total} with any plan ({100 * (rev + dra) / total:.0f}%)."]
    needed = [t["title"] for t in ts if any(s.get("status", "").startswith("textbook needed") for s in t["sources"])]
    if needed:
        lines += ["", f"Textbook needed (no course material in the database): {len(needed)} topics, "
                      "Cryptography chapters 1-5 and parts of chapter 8."]
    return "\n".join(lines)


# ---------- finding topics in a request ----------
def _words(text):
    return [w for w in re.findall(r"[a-z0-9][a-z0-9.^/()+-]*", str(text or "").lower().replace("-", " "))
            if w not in _STOP]


def _norm(text):
    return " " + re.sub(r"[^a-z0-9^]+", " ", str(text or "").lower().replace("-", " ")).strip() + " "


def _names(t):
    return [t["title"], *t.get("aliases", []), t["id"].replace("_", " ")]


def matches(text):
    """[(score, topic)] of the topics a request names, the best first: a title or alias
    said in full scores by its length; otherwise the share of a title's words said."""
    norm = _norm(text)
    words = set(_words(text))
    out = []
    for t in topics():
        best = 0.0
        for name in _names(t):
            key = _norm(name)
            if key.strip() and key in norm:
                best = max(best, 10 + len(key))
        if not best:
            title_words = set(_words(t["title"]))
            if title_words:
                share = len(title_words & words) / len(title_words)
                best = share * 8 if share >= 0.6 else 0
        if best:
            out.append((best, t))
    out.sort(key=lambda x: (-x[0], x[1]["order"]))
    return out


_CHAPTER = re.compile(r"\b(?:chapter|ch\.?)\s*(\d{1,2})\b", re.I)
_NAMED = [*courses.named(),
          ("infolab", re.compile(r"\binfo(?:rmation)?[- ]?sec(?:urity)? lab|\bnes ?455\b|(?:لاب|مختبر) أمن المعلومات", re.I)),
          ("netlab", re.compile(r"\bnetwork(?:s|ing)? lab|\bnes ?413\b|(?:لاب|مختبر) (?:ال)?(?:نتورك|نت ورك|شبكات)", re.I)),
          ("crypto", re.compile(r"\bcrypt\w*|\bcipher|\bsecurity\b|\bencrypt|\bnes ?352\b", re.I)),
          ("networks", re.compile(r"\bnetwork\w*|\blayer\b|\binternet\b|\bnes ?312\b", re.I))]


_NOT_HERE = re.compile(r"\bnetwork security\b|\b(?<!information )security (?:course|lab)\b|\bnes ?45[36]\b|(?:لاب|مختبر) (?:ال)?(?:سكيوريتي|سكيورتي)", re.I)


def not_here(text):
    """Does a text name the course Network Security or its lab? The app doesn't have them (they wait in later/), so nothing
    else may answer in their place, except a course of this name that the student added."""
    text = str(text or "")
    return bool(_NOT_HERE.search(text)) and not re.search(r"crypt", text, re.I) and not any(words.search(text) for _, words in courses.named())


def named(text):
    """The courses that a text names, the most exact one first: "the networks lab" is the lab, not the course Computer Networks."""
    return [] if not_here(text) else [course for course, words in _NAMED if words.search(text or "")]


def chapter_asked(text):
    """(course, chapter) for "explain chapter 4" (the course from the words around it: Cryptography for "crypto
    chapter 6"), "ask" when it could be Networks or Cryptography, or None."""
    m = _CHAPTER.search(str(text or ""))
    if not m:
        return None
    if not_here(text):
        return "ask"
    ch = int(m.group(1))
    has = {c for c in COURSES if any(t["course"] == c and t["chapter"] == ch for t in topics())}
    said = [c for c in named(text) if c in has]
    if said:
        return ("networks", ch) if set(said) == {"crypto", "networks"} else (said[0], ch)
    has -= LABS                            # (a lab counts only when the words name it)
    first = [c for c in COURSES if c in has]
    if {"networks", "crypto"} <= has:
        return "ask"                       # chapter 4 of which course?
    return (first[0], ch) if first else None


def inside(entry, course, chapter):
    """Does a topic belong to this chapter? Chapter 0 of a lab is the whole lab."""
    return entry["course"] == course and (entry["chapter"] == chapter or chapter == 0 and course in LABS)


def chapter_topics(course, chapter):
    return [t for t in topics() if inside(t, course, chapter)]


def closest(text, most=3):
    """The course topics closest to a request (shared words), for "not in the course"."""
    words = set(_words(text))
    scored = []
    for t in topics():
        names = set(_words(" ".join(_names(t))))
        shared = len(words & names)
        if shared:
            scored.append((shared, -t["order"], t))
    scored.sort(reverse=True)
    return [t for _, _, t in scored[:most]]
