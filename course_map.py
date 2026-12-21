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

MAP_FILE = app_paths.CODE_DIR / "course_map.json"
OVERLAY_FILE = app_paths.DATA_DIR / "course_map_overlay.json"   # topics added at runtime; the shipped map stays as shipped
_overlay_lock = threading.Lock()
COURSES = {"networks": "Computer Networks", "crypto": "Cryptography"}
_STOP = set("""a an the and or of to in on for with by from at as is are be it its this that these those how what why
when which who does do did can could will would should explain explaining explained show me make
video videos about please teach tell walk through lesson simple quick short long full detailed
work works working into using use used i you we my our your give us part""".split())


def load():
    """The shipped map plus the topics added at runtime (the DATA_DIR overlay), in course order."""
    data = json.loads(MAP_FILE.read_text(encoding="utf-8"))
    for entry in _added():
        same = [k for k, t in enumerate(data["topics"]) if t["course"] == entry["course"] and
                t["chapter"] == entry["chapter"]]
        at = (same[-1] + 1) if same else len(data["topics"])
        data["topics"].insert(at, entry)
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
_CRYPTO = re.compile(r"\bcrypt\w*|\bcipher|\bsecurity\b|\bencrypt", re.I)
_NETWORKS = re.compile(r"\bnetwork\w*|\blayer\b|\binternet\b", re.I)


def chapter_asked(text):
    """(course, chapter) for "explain chapter 4" (the course from the words around it:
    Cryptography for "crypto chapter 6", else Networks), or None."""
    m = _CHAPTER.search(str(text or ""))
    if not m:
        return None
    ch = int(m.group(1))
    has = {c for c in COURSES if any(t["course"] == c and t["chapter"] == ch for t in topics())}
    crypto, networks = bool(_CRYPTO.search(text)), bool(_NETWORKS.search(text))
    if crypto and not networks and "crypto" in has:
        return "crypto", ch
    if networks and "networks" in has:
        return "networks", ch
    if len(has) == 2:
        return "ask"                       # chapter 4 of which course?
    return (has.pop(), ch) if has else None


def chapter_topics(course, chapter):
    return [t for t in topics() if t["course"] == course and t["chapter"] == chapter]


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
