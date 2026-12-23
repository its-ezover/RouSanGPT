"""The student's own files next to every topic of the course guide.

The guide's lessons follow the books and the official course lists. The professor's slides belong to the student: they
are added under Materials, and stay on this computer. For a topic, this file finds the slides (or the pages of a lab
sheet or a book) that talk about the same thing.

    about("nat")            -> {"have": True, "found": [{"file", "place", "number", "text", "ask"}, ...]}
    png("Chapter_4.pptx", 74)  -> the picture of a slide, or None

The lectures of the course are known slide by slide (slide_prints.py). For any other file, it searches with words only: that works
offline, and before the big search is ready.
"""
import re

import course_map
import knowledge
import slide_prints

MOST = 6
_SPACES = re.compile(r"[^a-z0-9]+")


def _plain(text):
    return " " + _SPACES.sub(" ", str(text or "").lower()).strip() + " "


def _names(entry):
    """What a slide about this topic would say: the parts of its title, and its other names."""
    parts = re.split(r"[:,]| and (?=[A-Z])", entry["title"])
    names = [n for x in [entry["title"], *parts, *entry.get("aliases", [])] if len((n := _plain(x)).strip()) >= 3 and not re.search(r"\bnes ?\d{3}\b|\blab \d+\b", n)]
    return list(dict.fromkeys(names))


def _score(names, title, text):
    """How well a piece fits. A name in the first line of a slide is its title, and counts most."""
    whole, head = _plain(text), _plain(str(text or "")[:90])
    said = [n for n in names if n in whole]
    points = sum(2 + min(3, len(n.split())) for n in said[:4]) + (6 if any(n in head for n in said) else 0)
    return points + 4 * knowledge.coverage(title, text) if said else 0


def _files():
    """(slides, other files): never the answer keys."""
    slides = [n for n in knowledge.SOURCES.get("slides", [])]
    return slides, [n for g in ("homework", "other") for n in knowledge.SOURCES.get(g, []) if not n.startswith("study_notes") and n.lower().endswith((".pdf", ".pptx", ".ppt"))]


def _question(name, place):
    """How the tutor is asked about it: it finds a slide by its chapter and number."""
    chapter = knowledge.chapter_reference(name)
    return f"Explain chapter {chapter} {place}." if chapter and knowledge.classify(name) == "slides" else f"Explain {place} of my file {name}."


def about(topic):
    entry = course_map.by_id(topic)
    if entry is None:
        return None
    slides, others = _files()
    names, found = _names(entry), []
    for file in slides:                                    # the course's own slides: the first one for every section of the topic
        first = sorted({ns[0] for ns in slide_prints.where(file, topic).values()})
        place = "page" if file.lower().endswith(".pdf") else "slide"
        found += [{"file": file, "place": f"{place} {n}", "number": n, "text": " ".join(slide_prints.lines(file).get(n, []))[:180], "ask": _question(file, f"{place} {n}")} for n in first]
    if found:
        return {"have": True, "found": found[:MOST]}
    for files in (slides, others):                         # a book only when the slides have nothing
        best = {}
        for _, source, location, text in knowledge._keyword(" ".join([entry["title"], *entry.get("aliases", [])]), files, 60):
            number = re.search(r"\b(?:slide|page) (\d+)", location or "")
            points = 0 if knowledge.is_toc(text) or not number else _score(names, entry["title"], text)
            if points >= 6 and points > best.get((source, int(number[1])), (0,))[0]:
                best[source, int(number[1])] = (points, text, location)
        top = sorted(best.items(), key=lambda x: -x[1][0])[:MOST]
        top = [x for x in top if x[1][0] >= top[0][1][0] * .5]
        found = [{"file": s, "place": place, "number": n, "text": (" ".join(slide_prints.lines(s).get(n, [])) or re.sub(r"\s+", " ", text)).strip()[:180], "ask": _question(s, place)} for (s, n), (_, text, place) in sorted(top, key=lambda x: x[0])]
        if found:
            break
    return {"have": bool(slides or others), "found": found}


def png(name, number):
    """The picture of a slide or page of the student's own files, or None (an answer key, no such file, no LibreOffice)."""
    slides, others = _files()
    if name not in slides and name not in others:
        return None
    import slide_images
    return slide_images.slide_png(name, number)
