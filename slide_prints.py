"""Which slide of the course is this? The lessons know the lecture slides that they follow, by file name and number. But a
student's file can have another name, be a .ppt, a .pptx or a PDF, and next year it can have three slides more. So a slide is
recognised by its words, and not by its number.

    known("Ch4 new.ppt")        -> {12: ("Chapter_4_V7.01-DRRousan-July2023", 11), ...}   the student's slide 12 is the course's slide 11
    lesson("Ch4 new.ppt", 12)   -> (the topic, [its sections that explain this slide]), (None, []) without one
    where("Ch4 new.ppt", "nat") -> {section: [the student's slides], ...}
    lines("Ch4 new.ppt")        -> {12: ["the lines of the slide", ...]}, without the footers that every slide has

The slides belong to the professor. So their text is not in this project: assets/slide_prints.json has eight numbers
for each slide, made from its words, and nobody can get the words back. After new slides came into the lessons:

    python slide_prints.py learn         (with the slides under Materials)
"""
import json
import re
import sys
import zlib
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import knowledge
from app_paths import CODE_DIR

FILE = CODE_DIR / "assets" / "slide_prints.json"
SIZE = 8                       # numbers for each slide
SAME = 5                       # so many of them must be equal
_seen = {}


# ---------- the text of a slide, without its footer ----------
def texts(file):
    """{number of the slide: its text}, from the pieces of the materials."""
    with knowledge._db_lock:
        rows = knowledge._db.execute("SELECT location, pid, text FROM pieces WHERE source = ? ORDER BY id", (file,)).fetchall()
    out = {}
    for location, pid, text in rows:
        m = re.fullmatch(r"(?:slide|page) (\d+)", str(location))
        if m:
            n = int(m[1])
            out[n] = out[n] + text[150:] if n in out and str(pid).rsplit("|", 1)[-1] != "0" else text
    return out


def _shape(line):
    """A line without its numbers: "Part 2 - Access Control 17" and "... 18" are the same footer."""
    return re.sub(r"[\W\d_]+", " ", line.lower()).strip()


def clean(pages):
    """{number: [lines]} without the lines that stand on many slides (name of the course, copyright, slide number)."""
    split = {n: [" ".join(x.split()) for x in str(t).splitlines() if x.strip()] for n, t in pages.items()}
    often = Counter(s for ls in split.values() for s in {_shape(x) for x in ls})
    most = max(3, .15 * len(split))
    return {n: [x for x in ls if (s := _shape(x)) and often[s] < most or not s and re.search(r"[^\d\s]", x)] for n, ls in split.items()}


def _key(file):
    return file, knowledge.PIECES.get(file)


def lines(file):
    key = ("lines", *_key(file))
    if key not in _seen:
        _seen[key] = clean(texts(file))
    return _seen[key]


# ---------- the prints ----------
def prints(ls):
    """Eight numbers for the words of a slide: the smallest of eight different checksums. [] when it has too few words."""
    said = re.findall(r"[^\W\d_]{2,}|\d+", " ".join(ls).lower())
    bits = {*said, *(" ".join(p) for p in zip(said, said[1:]))}
    if len(set(said)) < 4:
        return []
    return [min(zlib.crc32(bytes([k]) + b.encode("utf-8")) for b in bits) for k in range(SIZE)]


@lru_cache(maxsize=1)
def _course():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _alike(a, b):
    return sum(x == y for x, y in zip(a, b)) if a and b else 0


def matched(pages, raw=None):
    """{number: (how many of the eight numbers are the same as in the most similar slide of the course, (its deck, its number))}.
    8: it is that slide. Less than SAME: the course doesn't have it. Slides with too few words are left out.
    A handout has two to nine slides on each page: the numbers of such a page are the smallest ones of its slides.
    raw: the whole text of the pages. A file with many chapters has other footers in each: then a slide is cleaned again, only with
    its neighbours."""
    course = [(deck, k, q) for deck, theirs in _course().items() for k, q in enumerate(theirs, 1) if q]
    mine = {n: p for n, ls in pages.items() if (p := prints(ls))}

    def best(p, against):
        return max(((_alike(p, q), (deck, k)) for deck, k, q in against), key=lambda x: x[0], default=(0, None))
    out = {n: best(p, course) for n, p in mine.items()}
    if raw and len(raw) > 45:
        for n in [n for n, (k, _) in out.items() if k < SIZE]:
            near = prints(clean({k: raw[k] for k in raw if abs(k - n) <= 18}).get(n, []))
            out[n] = max(out[n], best(near, course), key=lambda x: x[0])
    odd = [n for n in mine if out[n][0] < SIZE]
    if len(odd) >= .5 * len(mine):
        found = {}
        for many in (2, 3, 4, 6, 9):
            several = [(deck, i + 1, [min(x) for x in zip(*have)]) for deck, theirs in _course().items() for i in range(max(1, len(theirs) - 1)) if len(have := [q for q in theirs[i:i + many] if q]) > 1]
            good = {n: b for n in odd if (b := best(mine[n], several))[0] >= SAME and b[0] > out[n][0]}
            found = max(found, good, key=len)
        if len(found) >= .3 * len(mine):
            out |= {n: (SIZE, at) for n, (_, at) in found.items()}
    return out


def known(file):
    """{the student's slide: (deck of the course, its slide there)}, {} for a file that the lessons don't know."""
    key = ("known", *_key(file))
    if key in _seen:
        return _seen[key]
    mine = {n: prints(ls) for n, ls in lines(file).items()}
    votes = Counter(deck for p in mine.values() if p for deck, theirs in _course().items() if any(_alike(p, q) >= SAME for q in theirs))
    deck, count = votes.most_common(1)[0] if votes else ("", 0)
    out = {}
    if count >= max(2, .4 * sum(bool(p) for p in mine.values())):
        theirs, step = _course()[deck], 0
        for n in sorted(mine):
            best = max(((_alike(mine[n], q), -abs(k - n - step), k) for k, q in enumerate(theirs, 1)), default=(0, 0, 0))
            if best[0] >= SAME:
                out[n], step = (deck, best[2]), best[2] - n
        for n in range(1, max(mine, default=0) + 1):            # a slide that is only a picture: its neighbours know where it stands
            near = [out[k][1] - k for k in (max((x for x in out if x < n), default=0), min((x for x in out if x > n), default=0)) if k in out]
            if n not in out and near and len(set(near)) == 1 and 1 <= n + near[0] <= len(theirs) and not (theirs[n + near[0] - 1] and mine.get(n)):
                out[n] = (deck, n + near[0])
    _seen[key] = out
    return out


# ---------- the lessons ----------
@lru_cache(maxsize=1)
def _index():
    """{(deck, slide): {topic: [sections]}}"""
    import course_guide
    out = defaultdict(dict)
    for t in course_guide.topics():
        for i, s in enumerate(course_guide._plan(t["id"]).scenes):
            for ref in s.slides:
                deck, _, n = ref.rpartition("#")
                if n.isdigit():
                    out[Path(deck).stem, int(n)].setdefault(t["id"], []).append(i)
    return out


def lesson(file, *numbers):
    """(the topic of the course guide, the sections that explain these slides), or (None, [])."""
    import course_map
    where_, votes = known(file), Counter()
    for n in numbers:
        for topic, sections in _index().get(where_.get(n), {}).items():
            votes[topic] += len(sections)
    if not votes:
        return None, []
    topic = votes.most_common(1)[0][0]
    return course_map.by_id(topic), sorted({i for n in numbers for i in _index().get(where_.get(n), {}).get(topic, [])})


def where(file, topic):
    """{section of the topic: [slides of the student's file]}"""
    out = {}
    for n, at in sorted(known(file).items()):
        for i in _index().get(at, {}).get(topic, []):
            out.setdefault(i, []).append(n)
    return dict(sorted(out.items()))


def learn():
    """Make the numbers of all slides that the lessons mention, from the files under Materials."""
    decks = {Path(r.rpartition("#")[0]).stem for d in (CODE_DIR / "lesson_plans").glob("**/*.json") for r in re.findall(r'"([^"#]+\.(?:pptx?|pdf)#\d+)"', d.read_text(encoding="utf-8"))}
    made = {}
    for file in sorted(knowledge.SOURCES.get("slides", [])):
        if Path(file).stem in decks:
            import slide_images
            ls = lines(file)
            made[Path(file).stem] = [prints(ls.get(n, [])) for n in range(1, (slide_images.slide_count(file) or max(ls, default=0)) + 1)]
    old = json.loads(FILE.read_text(encoding="utf-8")) if FILE.is_file() else {}
    FILE.write_text(json.dumps({**old, **made}, separators=(",", ":")).replace("]],", "]],\n") + "\n", encoding="utf-8")
    print({d: len(p) for d, p in made.items()}, "missing:", sorted(decks - set(made) - set(old)))


if __name__ == "__main__":
    if sys.argv[1:] == ["learn"]:
        learn()
    else:
        print(__doc__)
