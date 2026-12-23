"""New slides of a course that the app has already: what is new in them, and how it gets into the course.

    look("Chapter 5 2027.pptx")  -> {"course": "networks", "chapter": 5, "known": 56, "groups": [{"id", "slides", "title", "kind", "added"}], ...}
    every()                      -> the same for all slide files that have something new, or could have
    add(file, ids, ...)          -> the AI writes a lesson for each of these groups, and they stand in the chapter from then on
    placed("networks", 5)        -> these lessons, and after which topic they stand
    made_for(file, [3])          -> the lesson that was made for this slide, for the tutor

The student adds slides in one place, under Materials. The app finds out by itself which chapter they belong to, and which
slides the lessons don't know (slide_prints.py), without an AI. Only "Add to the course" asks the AI. The lessons that come with
the app are never changed: what is new stands between them, and the student can delete it again.
"""
import threading
from collections import Counter

import cancel
import course_guide
import course_map
import detail_check
import knowledge
import own_lessons
import slide_images
import slide_prints

MOST = 4                        # slides in one lesson
ENOUGH = .6                     # so much of a slide must stand in one topic, or it is new
_seen, _lock = {}, threading.Lock()


# ---------- what is new ----------
def _voices(topics):
    """What each topic says, for the comparison. It takes some seconds for a whole course, so it is kept."""
    out = []
    for t in topics:
        if ("said", t) not in _seen:
            _seen["said", t] = detail_check._said(detail_check.taught([t]))
        out.append(_seen["said", t])
    return out


def _place(file, lines, titles, match):
    """((course, chapter), {slide: its topic}): the chapter that most slides belong to, or (None, ...)."""
    import topic_pack
    known, where = {**{n: at for n, (k, at) in match.items() if k >= slide_prints.SAME}, **slide_prints.known(file)}, {}
    for n in lines:
        found = slide_prints._index().get(known.get(n), {})
        if found:
            where[n] = max(found, key=lambda t: len(found[t]))
    if not where:                                              # another edition, or another professor: the titles decide
        where = {n: e["id"] for n in lines if titles[n] and (e := topic_pack.find(titles[n]))}
        if len(where) < max(3, .25 * len(lines)):              # Arabic titles: the English terms in the slide decide
            where |= {n: e["id"] for n in lines if n not in where and (e := topic_pack.find(" ".join(lines[n])))}
        if len(where) < max(3, .25 * len(lines)):
            return None, {}
    votes = Counter((e["course"], e["chapter"]) for t in where.values() if (e := course_map.by_id(t)) and e["course"] not in course_map.LABS)
    if not votes:
        return None, {}
    best = votes.most_common(1)[0][0]
    course = sum(k for (c, _), k in votes.items() if c == best[0])
    return (best if course >= .6 * sum(votes.values()) else None), where


def _groups(slides):
    """Slides that belong together: one after the other, with a word of the title in common."""
    out = []
    for s in slides:
        last = out[-1] if out else None
        if last and s["n"] - last[-1]["n"] == 1 and len(last) < MOST and s["kind"] == last[-1]["kind"] and set(knowledge.words(s["title"])) & set(knowledge.words(last[-1]["title"])):
            last.append(s)
        else:
            out.append([s])
    return out


def look(file):
    """What the lessons don't know in this file. Only words are compared. A slide that is only a picture is new when the old edition
    has no slide at its place (slide_prints.known places it by its neighbours): the AI reads it when it is added."""
    key = (file, knowledge.PIECES.get(file))
    with _lock:
        found = _seen.get(key)
        if found is None:
            found = _seen[key] = _look(file)
    made = _made()
    return {**{k: v for k, v in found.items() if k != "after"}, "groups": [{**{k: v for k, v in g.items() if k != "prints"}, "added": _already(g["prints"], made, file, g["slides"])} for g in found["groups"]]}


def _look(file):
    import slide_tour
    lines = slide_prints.lines(file)
    titles = {n: slide_tour._title(ls) or (ls[0][:70] if ls else "") for n, ls in lines.items()}
    match = slide_prints.matched(lines, slide_prints.texts(file))
    same = {n: k for n, (k, _) in match.items()}
    place, where = _place(file, lines, titles, match)
    count = slide_images.slide_count(file) or max(lines, default=0)
    out = {"file": file, "slides": count, "course": place and place[0], "chapter": place and place[1], "known": 0, "pictures": 0, "several": [], "groups": [], "after": {}}
    if place is None:
        return out
    chapters_ = Counter(e["chapter"] for t in where.values() if (e := course_map.by_id(t))["course"] == place[0])
    out["several"] = sorted(c for c, k in chapters_.items() if k >= 5)      # one file can have many chapters
    entry = next(t for t in course_map.topics() if (t["course"], t["chapter"]) == place)
    out |= {"course_title": course_map.COURSES[place[0]], "chapter_name": course_map.chapter_name(entry)}
    edition = sum(k >= slide_prints.SAME for k in same.values()) >= .3 * max(1, len(same))
    each = _voices([t["id"] for t in course_guide.topics() if t["course"] == place[0]])
    said = tuple(set().union(*(x[k] for x in each)) for k in (0, 1)) + ("".join(x[2] for x in each),)
    new, before = [], ""                                       # "": before the first topic
    for n in sorted(lines):
        before = where.get(n, before)
        out["after"][n] = before
        if n not in same or detail_check._outline(lines[n]) or knowledge.is_toc("\n".join(lines[n])):
            continue
        if edition and same[n] == slide_prints.SIZE:
            out["known"] += 1
        elif edition and same[n] >= slide_prints.SAME:         # a few other words: does it say something that no lesson says?
            if detail_check.missed(lines[n], "", _voices([before])[0] if before else said):      # (compared with its own topic)
                new.append({"n": n, "title": titles[n], "kind": "changed"})
            else:
                out["known"] += 1
        elif edition or detail_check._best(lines[n], each) < ENOUGH:
            new.append({"n": n, "title": titles[n], "kind": "new"})
        else:
            out["known"] += 1
    known = slide_prints.known(file)
    pictures = [n for n in range(1, count + 1) if n not in same and n not in known and not slide_images.is_blank(file, n)] if edition else []
    out["pictures"] = len(pictures)
    for n in pictures:                                         # inserted between slides that the old edition has one after the other
        out["after"][n] = next((out["after"][k] for k in sorted(out["after"], reverse=True) if k < n), "")
        new.append({"n": n, "title": titles.get(n) or f"Picture on slide {n}", "kind": "picture"})
    new.sort(key=lambda s: s["n"])
    def own(n):                                                # the chapter around this slide
        near = out["after"].get(n) or next((where[k] for k in sorted(where) if k > n), None)
        e = near and course_map.by_id(near)
        return e["chapter"] if e and e["course"] == place[0] and e["chapter"] in out["several"] else place[1]
    out["groups"] = [{"chapter": own(g[0]["n"]), "id": g[0]["n"], "slides": [s["n"] for s in g], "title": g[0]["title"], "kind": g[0]["kind"], "prints": [slide_prints.prints(lines.get(s["n"], [])) for s in g]} for g in _groups(new)]
    return out


def every():
    """All slide files that belong to a chapter, or could belong to one, by name."""
    files = sorted(knowledge.SOURCES.get("slides", []))
    out, prints = {f: look(f) for f in files}, {f: {tuple(p) for ls in slide_prints.lines(f).values() if (p := slide_prints.prints(ls))} for f in files}
    for k, f in enumerate(files):                              # the same slides two times: the second one only makes the search slower
        out[f]["twin"] = next((g for g in files[:k] if len(prints[f]) > 3 and len(prints[f] & prints[g]) >= .95 * max(len(prints[f]), len(prints[g]))), None)
    return out


# ---------- the lessons in the chapters ----------
def _made():
    """[(topic, its place)] of all lessons that stand in a chapter."""
    return [(p["id"], p["place"], p) for p in own_lessons.pages() if p.get("place")]


def _already(prints, made, file=None, slides=()):
    """The lesson that has these slides already, also when they came in another file. Slides that are only pictures have no
    print: they are known by their file and number."""
    words = [p for p in prints if p]
    for topic, place, _ in made:
        if words and all(any(slide_prints._alike(p, q) >= slide_prints.SAME for q in place.get("prints", []) if q) for p in words):
            return topic
        if not words and file and place.get("file") == file and set(slides) <= set(place.get("slides", [])):
            return topic
    return None


def placed(course, chapter):
    """[{"id", "title", "after", "minutes"}]: the lessons from the student's slides in a chapter, the oldest first."""
    return [{"id": t, "title": p["title"], "after": at.get("after"), "minutes": p["minutes"], "file": at.get("file", "")} for t, at, p in sorted(_made(), key=lambda x: (x[1]["slides"][:1], x[2].get("made", ""), x[0]))
            if (at["course"], at["chapter"]) == (course, chapter)]


def with_placed(topics, course, chapter):
    """The topics of a chapter (their ids), and the student's lessons at their places between them."""
    out = list(topics)
    for own in reversed(placed(course, chapter)):
        out.insert(0 if own["after"] == "" else out.index(own["after"]) + 1 if own["after"] in out else len(out), own["id"])
    return out


def made_for(file, numbers):
    """The lesson that was made for these slides of a file, or None."""
    lines = slide_prints.lines(file)
    prints = [p for n in numbers if (p := slide_prints.prints(lines.get(n, [])))]
    return _already(prints, _made()) if prints else None


# ---------- adding ----------
def add(file, ids, course=None, chapter=None, status=None, backend="auto"):
    """A lesson for each of these groups. {"made": [the cards], "failed": [{"title", "why"}]}. course, chapter: when the student
    has chosen another chapter than the one around the slide."""
    say, made, failed = status or (lambda text: None), [], []
    look(file)
    with _lock:
        found = _seen[file, knowledge.PIECES.get(file)]
    wish = (course, chapter) if course and chapter is not None else None
    groups, lines = [g for g in found["groups"] if g["id"] in ids], slide_prints.lines(file)
    for k, g in enumerate(groups, 1):
        cancel.check()
        if _already(g["prints"], _made(), file, g["slides"]):
            continue
        many = f"Lesson {k} of {len(groups)}: " if len(groups) > 1 else ""
        course, chapter = wish or (found["course"], g["chapter"])
        entry = next((t for t in course_guide.topics() if (t["course"], t["chapter"]) == (course, chapter)), None)
        if entry is None:
            raise own_lessons.LessonError("There is no such chapter.")
        after = found["after"].get(g["id"]) if (course, chapter) == (found["course"], g["chapter"]) else None
        text = "\n\n".join(f"SLIDE {n}\n" + "\n".join(lines.get(n, [])) for n in g["slides"])
        place = {"course": course, "course_title": course_map.COURSES[course], "chapter": chapter, "chapter_title": entry["chapter_title"], "chapter_name": course_map.chapter_name(entry),
                 "after": after, "file": file, "slides": g["slides"], "prints": g["prints"]}
        try:
            pictures = _pictures(file, g["slides"], backend, lambda x, many=many: say(many + x))
            if g["kind"] == "picture" and not pictures:
                raise own_lessons.LessonError("These slides are only pictures. Choose Gemini in the settings: a model on this computer can't see them.")
            made.append(own_lessons.make(g["title"], lambda x, many=many: say(many + x), backend, text, place=place, pictures=pictures))
        except own_lessons.LessonError as e:
            failed.append({"title": g["title"], "why": str(e)})
    return {"made": made, "failed": failed}


def _pictures(file, numbers, backend, say):
    """The slides as pictures, for an AI that can see. A model on this computer only gets the text."""
    if backend in ("local", "lmstudio"):
        return []
    say("Looking at the slides...")
    out = []
    for n in numbers:
        try:
            if png := slide_images.slide_png(file, n):
                out.append(png)
        except Exception as e:                                 # (no LibreOffice for an old .ppt: the text is enough)
            print(f"  (new slides: no picture of slide {n}: {str(e)[:100]})", flush=True)
    return out


def chapters():
    """The chapters that slides can go into: [{"course", "title", "chapters": [{"chapter", "name"}]}]"""
    out = {}
    for t in course_guide.topics():
        if t["course"] not in course_map.LABS and t["chapter"] < course_map.HANDS_ON:
            c = out.setdefault(t["course"], {"course": t["course"], "title": course_map.COURSES[t["course"]], "chapters": {}})
            c["chapters"].setdefault(t["chapter"], {"chapter": t["chapter"], "name": course_map.chapter_name(t)})
    return [{**c, "chapters": list(c["chapters"].values())} for c in out.values()]
