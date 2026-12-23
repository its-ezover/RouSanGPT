"""Is everything in it? Compares slides with an explanation or with lessons, so that no small detail gets lost.

It counts no meaning, only words: a line of a slide is "missed" when most of its numbers, names and special words stand
nowhere in the text. Good explanations use other words, too, so a missed line is a question to answer, not always a mistake.

    missed(lines, text)         -> the lines of a slide that the text doesn't talk about
    split_seen(answer)          -> (the answer, what the AI has read on the slide and in its pictures)
    slides(path)                -> {number: {"lines": [...], "picture": True}} of a PDF or PowerPoint file, straight from the file
    compare(course, paths)      -> what is on the slides, but in no lesson of the course
"""
import re
from pathlib import Path

# words that say nothing about what a slide teaches
_COMMON = set("""about above according across after again against algorithm allow allows also although always among another answer any approach around
based basic because become becomes been before begin being below best better between both bottom briefly build called came can cannot
case cases certain chapter choose chosen clear come comes common compare complete compute consider consist consists contain contains continued copyright correct could
course create current define defined definition depends describe description desired detail details determine different difference directly discuss does doing done down
during each easier easily easy either else end enough ensure especially even every everything exactly example examples exercise exist exists explain
fact figure final find first follow following follows form found from further general generally get gets give given gives goal good greater happen
have having here high higher however idea important include included includes including indicate individual information input instead into introduction involve involves issue
just keep kind know known large larger last later least less let level like likely line list little long longer look lower made main make
makes making many may mean means method might more most much must name named namely necessary need needed needs never next none note
nothing now number numbers obtain obtained often once one only onto operation order other others otherwise output outline over overall overview own page part
particular parts perform performed performs place point points possible previous problem process produce produced produces property provide provided provides purpose question quite rather
really reading refer referred related remain represent require required requires result results review right same say second section see seen select selected several should show showed shown
shows similar simple simpler simply since single slide slides small smaller some something special specific specified start state step steps still such summary suppose
take taken takes task technique techniques term terms text than that the their them then there therefore these they thing things think third this those three through thus
time times together too top topic topics total towards two type types typical typically under understand until upon use used useful user uses using usually
value values various very via want well what when where whether which while whole will with within without word words work works would write written
year years yes yet your""".split())
_NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,:/]\d+)*(?![\w])")
_NAME = re.compile(r"\b(?=\w*[A-Z]\w*[A-Z0-9]|\w*\d\w*[A-Za-z]|[A-Z]\w*\d)\w{2,}\b")          # DHCP, SubBytes, K1, 0x57, 3DES
_SEEN = re.compile(r"\s*\[\[\s*seen\s*:(.*?)\]\]\s*", re.I | re.S)
ARABIC = re.compile(r"[\u0600-\u06FF]")


def _stem(word):
    word = re.sub(r"(?:isation|ization|ations?|ments?|ness|ings?|ies|ied|ers?|ors?|ed|es|ly|s|e|y)$", "", word) if len(word) > 5 else re.sub(r"s$", "", word)
    return word[:7]


def _marks(text):
    """(numbers and names, special words) of a text: what makes a line different from every other one."""
    text = str(text).replace("\u2013", "-").replace("\u2212", "-")
    numbers = {n.replace(",", "") for n in _NUMBER.findall(text) if len(re.sub(r"\D", "", n)) > 1}
    names = {n.lower() for n in _NAME.findall(text)}
    plain = {_stem(w) for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in _COMMON and w not in names}
    return numbers | {n[:-1] if n.endswith("s") else n for n in names}, plain


def _said(text):
    hard, _ = _marks(text)
    low = str(text).lower()
    return hard | {n.replace(",", "") for n in re.findall(r"\d+(?:[.,:/]\d+)*", low)}, {_stem(w) for w in re.findall(r"[a-z]{3,}", low)}, re.sub(r"[^a-z0-9]+", "", low)


def _in(mark, hard, joined):
    return mark in hard or len(mark) > 3 and re.sub(r"[^a-z0-9]+", "", mark) in joined


def missed(lines, text, said=None):
    """The lines that the text doesn't talk about. In an Arabic text, only numbers and names can be compared."""
    hard, soft, joined = said or _said(text)
    arabic = len(ARABIC.findall(str(text))) > 0.3 * len(re.findall(r"\w", str(text)))
    out = []
    for line in lines:
        if re.search(r"https?:|www\.|©|copyright|all rights reserved", line, re.I):
            continue
        sharp, plain = _marks(line)
        plain = set() if arabic else plain
        if len(sharp) + len(plain) < (1 if sharp else 2):                  # "Example", "Step 1": nothing to look for
            continue
        have = 2 * sum(_in(m, hard, joined) for m in sharp) + len(plain & soft)
        lost_number = sharp and not any(_in(m, hard, joined) for m in sharp)
        if have < .45 * (2 * len(sharp) + len(plain)) or lost_number and len(sharp) > 1:
            out.append(line)
    return list(dict.fromkeys(out))


def split_seen(answer):
    """(the answer without its first line, the list from it): the AI writes down first what it reads on the slide."""
    found = _SEEN.search(answer or "")
    if not found:
        return answer, []
    items = [re.sub(r"\s+", " ", x).strip(" -*\u2022\"'") for x in re.split(r";|\n", found[1])]
    return (answer[:found.start()] + "\n\n" + answer[found.end():]).strip(), [x for x in items if 1 < len(x) < 200][:60]


# ---------- a file, straight from the disk ----------
def _pictures(path):
    """The slides with a picture that is bigger than a logo and doesn't stand on every slide."""
    where = {}
    try:
        if path.suffix.lower() == ".pdf":
            import pypdfium2
            import pypdfium2.raw as raw
            pdf = pypdfium2.PdfDocument(str(path))
            for n, page in enumerate(pdf, 1):
                w, h = page.get_size()
                for o in page.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE], max_depth=4):
                    left, low, right, high = o.get_bounds() if hasattr(o, "get_bounds") else o.get_pos()
                    if (min(right, w) - max(left, 0)) * (min(high, h) - max(low, 0)) > .04 * w * h:
                        where.setdefault((round(left), round(low), round(right), round(high)), set()).add(n)
            count = len(pdf)
        elif path.suffix.lower() == ".pptx":
            from pptx import Presentation

            import ingest_lib
            show = Presentation(str(path))
            for n, slide in enumerate(show.slides, 1):
                for shape in ingest_lib._all_shapes(slide.shapes):
                    if hasattr(shape, "image") and (shape.width or 0) * (shape.height or 0) > .04 * show.slide_width * show.slide_height:
                        where.setdefault((shape.left, shape.top, shape.width, shape.height), set()).add(n)
            count = len(show.slides)
        else:
            return set()
    except Exception as e:
        print(f"  (can't look for pictures in {path.name}: {str(e)[:100]})")
        return set()
    return {n for slides_ in where.values() if len(slides_) < max(3, .3 * count) for n in slides_}


def slides(path):
    import ingest_lib
    import slide_prints
    path, pages = Path(path), {}
    if path.suffix.lower() == ".ppt":                      # an old file: LibreOffice makes a new copy of it
        import slide_images
        path = Path(slide_images.modern(path) or path)
    for place, text in ingest_lib.READERS[path.suffix.lower()](str(path)):
        number = re.search(r"\d+", place)
        if number:
            pages[int(number[0])] = pages.get(int(number[0]), "") + "\n" + text
    pictures = _pictures(path)
    return {n: {"lines": lines, "picture": n in pictures} for n, lines in slide_prints.clean(pages).items()}


# ---------- a whole course ----------
def _outline(lines):
    """A table of contents, or the first page of a chapter: 3.1 ..., 3.2 ..., 3.3 ..."""
    return sum(bool(re.match(r"\s*\d+\.\d+\s", x)) for x in lines) >= 3


def _best(lines, each):
    """How much of a slide the topic says that says the most of it, 0 to 1. A new idea can be made of words that the course has
    already, but then they stand in different topics."""
    sharp, plain = _marks("\n".join(x for x in lines if not re.search(r"https?:|www\.|\u00a9|copyright", x, re.I)))
    if len(sharp) + len(plain) < 4:
        return 1
    return max(((2 * sum(_in(m, x[0], x[2]) for m in sharp) + len(plain & x[1])) / (2 * len(sharp) + len(plain)) for x in each), default=0)



def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def taught(topics):
    """Everything that these topics say, draw and write."""
    import course_guide
    import lesson_player
    out = []
    for t in topics:
        out += _strings((lesson_player.load(t) or {}).get("scenes", []))
        page = course_guide.page(t, lesson=False) or {}
        out += _strings([page.get("sections", []), page.get("remember", []), page.get("mistake", ""), page.get("question", {})])
    return "\n".join(out)


def compare(topics, paths, settled=()):
    """[{"file", "slides": count, "missed": {slide: [lines]}, "pictures": [slides to look at], "new": {slide: title}, "changed":
    {slide: title}}]. settled: {(file name, slide)} that somebody has looked at already.
    new: no single topic talks about this slide, although the course may have all of its words. When the lessons were made
    from an older edition of the slides, new and changed are the slides that this edition doesn't have, or has with other words."""
    import slide_prints
    each = [_said(taught([t])) for t in topics]
    said, out = tuple(set().union(*(x[k] for x in each)) for k in (0, 1)) + ("".join(x[2] for x in each),), []
    for path in map(Path, paths):
        pages = slides(path)
        lost = {n: found for n, p in pages.items() if (path.name, n) not in settled and (found := missed(p["lines"], "", said))}
        same = {n: k for n, (k, _) in slide_prints.matched({n: p["lines"] for n, p in pages.items()}).items()}
        edition = sum(k >= slide_prints.SAME for k in same.values()) >= .3 * max(1, len(same))      # these lessons come from it
        new, changed = {}, {}
        for n, p in pages.items():
            if (path.name, n) in settled or not p["lines"] or _outline(p["lines"]):
                continue
            title = p["lines"][0][:80]
            if edition and n in same:
                (new if same[n] < slide_prints.SAME else changed if same[n] < slide_prints.SIZE else {})[n] = title
            elif not edition and _best(p["lines"], each) < .6:
                new[n] = title
        out.append({"file": path.name, "new": new, "changed": changed, "slides": len(pages), "missed": lost, "pictures": [n for n, p in pages.items() if p["picture"] and (path.name, n) not in settled]})
    return out
