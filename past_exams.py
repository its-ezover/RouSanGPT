"""Past exams: which slides and topics they asked about, how often, and what to highlight.

An exam is a file under Materials whose name says so ("Midterm 2023.pdf"), a file that the student marked as one, or a
question that the student wrote in the chat ("this came in the final 2022: ..."). Answer keys stay hidden, as everywhere.

    table()                          -> every question: {"exam", "number", "text", "topic", "slides": [[file, number], ...]}
    about("nat", "Ch4.pptx", [74])   -> {"times", "exams", "of", "here", "items", "say"}, or None: never asked
    picture("Ch4.pptx", 74)          -> the slide, with the asked lines highlighted

Everything here is plain word matching on this computer: it costs nothing, and the exam is not sent anywhere for it.
A scanned exam (a photo without text) can't be read.

The app also knows what a few old exams of the university asked about (KNOWN): only the topic of each question. The
questions themselves belong to the people who wrote them, so they are not in here.
"""
import io
import json
import re
import threading

import course_map
import knowledge
from app_paths import CODE_DIR, DATA_DIR

FILE = DATA_DIR / "past_exams.json"
# Old exams that students share at ghirass-jo.com, read in December 2026: the number of a question, and its topic in this app.
KNOWN = {
    "Lab final 2021": ("netlab", {
        1: "packet_tracer_router", 2: "packet_tracer_ipv6", 3: "packet_tracer_intervlan", 4: "packet_tracer_nat", 5: "packet_tracer_nat",
        6: "packet_tracer_simulation", 7: "routing_table", 8: "router_inside", 9: "trunk_rules", 10: "packet_tracer_dynamic", 11: "ftp_rights",
        12: "packet_tracer_ipv6", 13: "ipv6_ospf", 14: "packet_tracer_dynamic", 15: "packet_tracer_dhcp_ftp", 16: "lab_addressing",
        17: "packet_tracer_router", 18: "ftp_rights", 19: "router_inside", 21: "trunk_rules", 22: "nat_lab", 23: "ftp_rights", 24: "lab_addressing",
        25: "packet_tracer_static", 26: "acl_wildcards", 28: "routing_table", 29: "rip_details", 30: "routing_table", 31: "static_route_kinds",
        32: "packet_tracer_dynamic", 33: "ipv6_kinds", 34: "packet_tracer_faults", 35: "nat_lab", 36: "packet_tracer_dhcp_ftp", 37: "nat_names",
        38: "trunk_rules", 39: "nat_lab"}),
    "Lab midterm 2020": ("netlab", {
        1: "network_cables", 2: "packet_tracer_router", 3: "packet_tracer_ipv6", 4: "packet_tracer_dhcp_ftp", 6: "packet_tracer_static packet_tracer_dynamic ipv6_ospf",
        7: "ftp_rights"}),
    "Networks final 2020/2021": ("networks", {
        1: "ip_subnetting", 2: "what_is_the_internet", 3: "generalized_forwarding", 4: "aloha", 5: "udp", 6: "aloha", 7: "nat", 8: "dijkstra", 9: "dijkstra",
        10: "ipv6", 11: "ipv4_datagram", 12: "ip_fragmentation", 13: "dhcp", 14: "routing_to_another_subnet", 15: "tcp_rtt_timeout", 16: "tcp_segments",
        17: "control_plane_intro", 18: "ip_subnetting", 19: "protocol_layers", 20: "circuit_switching", 21: "processes_and_sockets", 22: "switches", 23: "mpls",
        24: "persistent_http", 25: "web_caching", 26: "distance_vector", 27: "vlans", 28: "mac_and_arp", 29: "csma_cd", 30: "routing_algorithms", 31: "dijkstra",
        32: "intra_as_routing"}),
}
CHAT = "a question you wrote in the chat"
_WORDS = {"exam", "exams", "midterm", "midterms", "mid", "final", "finals", "test", "tests", "امتحان", "فاينل", "ميد"}
_NOT_AN_EXAM = {"project", "report", "slides", "lecture", "testing"}
_lock, _cache = threading.RLock(), {"key": None, "rows": []}


# ---------- which files, which questions ----------
def _saved():
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
        return {"files": dict(data.get("files", {})), "questions": list(data.get("questions", []))}
    except (OSError, ValueError):
        return {"files": {}, "questions": []}


def _save(data):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_name(FILE.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(FILE)


def is_exam(name, marks=None):
    marks = _saved()["files"] if marks is None else marks
    group = knowledge.classify(name)
    if group in ("answers", "slides"):                   # (an answer key never counts, whatever the student marks)
        return False
    if name in marks:
        return bool(marks[name])
    words = set(re.split(r"[^a-z\u0600-\u06ff]+", name.lower()))
    return bool(words & _WORDS) and not words & _NOT_AN_EXAM


def mark(name, exam):
    with _lock:
        data = _saved()
        data["files"][name] = bool(exam)
        _save(data)


def add_question(text, exam=""):
    """A question from the chat. The same question of the same exam is kept once."""
    text, exam = " ".join(str(text).split())[:2000], " ".join(str(exam).split())[:60]
    with _lock:
        data = _saved()
        if not any(q["text"] == text and q["exam"] == exam for q in data["questions"]):
            data["questions"].append({"exam": exam, "text": text})
            _save(data)


def _text_of(name):
    """The pages of a file, put together from its pieces (each piece repeats the last 150 letters of the one before)."""
    with knowledge._db_lock:
        rows = knowledge._db.execute("SELECT location, pid, text FROM pieces WHERE source = ? ORDER BY id", (name,)).fetchall()
    pages = {}
    for location, pid, text in rows:
        first = str(pid).rsplit("|", 1)[-1] == "0"
        pages[location] = text if first or location not in pages else pages[location] + text[150:]
    return list(pages.values())


_START = re.compile(r"(?mi)^[ \t]*(?:(?:question|problem|q)[ \t]*[#.:]?[ \t]*(\d{1,2})\b[ \t.:)\-]*|(\d{1,2})[ \t]*[.)\-][ \t]*(?=\S))")


def split(pages):
    """[(number, text)] of the questions of an exam. Numbers have to go up, so a list inside a question doesn't cut it."""
    text, cuts, last = "\n".join(pages), [], 0
    for m in _START.finditer(text):
        number, named = int(m[1] or m[2]), bool(m[1])
        if number == last + 1 or (named and last < number <= last + 3):
            cuts.append((m.start(), m.end(), number))
            last = number
    if len(cuts) < 2:                                     # no numbers: every page is one
        return [(None, " ".join(p.split())) for p in pages if len(p.split()) >= 5]
    ends = [c[0] for c in cuts[1:]] + [len(text)]
    return [(n, body) for (_, start, n), end in zip(cuts, ends) if len((body := " ".join(text[start:end].split())).split()) >= 3]


# ---------- which slides do they ask about? ----------
def _slides_for(question, topic):
    """The slides that a question is about, three at most: [[file, number], ...]"""
    import your_slides
    files = list(knowledge.SOURCES.get("slides", []))
    entry = course_map.by_id(topic) if topic else None
    names = your_slides._names(entry) if entry else []
    best = {}
    for query in [question, entry["title"] if entry else ""]:
        for _, source, location, text in knowledge._keyword(query, files, 40) if query else []:
            number = re.search(r"\b(?:slide|page) (\d+)", location or "")
            if not number or knowledge.is_toc(text):
                continue
            title = next((ln.strip() for ln in text.splitlines() if len(ln.strip()) > 3), "")
            points = knowledge.coverage(question, text) + .6 * knowledge.coverage(title, question) + \
                (.5 if any(n in your_slides._plain(title) for n in names) else .2 if any(n in your_slides._plain(text) for n in names) else 0)
            best[source, int(number[1])] = max(points, best.get((source, int(number[1])), 0))
    top = sorted(best.items(), key=lambda x: -x[1])[:3]
    return [[f, n] for (f, n), p in top if p >= .7 and p >= .8 * top[0][1]]


def table():
    """Every question of every past exam, with its topic and slides. It is worked out again only when the files have changed."""
    import topic_pack
    with _lock:
        data = _saved()
        exams = sorted(n for g in ("homework", "other") for n in knowledge.SOURCES.get(g, []) if is_exam(n, data["files"]))
        key = json.dumps([exams, sorted(knowledge.PIECES.items()), data], ensure_ascii=False)
        if _cache["key"] == key:
            return _cache["rows"]
        rows = []
        for name in exams:
            label = re.sub(r"[_\s]+", " ", re.sub(r"\.\w+$", "", name)).strip()
            rows += [{"exam": label, "number": n, "text": text[:1500]} for n, text in split(_text_of(name))]
        rows += [{"exam": q["exam"] or CHAT, "number": None, "text": q["text"]} for q in data["questions"]]
        for r in rows:
            entry = topic_pack.find(r["text"])
            r["topic"] = entry["id"] if entry else None
            r["slides"] = _slides_for(r["text"], r["topic"])
        rows += [{"exam": exam, "number": n, "text": "", "topic": t, "slides": []} for exam, (_, asked) in KNOWN.items() for n, ts in asked.items() for t in ts.split()]
        _cache.update(key=key, rows=rows)
        return rows


def _course(topic):
    return (course_map.by_id(topic) or {}).get("course") if topic else None


def exams_of(course=None):
    """The exams that asked something about this course. An exam where no question fits any topic counts for every course."""
    found = {}
    for r in table():
        found.setdefault(r["exam"], set()).add(_course(r["topic"]))
    return [exam for exam, courses in found.items() if course is None or course in courses or courses == {None}]


def _where(r):
    return r["exam"] + (f" (question {r['number']})" if r["number"] else "")


def about(topic=None, file=None, numbers=(), language="english"):
    """How often the past exams asked about this slide, or about its topic. None when never."""
    rows = table()
    on_slide = [r for r in rows if file and any(f == file and n in numbers for f, n in r["slides"])]
    items = on_slide or [r for r in rows if topic and r["topic"] == topic]
    if not items:
        return None
    exams = list(dict.fromkeys(r["exam"] for r in items))
    every = len(set(exams) | set(exams_of(_course(topic or items[0]["topic"]))))
    often = len(exams) >= 2 and len(exams) >= every / 2
    shown = [{"where": _where(r), "text": r["text"]} for r in items if r["text"]]          # the questions themselves, and for the old exams in KNOWN only their numbers
    for exam in dict.fromkeys(r["exam"] for r in items if not r["text"]):
        numbers_ = [str(r["number"]) for r in items if r["exam"] == exam and not r["text"]]
        shown.append({"where": f"{exam} (question{'s' if len(numbers_) > 1 else ''} {', '.join(numbers_)})", "text": ""})
    ar, places = language == "arabic", ", ".join(x["where"] for x in shown[:4]) + (", …" if len(shown) > 4 else "")
    if ar:
        say = f"⭐ **بالامتحانات:** {'هاي السلايد' if on_slide else 'هاد الموضوع'} إجا بـ {len(exams)} من {every} امتحانات: {places}." + (" **مهم كثير!**" if often else "")
    else:
        say = f"⭐ **Past exams:** {'this slide' if on_slide else 'this topic'} came in {len(exams)} of {every} exam{'s' if every != 1 else ''}: {places}." + (" **Very important!**" if often else "")
    return {"times": len(items), "exams": len(exams), "of": every, "here": bool(on_slide), "often": often, "say": say,
            "items": shown[:6]}


def ranking(course=None, chapter=None, own=False):
    """[(topic entry, exams, times)], the most frequent first. own: only the exams that the student added."""
    count = {}
    for r in table():
        if own and r["exam"] in KNOWN:
            continue
        entry = course_map.by_id(r["topic"]) if r["topic"] else None
        if entry and (course is None or chapter is None and entry["course"] == course or course_map.inside(entry, course, chapter)):
            seen = count.setdefault(entry["id"], (entry, set(), []))
            seen[1].add(r["exam"])
            seen[2].append(r)
    return sorted(((e, len(x), len(rows)) for e, x, rows in count.values()), key=lambda x: (-x[1], -x[2], x[0]["order"]))


# ---------- the student writes a question from an exam ----------
_KIND = r"(?:mid ?-?term|final|exam|test|quiz|first|second|فاينل|ميد|فيرست|سكند|امتحان)"
_CAME = re.compile(rf"(?:\b(?:came|was|is|were|appeared|asked)\b(?: up)? (?:in|on|from) (?P<a>[^:\n]{{0,40}}\b{_KIND}\b[^:\n]{{0,25}})|\b(?:past|previous|old|last year'?s?)?\s*{_KIND}(?: exam)? question\b(?P<b>[^:\n]{{0,40}})"
                   rf"|(?:إجا|اجا|اجت|إجت|من) (?P<c>[^:\n]{{0,20}}{_KIND}[^:\n]{{0,25}}))\s*[:\n]\s*(?P<question>.+)", re.I | re.S)


def from_message(text):
    """(question, exam) when a message brings an exam question ("this came in the final 2022: ..."), or None."""
    m = _CAME.search(str(text or ""))
    if not m or len(m["question"].split()) < 4:
        return None
    exam = " ".join((m["a"] or m["b"] or m["c"] or "").split())
    exam = re.sub(r"^(?:the|an?|our|my|last year'?s?|بال|ال)\s*", "", exam, flags=re.I).strip(" ()-,.")
    return m["question"].strip(), exam[:1].upper() + exam[1:]


_ASKS_WHAT = re.compile(r"\b(?:important|frequent\w*|common\w*|likely|repeated|most asked|come[s]? up|came|focus|expect)\b.{0,60}\b(?:exams?|midterms?|finals?)\b"
                        r"|\b(?:exams?|midterms?|finals?)\b.{0,60}\b(?:important|frequent\w*|common\w*|likely|repeated|focus|most)\b|(?:شو|ايش).{0,30}(?:مهم|بيجي|بتيجي|بتكرر).{0,30}(?:امتحان|فاينل|ميد)", re.I)


def asks_what(text):
    """"What is important for the exam?" """
    return len(str(text or "")) < 200 and _ASKS_WHAT.search(str(text or "")) is not None


# ---------- the highlight on the slide ----------
def boxes(file, number, texts):
    """The lines of a slide that the questions are about: [(left, top, right, bottom)] as parts of the page, four at most."""
    import slide_images
    pdf = slide_images.slide_pdf(file)
    if pdf is None or not texts:
        return []
    import pypdfium2
    asked, found = {w for t in texts for w in knowledge.words(t)}, []
    with slide_images._draw_lock:
        doc = pypdfium2.PdfDocument(str(pdf))
        try:
            if not 1 <= number <= len(doc):
                return []
            page = doc[number - 1]
            words, (width, height) = page.get_textpage(), page.get_size()
            for k in range(min(300, words.count_rects())):
                left, bottom, right, top = words.get_rect(k)
                said = [w for w in dict.fromkeys(knowledge.words(words.get_text_bounded(left, bottom, right, top))) if not w.isdigit() and len(w) > 2]
                weight = {w: knowledge._idf(w)[1] if knowledge._idf(w)[0] else 0 for w in said}
                hit = sum(weight[w] for w in said if w in asked)
                if said and hit >= .45 * sum(weight.values()) and hit > 0 and top > bottom:
                    found.append((hit, (left / width, 1 - top / height, right / width, 1 - bottom / height)))
        finally:
            doc.close()
    return [b for _, b in sorted(found, key=lambda x: -x[0])[:4]]


def picture(file, number, topic=None):
    """The PNG of a slide of the student, with a highlight and a star when a past exam asked about it."""
    import your_slides
    png, seen = your_slides.png(file, number), about(topic, file, [number])
    if not png or not seen or not seen["here"]:
        return png
    from PIL import Image, ImageChops, ImageDraw, ImageFont
    import slide_images
    if slide_images.slide_pdf(file) is None:              # the place of the words is only known from the PDF of the whole file
        try:
            slide_images._full(slide_images.MATERIALS / file)
        except Exception as e:
            print(f"  (no highlight on {file}: {str(e)[:120]})", flush=True)
    image = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = image.size
    layer = Image.new("RGB", image.size, "white")
    draw = ImageDraw.Draw(layer)
    for left, top, right, bottom in boxes(file, number, [i["text"] for i in seen["items"]]):
        pad = h * .006
        draw.rounded_rectangle((left * w - pad, top * h - pad, right * w + pad, bottom * h + pad), h * .01, fill=(255, 236, 92))
    image = ImageChops.multiply(image, layer)
    draw, text = ImageDraw.Draw(image), f"EXAM  {seen['exams']}x"
    font = ImageFont.truetype(str(CODE_DIR / "web" / "fonts" / "Inter-Bold.ttf"), max(12, round(h * .036)))
    wide = draw.textlength(text, font=font) + h * .04
    draw.rounded_rectangle((w - wide - h * .02, h * .02, w - h * .02, h * .02 + h * .062), h * .031, fill=(199, 86, 18))
    draw.text((w - h * .02 - wide / 2, h * .051), text, font=font, fill="white", anchor="mm")
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()
