"""The lines of text on a lecture slide, and where each one is (for videos that zoom in
on the line being explained, and for checking that the narration says the slide's
numbers).

A line is {"text": ..., "box": [left, top, right, bottom], "size": the height of one row
of its text} with the box and size as fractions of the slide (0 to 1). Lines come from the slide's PDF page (exact), and, for text that is
only a picture on the slide (a pasted screenshot), from Gemini reading that picture
(ASK, set by the video maker; without it those lines are simply missing). The lines of
a slide are kept in DATA_DIR/slide_cache, so each slide is read once.
"""
import hashlib
import json
import re
import threading

import slide_images

ASK = None                  # ASK(png_bytes) -> [{"text", "box"}] of a picture's lines (fractions of it), or None
PICTURE_AREA = 0.06         # a picture on the slide at least this big may hold text: it is read
_lock = threading.Lock()
_memory = {}

_GLYPH = "-•▪■●‣⁃◦∙·➢❖►–"
_DROP = re.compile(r"[-•▪■●‣⁃◦∙·➢❖►"
                   r"\x00-\x08\x0b-\x1f�]")
_BULLET = re.compile(rf"^\s*[{_GLYPH}]")


def _clean(text):
    text = text.replace("￾", "\x02").replace("\r", " ").replace("\n", " ")
    text = re.sub(r"\x02\s*", "-", text)              # a hyphen where a word is cut at the end of a row
    return " ".join(_DROP.sub(" ", text).split())


def _useful(text):
    return len(re.findall(r"[A-Za-z0-9]", text)) >= 2


def _rows(chars):
    """[(text, (l, t, r, b), starts with a bullet)] lines from the characters [(char,
    (l, t, r, b))] in the order the page gives them, top-down boxes in page units:
    characters next to each other on the same row are one piece; pieces of the same
    row close together (a sentence and its coloured end, "= 1.50/1.54 =" and "97.4%")
    are joined; then the rows of one wrapped bullet are joined into one line. A character can
    come with its font size: (char, box, size)."""
    pieces = []
    for ch, (l, t, r, b), *font in chars:
        if b - t <= 0:
            if pieces and ch.strip() == "":
                pieces[-1][0].append(ch)              # a space has no box: it still parts words
            continue
        h = b - t
        last = pieces[-1] if pieces else None
        if last:
            ll, lt, lr, lb = last[1]
            lh = lb - lt
            overlap = min(b, lb) - max(t, lt)
            if overlap > 0.5 * min(h, lh) and -0.5 * h <= l - lr <= 1.5 * max(h, lh):
                last[0].append(ch)
                last[1] = [min(ll, l), min(lt, t), max(lr, r), max(lb, b)]
                last[2].update(font)
                continue
        pieces.append([[ch], [l, t, r, b], set(font)])
    pieces = [("".join(p[0]), p[1], p[2]) for p in pieces]
    joined = True
    while joined:                                     # pieces of one row: one line
        joined = False
        pieces.sort(key=lambda p: (p[1][1], p[1][0]))
        for i, (ta, a, fa) in enumerate(pieces):
            for j in range(i + 1, len(pieces)):
                tb, b, fb = pieces[j]
                h = min(a[3] - a[1], b[3] - b[1])
                overlap = min(a[3], b[3]) - max(a[1], b[1])
                gap = max(b[0] - a[2], a[0] - b[2])
                glyph = any(not _useful(_clean(t)) and _BULLET.match(t) for t in (ta, tb))   # a bullet sign
                if overlap > 0.6 * h and gap < (3 if glyph else 1.2) * max(a[3] - a[1], b[3] - b[1]):
                    first, second = (ta, tb) if a[0] <= b[0] else (tb, ta)
                    space = "" if gap < 0.15 * h or first.endswith(" ") or second.startswith(" ") else " "
                    pieces[i] = (first + space + second,
                                 [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])], fa | fb)
                    del pieces[j]
                    joined = True
                    break
            if joined:
                break
    rows = [(_clean(t), box, bool(_BULLET.match(t)), fonts) for t, box, fonts in pieces if _useful(_clean(t))]
    return _paragraphs(rows)


def _same_size(a, b, h, h2):
    """Two rows written in the same size: by their fonts, else by how tall they are. ("cached
    version" is not as tall as "cache has up-to-date", which has a "p", but it is the same text.)"""
    if a and b:
        return any(abs(x - y) <= 0.05 * max(x, y) for x in a for y in b)
    return abs(h - h2) <= 0.12 * max(h, h2)


_ITEM = re.compile(r"^\(?(?:\d{1,2}|[a-z])[.)]\s")      # "1. address of ...", "b) ..."
_COUNT = re.compile(r"^(\d{1,3})\s")


def _own_line(above, text):
    """True for the next item of a list ("2. ...", or a row numbered 3 under the row numbered 2)."""
    a, b = _COUNT.match(above), _COUNT.match(text)
    return bool(_ITEM.match(text)) or bool(a and b and int(b[1]) == int(a[1]) + 1)


def _wrapped(chain, rows):
    """The rows that follow each other in one text box, parted where a line really ends: a row
    goes on in the next one only when its next word did not fit on it, one-word labels on top of
    each other (application, transport, network) are labels, and a line never covers another row."""
    if len(chain) > 1 and not rows[chain[0]][2] and all(len(rows[k][0].split()) == 1 for k in chain):
        return [[k] for k in chain]
    right = max(rows[k][1][2] for k in chain)
    lines = [[chain[0]]]
    for k in chain[1:]:
        text, box = rows[k][:2]
        above, up = rows[lines[-1][-1]][:2]
        word = (box[2] - box[0]) * (len(text.split()[0]) + 1) / max(1, len(text))
        fitted = up[2] + word < right - 0.5 * (box[3] - box[1]) and not above.endswith("-")
        boxes = [rows[n][1] for n in lines[-1] + [k]]
        whole = [min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes)]
        covers = any(_inside(r[1], whole) > 0.5 and not any(_inside(r[1], x) > 0.5 for x in boxes)
                     for n, r in enumerate(rows) if n not in chain)
        if fitted or covers or _own_line(above, text):
            lines.append([k])
        else:
            lines[-1].append(k)
    return lines


def _paragraphs(rows):
    """The rows of one wrapped bullet (or title) joined: a row right under another, of the
    same text size, starting where its text starts (or a little to the right) and not
    with a bullet of its own, goes on the line above (see _wrapped)."""
    rows = sorted(rows, key=lambda r: (r[1][1], r[1][0]))
    used, out = set(), []
    for i, (text, box, _, fonts) in enumerate(rows):
        if i in used:
            continue
        last, right, chain, said = box, box[2], [i], text
        for j in range(i + 1, len(rows)):
            if j in used:
                continue
            t2, b2, bullet2, fonts2 = rows[j]
            h, h2 = last[3] - last[1], b2[3] - b2[1]
            if b2[1] - last[3] > 0.6 * max(h, h2):
                break                                 # rows are sorted: nothing nearer below
            if bullet2 or not _same_size(fonts, fonts2, h, h2) or not -0.3 * h <= b2[1] - last[3] <= 0.6 * max(h, h2):
                continue
            if not (last[0] - 0.5 * h <= b2[0] <= last[0] + 4 * h) or b2[0] > right:
                continue
            if said.rstrip().endswith(":") and len(said) < 30:
                break                                 # a heading ("assumptions:"), not a wrapped row
            last, right, fonts, said = b2, max(right, b2[2]), fonts2, said + " " + t2
            chain.append(j)
            used.add(j)
        for line in _wrapped(chain, rows):
            text, box = rows[line[0]][0], list(rows[line[0]][1])
            for k in line[1:]:
                t2, b2 = rows[k][:2]
                text += ("" if text.endswith("-") else " ") + t2
                box = [min(box[0], b2[0]), min(box[1], b2[1]), max(box[2], b2[2]), max(box[3], b2[3])]
            out.append((text, box, rows[line[0]][1][3] - rows[line[0]][1][1]))
    return out


def _area(box):
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def _inside(a, b):
    """How much of box a is inside box b (0 to 1)."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return (w * h) / _area(a) if w > 0 and h > 0 and _area(a) else 0.0


def _no_overlaps(lines):
    """A slide's animation can leave two copies of a text on top of each other: the
    smaller copy is dropped, so a box never holds two lines."""
    lines = sorted(lines, key=lambda ln: -_area(ln["box"]))
    kept = []
    for line in lines:
        if not any(_inside(line["box"], other["box"]) > 0.5 for other in kept):
            kept.append(line)
    return sorted(kept, key=lambda ln: (round(ln["box"][1], 2), ln["box"][0]))


def _pdf_lines(pdf, number):
    """(lines of a PDF page, boxes of its big pictures), both as fractions of the page."""
    import pypdfium2
    import pypdfium2.raw as pdfium_c
    with slide_images._draw_lock:                     # PDFium is not thread-safe
        doc = pypdfium2.PdfDocument(str(pdf))
        try:
            if not 1 <= number <= len(doc):
                return [], []
            page = doc[number - 1]
            width, height = page.get_size()
            text = page.get_textpage()
            chars = []
            for i in range(text.count_chars()):
                ch = text.get_text_range(i, 1)
                l, b, r, t = text.get_charbox(i)
                size = pdfium_c.FPDFText_GetFontSize(text.raw, i)      # (a space can say 1)
                chars.append((ch, (l, height - t, r, height - b), *([size] if size > 1 and ch.strip() and
                                                                    not _BULLET.match(ch) else [])))
            pictures = []
            for obj in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=4):
                l, b, r, t = (obj.get_bounds if hasattr(obj, "get_bounds") else obj.get_pos)()   # pypdfium2 5 or 4
                box = [max(0.0, l / width), max(0.0, 1 - t / height), min(1.0, r / width), min(1.0, 1 - b / height)]
                if _area(box) >= PICTURE_AREA:
                    pictures.append(box)
        finally:
            doc.close()
    lines = [{"text": t, "box": [round(max(0.0, l / width), 4), round(max(0.0, tp / height), 4),
                                 round(min(1.0, r / width), 4), round(min(1.0, bt / height), 4)],
              "size": round(row / height, 4)}                  # the height of one row of its text
             for t, (l, tp, r, bt), row in _rows(chars)]
    return lines, pictures


def _picture_lines(png, box):
    """The lines Gemini reads in one picture of the slide (box: where it is on the slide)."""
    if ASK is None:
        return []
    from io import BytesIO
    from PIL import Image
    img = Image.open(BytesIO(png)).convert("RGB")
    w, h = img.size
    crop = img.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
    out = BytesIO()
    crop.save(out, "PNG")
    try:
        found = ASK(out.getvalue())
    except Exception as e:
        print(f"  (the text of a picture on the slide was not read: {str(e)[:80]})", flush=True)
        return None
    if found is None:                                 # no answer: read again next time
        return None
    lines = []                    # (a row is about twice as tall as a letter is wide: a box of two rows is not one big row)
    for line in found:
        l, t, r, b = (float(v) for v in line["box"])
        if not (0 <= l < r <= 1 and 0 <= t < b <= 1) or not _useful(_clean(line["text"])):
            continue
        bw, bh = box[2] - box[0], box[3] - box[1]
        lines.append({"text": _clean(line["text"]), "box": [round(box[0] + l * bw, 4), round(box[1] + t * bh, 4),
                                                             round(box[0] + r * bw, 4), round(box[1] + b * bh, 4)],
                      "size": round(min((b - t) * bh, 2 * (r - l) * bw * w / h / max(4, len(_clean(line["text"])))), 4)})
    return lines


LINES = 2                   # raise it when lines are read from a page differently: kept ones are read again


def _cache_file(name, number):
    pdf = slide_images.slide_pdf(name)
    if pdf is None:
        return None, None
    info = pdf.stat()
    key = hashlib.sha256(f"{pdf.name}|{info.st_mtime_ns}|{info.st_size}|{number}".encode()).hexdigest()[:24]
    return pdf, slide_images.CACHE / f"lines-{key}.json"


def lines(name, number, read_pictures=True):
    """The text lines of slide `number` of a lecture file, top to bottom: [{"text",
    "box"}], or [] when its pages are not ready as a PDF. read_pictures=False never asks
    Gemini (it uses what was read before), for quick lists."""
    pdf, cache = _cache_file(name, number)
    if pdf is None:
        return []
    with _lock:
        if cache in _memory:
            return _memory[cache]
        try:
            kept = json.loads(cache.read_text(encoding="utf-8"))
            before = kept["lines"]                    # read by an older version: what Gemini read in the slide's
            if kept.get("version") == LINES:          # pictures is still good (its quota is not used again)
                _memory[cache] = before
                return before
        except (OSError, ValueError, KeyError):
            before = None
    try:
        found, pictures = _pdf_lines(pdf, number)
    except Exception as e:
        print(f"  (no text lines of {name}, slide {number}: {str(e)[:80]})", flush=True)
        return []
    complete = True
    for box in pictures:                              # a pasted picture (a screenshot of text) is read once;
        if before is not None:                        # a label written over it stays the real text
            read = [line for line in before if _inside(line["box"], box) > 0.5]
        elif not read_pictures or ASK is None:
            complete = False
            continue
        else:
            png = slide_images.slide_png(name, number)
            read = _picture_lines(png, box) if png else None
        if read is None:
            complete = False
            continue
        real = list(found)
        found += [line for line in read if not any(_inside(line["box"], r["box"]) > 0.5 or
                                                    _inside(r["box"], line["box"]) > 0.5 for r in real)]
    found = _no_overlaps(found)
    with _lock:
        if complete:
            _memory[cache] = found
            try:
                slide_images.CACHE.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps({"lines": found, "version": LINES}), encoding="utf-8")
            except OSError:
                pass
    return found


def as_text(found, most=40):
    """The lines as the video script sees them: "line 1: ..." one per row."""
    return "\n".join(f"line {k}: {line['text']}" for k, line in enumerate(found[:most], start=1))


# ---------- the numbers a slide shows ----------

def numbers_in(text):
    """The numbers of a text as floats: "1.50", ".58", "100K", "1,500,000", "97.4%"."""
    out = []
    for m in re.finditer(r"(?<![\d.])(\d{1,3}(?:,\d{3})+|\d*\.\d+|\d+)", str(text)):
        try:
            out.append(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return out


def _decimals(text):
    return len(text.split(".")[1]) if "." in text else 0


SMALL = 10                  # small whole numbers ("2 paths", "3 steps") are always allowed


def unsupported(sentence, shown):
    """The numbers said in a sentence that the slide does not show (shown: its numbers),
    allowing the same value rounded ("97.4%" said as 97, 0.97 or 0.974) and a percent
    said as a fraction or the other way round ("60%" as 0.6, ".58" as 58 percent)."""
    wrong = []
    for m in re.finditer(r"(?<![\d.])(\d{1,3}(?:,\d{3})+|\d*\.\d+|\d+)", sentence):
        said = m.group(1).replace(",", "")
        value = float(said)
        if value.is_integer() and value <= SMALL:
            continue
        places = _decimals(said)
        ok = False
        for v in shown:
            for candidate in (v, v * 100, v / 100):
                if abs(round(candidate, places) - value) < 1e-9 or abs(candidate - value) < 1e-9:
                    ok = True
                    break
            if ok:
                break
        if not ok:
            wrong.append(m.group(1))
    return wrong
