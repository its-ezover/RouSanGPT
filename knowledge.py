"""The course materials: which files the tutor knows, and searching them.

Shared by the tutor (agent.py), quizzes and videos, so that they all see the same
files, including the ones added in the app while it runs.

Two parts, used together on every search ("hybrid" search):

  1. The materials file, DATA_DIR/course_materials.db: every text piece in SQLite
     with a keyword index (FTS5). It is the real store of the materials and the same
     format as the phone app's (android/build_materials.py). A fresh install gets it
     ready-made when the installer ships one (CODE_DIR/course_materials.db).
     Keyword search is exact: it finds "Playfair", "CIDR" or "SYN ACK" at once.
  2. ChromaDB (DATA_DIR/course_db): the same pieces as numbers, for searching by
     meaning ("how do computers find each other's names" finds DNS). It is kept in
     step with the materials file in the background, so it is rebuilt by itself when
     it is missing or a file was added. While it is not ready, keyword search alone
     answers.

The two result lists are merged with reciprocal rank fusion: a piece ranked high in
either list ranks high, and a piece found by both ranks highest. Index pages, contents
pages and "Chapter outline" slides are skipped, and a keyword hit only counts when it
has most of the question's important words (see compare notes in the README).
"""
import math
import re
import sys
import sqlite3
import threading

from app_paths import CODE_DIR, DATA_DIR

STORE_FILE = DATA_DIR / "course_materials.db"
BUNDLED_FILE = CODE_DIR / "course_materials.db"     # shipped by the installer, if any
CHROMA_DIR = DATA_DIR / "course_db"

# The Windows setup ships the search model in app\models, so the first start does not
# have to download it (elsewhere Chroma downloads it once to ~/.cache/chroma)
_BUNDLED_MODEL = CODE_DIR / "models" / "all-MiniLM-L6-v2"

# Whole words of the file name (split at anything that is not a letter), so
# 'DNS_name_resolution.pdf' is not an answer key and 'HW2.pdf' is homework
ANSWER_KEY_WORDS = {"solution", "solutions", "answer", "answers"}   # hidden from the tutor
HOMEWORK_WORDS = {"hw", "homework", "homeworks", "assignment", "assignments",
                  "question", "questions"}                          # labelled as homework
GROUPS = ("slides", "homework", "other", "answers")
DECKS = set()                    # PDF files with wide pages and little text on each


def classify(name):
    n = name.lower()
    words = set(re.split(r"[^a-z]+", n))
    if words & ANSWER_KEY_WORDS:         # first: an answer key stays hidden even as slides
        return "answers"
    if n.endswith((".pptx", ".ppt")):
        return "slides"
    if words & HOMEWORK_WORDS:
        return "homework"
    if n.endswith(".pdf") and re.match(r"ch(apter)?[\s_-]*\d", n):
        return "slides"                  # lecture slides saved as PDF, e.g. 'Ch02-Number Theory.pdf'
    if name in DECKS and not words & {"exam", "exams", "midterm", "mid", "final", "quiz", "test", "book"}:
        return "slides"                  # a PDF that looks like slides, whatever its name is (ingest_lib._looks)
    return "other"


# ---------------------------------------------------------------- the materials file

_db_lock = threading.RLock()
_db = sqlite3.connect(STORE_FILE, check_same_thread=False)
_db.executescript("""
    CREATE TABLE IF NOT EXISTS pieces (id INTEGER PRIMARY KEY, pid TEXT UNIQUE, source TEXT,
                                       location TEXT, grp TEXT, text TEXT);
    CREATE INDEX IF NOT EXISTS pieces_source ON pieces(source);
    CREATE TABLE IF NOT EXISTS decks (source TEXT PRIMARY KEY);
    CREATE VIRTUAL TABLE IF NOT EXISTS pieces_fts USING fts5(
        text, content='pieces', content_rowid='id', tokenize='unicode61 remove_diacritics 2');
    CREATE TRIGGER IF NOT EXISTS pieces_ai AFTER INSERT ON pieces BEGIN
        INSERT INTO pieces_fts (rowid, text) VALUES (new.id, new.text); END;
    CREATE TRIGGER IF NOT EXISTS pieces_ad AFTER DELETE ON pieces BEGIN
        INSERT INTO pieces_fts (pieces_fts, rowid, text) VALUES ('delete', old.id, old.text); END;
""")
_db.commit()
_idf_cache = {}


def mark_deck(name, yes):
    """Remember that a PDF is a set of slides, or that it isn't."""
    with _db_lock:
        _db.execute("INSERT OR IGNORE INTO decks (source) VALUES (?)" if yes else "DELETE FROM decks WHERE source = ?", (name,))
        _db.commit()
    (DECKS.add if yes else DECKS.discard)(name)


def count():
    with _db_lock:
        return _db.execute("SELECT COUNT(*) FROM pieces").fetchone()[0]


def _insert(rows):
    """rows: (pid, source, location, text). Replaces pieces with the same pid."""
    with _db_lock:
        _db.executemany("DELETE FROM pieces WHERE pid = ?", [(r[0],) for r in rows])
        _db.executemany("INSERT INTO pieces (pid, source, location, grp, text) VALUES (?, ?, ?, ?, ?)",
                        [(pid, src, loc, classify(src), text) for pid, src, loc, text in rows])
        _db.commit()
        _idf_cache.clear()


def _import_from_chroma():
    """First start after the update: copy the pieces of the old Chroma-only database
    (their ids are kept, so the meaning index needs no rebuilding)."""
    if not (CHROMA_DIR / "chroma.sqlite3").is_file():
        return 0
    con = sqlite3.connect(f"file:{CHROMA_DIR / 'chroma.sqlite3'}?mode=ro", uri=True)
    try:
        rows = {}
        for emb_id, key, value in con.execute(
                "SELECT e.embedding_id, m.key, m.string_value FROM embedding_metadata m "
                "JOIN embeddings e ON e.id = m.id "
                "WHERE m.key IN ('chroma:document', 'source', 'location')"):
            rows.setdefault(emb_id, {})[key] = value
    except sqlite3.Error as e:
        print("  (could not read the old course database:", e, ")")
        return 0
    finally:
        con.close()
    pieces = [(pid, r["source"], r.get("location", ""), r["chroma:document"])
              for pid, r in rows.items() if r.get("source") and (r.get("chroma:document") or "").strip()]
    if pieces:
        _insert(pieces)
    return len(pieces)


def _import_bundled():
    """A fresh install: the materials file the installer shipped (the phone app's format,
    which has no piece ids, so they are made the same way ingest_lib makes them)."""
    if not BUNDLED_FILE.is_file():
        return 0
    con = sqlite3.connect(f"file:{BUNDLED_FILE}?mode=ro", uri=True)
    try:
        seen, pieces = {}, []
        for src, loc, text in con.execute("SELECT source, location, text FROM pieces ORDER BY id"):
            n = seen.get((src, loc), 0)
            seen[(src, loc)] = n + 1
            pieces.append((f"{src}|{loc}|{n}", src, loc, text))
    finally:
        con.close()
    if pieces:
        _insert(pieces)
    return len(pieces)


if count() == 0:
    _moved = _import_from_chroma() or _import_bundled()
    if _moved:
        print(f"  (course materials: {_moved} pieces ready in {STORE_FILE.name})")

NOTES_DIR = CODE_DIR / "study_notes"     # RouSanGPT's own study notes, shipped with the app


def _import_notes():
    """Add the study notes that ship with the app (new or changed files only; a file's
    fingerprint is kept, so an updated app replaces its old notes)."""
    import hashlib
    import ingest_lib
    if not NOTES_DIR.is_dir():
        return 0
    with _db_lock:
        _db.execute("CREATE TABLE IF NOT EXISTS notes_seen (source TEXT PRIMARY KEY, sha TEXT)")
        seen = dict(_db.execute("SELECT source, sha FROM notes_seen").fetchall())
    added = 0
    for path in sorted(NOTES_DIR.glob("*.md")):
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if seen.get(path.name) == sha:
            continue
        pieces = [(f"{path.name}|{loc}|{i}", loc, piece)
                  for loc, text in ingest_lib.read_md(path)
                  for i, piece in enumerate(ingest_lib.split_text(text)) if piece.strip()]
        with _db_lock:
            _db.execute("DELETE FROM pieces WHERE source = ?", (path.name,))
            _db.commit()
        _insert([(pid, path.name, loc, text) for pid, loc, text in pieces])
        with _db_lock:
            _db.execute("INSERT OR REPLACE INTO notes_seen VALUES (?, ?)", (path.name, sha))
            _db.commit()
        added += len(pieces)
    return added


try:
    _notes = _import_notes()
    if _notes:
        print(f"  (study notes: {_notes} pieces added)")
except Exception as e:                       # never stop the app over the notes
    print("  (could not add the study notes:", str(e)[:120], ")")


# ---------------------------------------------------------------- which files

SOURCES = {g: [] for g in GROUPS}        # group -> file names
PIECES = {}                              # file name -> number of pieces
_sources_lock = threading.Lock()


def refresh_sources():
    """Re-read which files are in the materials (after adding or removing one)."""
    with _db_lock:
        counts = dict(_db.execute("SELECT source, COUNT(*) FROM pieces GROUP BY source").fetchall())
        DECKS.clear()
        DECKS.update(r[0] for r in _db.execute("SELECT source FROM decks"))
    groups = {g: [] for g in GROUPS}
    for name in sorted(counts):
        groups[classify(name)].append(name)
    with _sources_lock:
        SOURCES.clear()
        SOURCES.update(groups)
        PIECES.clear()
        PIECES.update(counts)
    if "topic_scope" in sys.modules:          # its topic sections and decks were made from the old files
        sys.modules["topic_scope"].reset()


def materials():
    """The files in the materials: [{name, group, pieces}], sorted by name."""
    with _sources_lock:
        return [{"name": n, "group": classify(n), "pieces": c} for n, c in sorted(PIECES.items())]


refresh_sources()


# ---------------------------------------------------------------- the meaning index

# Loaded on first use (and downloaded on the very first start). The lock makes sure two
# threads never load or download the model at the same time.
_model_lock = threading.Lock()
_chroma = {"embedder": None, "collection": None, "failed": None}


def _collection():
    """The Chroma collection, or None when Chroma cannot be used here."""
    if _chroma["collection"] is not None or _chroma["failed"]:
        return _chroma["collection"]
    with _model_lock:
        if _chroma["collection"] is None and not _chroma["failed"]:
            try:
                import chromadb
                from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
                if _BUNDLED_MODEL.is_dir():
                    from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2
                    ONNXMiniLM_L6_V2.DOWNLOAD_PATH = _BUNDLED_MODEL
                embedder = DefaultEmbeddingFunction()
                client = chromadb.PersistentClient(path=str(CHROMA_DIR))
                _chroma["collection"] = client.get_or_create_collection(
                    "course", embedding_function=embedder)
                _chroma["embedder"] = embedder
            except Exception as e:              # no chromadb, a broken model download...
                _chroma["failed"] = str(e)
                print("  (meaning search is off, keyword search only:", str(e)[:120], ")")
    return _chroma["collection"]


def warm_up():
    """Load the meaning model now, so the first question is fast, and (once per run)
    bring the meaning index up to date in the background. Safe to call often."""
    if _collection() is not None and _chroma["embedder"] is not None:
        _chroma["embedder"](["warm up"])
        if not _sync_state["started"]:
            _sync_state["started"] = True
            start_background_sync()


_sync_state = {"running": False, "done": False, "message": "", "started": False}
_sync_lock = threading.Lock()


def sync_meaning_index(progress=None):
    """Make Chroma hold exactly the pieces of the materials file: add the missing ones
    (in batches, so a fresh install builds it bit by bit) and delete the extra ones.
    Runs in the background at start; search works all along."""
    with _sync_lock:
        _sync_state.update(running=True, done=False)
        try:
            col = _collection()
            if col is None:
                return
            have = set(col.get(include=[])["ids"])
            with _db_lock:
                want = {pid: (src, loc, text) for pid, src, loc, text in
                        _db.execute("SELECT pid, source, location, text FROM pieces")}
            extra = list(have - set(want))
            for i in range(0, len(extra), 500):
                col.delete(ids=extra[i:i + 500])
            missing = [pid for pid in want if pid not in have]
            for i in range(0, len(missing), 100):
                batch = missing[i:i + 100]
                col.upsert(ids=batch, documents=[want[p][2] for p in batch],
                           metadatas=[{"source": want[p][0], "location": want[p][1]} for p in batch])
                _sync_state["message"] = f"meaning index: {min(i + 100, len(missing))}/{len(missing)} new pieces"
                if progress:
                    progress(_sync_state["message"])
            if missing:
                print(f"  (meaning index: added {len(missing)} pieces)")
            _sync_state["message"] = ""
        except Exception as e:
            print("  (could not update the meaning index, keyword search still works:", str(e)[:120], ")")
        finally:
            _sync_state.update(running=False, done=True)


def start_background_sync():
    if not _sync_state["running"]:
        threading.Thread(target=sync_meaning_index, daemon=True).start()


# ---------------------------------------------------------------- adding and removing

def add_pieces(name, pieces):
    """pieces: [(pid, location, text)] of one file. Stored in both parts."""
    if not pieces:
        return 0
    _insert([(pid, name, loc, text) for pid, loc, text in pieces])
    col = _collection()
    if col is not None:
        try:
            for i in range(0, len(pieces), 200):
                batch = pieces[i:i + 200]
                col.upsert(ids=[p[0] for p in batch], documents=[p[2] for p in batch],
                           metadatas=[{"source": name, "location": p[1]} for p in batch])
        except Exception as e:
            print("  (meaning index not updated, it catches up at the next start:", str(e)[:120], ")")
    return len(pieces)


def remove_source(name):
    """Remove every piece of one file from both parts."""
    with _db_lock:
        _db.execute("DELETE FROM pieces WHERE source = ?", (name,))
        _db.commit()
        _idf_cache.clear()
    col = _collection()
    if col is not None:
        try:
            col.delete(where={"source": name})
        except Exception as e:
            print("  (meaning index not updated, it catches up at the next start:", str(e)[:120], ")")


# ---------------------------------------------------------------- searching

STOP = set("""a an and are as at be but by can do does for from how i in into is it its
me my of on or so tell than that the their them then there these this to was we what
when where which who why will with you your please explain give show about between
difference ok""".split())


def words(text):
    return [w for w in re.findall(r"\w+", text.lower()) if w not in STOP and len(w) > 1]


def needs_english(text):
    """True for a message with no English letters or digits at all (all Arabic): the
    materials are in English, so searching with its words finds nothing useful. The
    tutor then searches with English keywords itself (search_course_materials)."""
    return bool(text.strip()) and not re.search(r"[A-Za-z0-9]", text)


def _idf(word):
    if word not in _idf_cache:
        with _db_lock:
            df = _db.execute("SELECT COUNT(*) FROM pieces_fts WHERE pieces_fts MATCH ?",
                             (f'"{word}"',)).fetchone()[0]
            total = _db.execute("SELECT COUNT(*) FROM pieces").fetchone()[0]
        _idf_cache[word] = (df, math.log(1 + total / (1 + df)))
    return _idf_cache[word]


def coverage(question, text):
    """How much of the question's meaning-carrying words a piece has, with rare words
    (checksum, Playfair) counting more than common ones (internet, time). Words the
    materials never use (Arabic words, typos) are left out: they cannot match anyway."""
    q = [w for w in dict.fromkeys(words(question)) if _idf(w)[0] > 0]
    if not q:
        return 0.0
    have = set(words(text))
    total = sum(_idf(w)[1] for w in q)
    return sum(_idf(w)[1] for w in q if w in have) / total


def is_toc(text):
    """Index pages, contents pages and 'Chapter outline' slides list every term, so they
    match everything and teach nothing."""
    head = text[:120].lower()
    return ("outline" in head or "contents" in head
            or len(re.findall(r"\bsee\b", text.lower())) >= 3
            or len(re.findall(r",\s*\d{2,4}(?:[–-]\d{2,4})?", text)) >= 6)


def _keyword(text, files, n):
    terms = list(dict.fromkeys(words(text)))
    if not terms or not files:
        return []
    query = " OR ".join(f'"{w}"' for w in terms)        # quoted: AND/NEAR stay plain words
    marks = ",".join("?" * len(files))
    with _db_lock:
        return _db.execute(
            "SELECT p.pid, p.source, p.location, p.text FROM pieces_fts JOIN pieces p "
            f"ON p.id = pieces_fts.rowid WHERE pieces_fts MATCH ? AND p.source IN ({marks}) "
            "ORDER BY bm25(pieces_fts) LIMIT ?", (query, *files, n)).fetchall()


def _meaning(embedding, files, n):
    col = _collection()
    if embedding is None or col is None or not files:
        return []
    r = col.query(query_embeddings=embedding, n_results=n, where={"source": {"$in": list(files)}})
    return [(pid, m["source"], m["location"], doc)
            for pid, doc, m in zip(r["ids"][0], r["documents"][0], r["metadatas"][0])]


def _fuse(lists, n, k=60):
    """Reciprocal rank fusion. Ties keep the meaning-search order (it comes first)."""
    score, piece = {}, {}
    for lst in lists:
        for rank, p in enumerate(lst):
            score[p[0]] = score.get(p[0], 0.0) + 1.0 / (k + rank + 1)
            piece.setdefault(p[0], p)
    return [piece[pid] for pid in sorted(score, key=score.get, reverse=True)[:n]]


# "chapter 5 slide 14" names a place, not a topic: the numbers are in the file name and
# the location, not in the text, so the searches below cannot find it. Arabic words
# ("شابتر 5 سلايد 14") and Arabic digits work too (\d and int() read them).
_WORD_NUMBERS = {w: n for n, w in enumerate(
    "one two three four five six seven eight nine ten eleven twelve".split(), 1)}
_NUMBER = r"(\d{1,2}(?!\d)|(?:" + "|".join(_WORD_NUMBERS) + r")\b)"
_CHAPTER = re.compile(r"(?:(?<![a-z])(?:chapter|chap|ch)|شابتر|تشابتر|الفصل|فصل)"
                      r"[\s._#-]*(?:(?:number|num|no\.?|رقم)\s*)?" + _NUMBER, re.I)
_SLIDE = re.compile(r"(?:(?<![a-z])(slides?)|سلايدات|سلايد|شريحة)\s*(?:number|num|no\.?|رقم)?\s*#?\s*"
                    r"(\d{1,3}(?!\d)(?:\s*(?:,\s*and|-|–|,|to\b|and\b|&)\s*\d{1,3}(?!\d))*)", re.I)
_NTH_SLIDE = re.compile(r"\b(\d{1,3})(?:st|nd|rd|th)\s+slide\b", re.I)
MAX_SLIDES = 5                           # "slides 1-60" must not fill the whole prompt


def chapter_reference(text):
    """The chapter number a message names, or None."""
    m = _CHAPTER.search(text)
    return (_WORD_NUMBERS.get(m.group(1).lower()) or int(m.group(1))) if m else None


_COURSES = {"networks": ("networks", "network", "networking", "computer networks"),
            "crypto": ("crypto", "cryptography", "security", "network security")}
_SKIP_HEADING = re.compile(r"^(?:introduction|intro|outline|contents?|chapter (?:\d+ )?(?:outline|goals|summary)|"
                           r"summary|key facts\b.*|.*\(summary\)|roadmap|questions?|references?|thank you|"
                           r"review questions?|.*\boutline)$", re.I)


def chapter_title(name):
    """("Networks", "Network Layer Data Plane") from a file name such as 'Networks Ch4 -
    Network Layer Data Plane (RouSanGPT study notes).md' or 'Ch02-Number Theory.pdf'."""
    stem = re.sub(r"\.[a-z0-9]+$", "", str(name), flags=re.I)
    stem = re.sub(r"\s*\([^)]*\)\s*$", "", stem)
    m = _CHAPTER.search(stem)
    course = stem[:m.start()].strip(" -_") if m else ""
    title = stem[m.end():].strip(" -_:.") if m else stem
    return course, title


def _headings(name):
    """A file's section headings in order: the title (first line) of each slide, or the
    location of each part of a notes file. Outlines, introductions and summaries are left out."""
    with _db_lock:
        rows = _db.execute("SELECT location, text FROM pieces WHERE source = ? ORDER BY id", (name,)).fetchall()
    out = []
    for location, text in rows:
        if re.fullmatch(r"(?:slide|page) \d+", str(location)):
            lines = [ln.strip() for ln in str(text).splitlines() if ln.strip()]
            heading = lines[0] if lines else ""
            if is_toc(text) or len(heading) > 90:
                continue
        else:
            heading = str(location)
        heading = " ".join(heading.split()).strip(" -:#*")
        if heading and not _SKIP_HEADING.match(heading) and heading not in out:
            out.append(heading)
    return out


def section_text(name, headings, most=1600):
    """The text of these sections of a file, joined (at most `most` letters)."""
    if not headings:
        return ""
    with _db_lock:
        rows = _db.execute("SELECT location, text FROM pieces WHERE source = ? ORDER BY id", (name,)).fetchall()
    wanted = set(headings)
    parts = []
    for location, text in rows:
        first = next((ln.strip() for ln in str(text).splitlines() if ln.strip()), "")
        if str(location) in wanted or " ".join(first.split()).strip(" -:#*") in wanted:
            parts.append(re.sub(r"^.*? - .*? - ", "", " ".join(str(text).split()), count=1))
    return " ".join(parts)[:most]


def chapters(number=None):
    """The chapters in the materials: [{"course", "chapter", "title", "file", "headings"}],
    one per course and chapter (its slides when there are some, else its notes).
    number: only that chapter number."""
    found = {}
    for group in ("slides", "other"):
        for name in SOURCES.get(group, []):
            n = chapter_reference(name)
            if n is None or (number is not None and n != number):
                continue
            course, title = chapter_title(name)
            key = (course.lower() or "?", n)
            if key in found and found[key]["group"] == "slides":
                continue
            heads = _headings(name)
            if len(heads) >= 3:
                found[key] = {"course": course, "chapter": n, "title": title, "file": name, "headings": heads,
                              "group": group}
    return sorted(found.values(), key=lambda c: (c["course"], c["chapter"]))


def slide_reference(text):
    """(chapter or None, [slide numbers]) that a message names, or None without a slide.
    'slide 5-14' is the number printed on the slide (chapter 5, slide 14);
    'slides 5-8' is a range and 'slides 5, 7 and 9' a list."""
    chapter = chapter_reference(text)
    m = _SLIDE.search(text)
    if not m:
        m = _NTH_SLIDE.search(text)
        return (chapter, [int(m.group(1))]) if m else None
    plural = (m.group(1) or "").lower() == "slides"
    parts = re.split(r"\s*(,\s*and|-|–|,|to|and|&)\s*", m.group(2), flags=re.I)
    numbers = [int(parts[0])]
    for sep, number in zip(parts[1::2], parts[2::2]):
        number = int(number)
        if sep in ("-", "–") and len(parts) == 3 and not plural and chapter in (None, numbers[0]):
            return numbers[0], [number]
        if sep in ("-", "–") or sep.lower() == "to":
            numbers += range(numbers[-1] + 1, min(number, numbers[-1] + MAX_SLIDES) + 1)
        else:
            numbers.append(number)
    # ("slide 14, 5 times": without the plural, a comma does not start a list)
    if not plural and m.group(1) and "," in parts[1:2]:
        numbers = numbers[:1]
    return chapter, list(dict.fromkeys(numbers))[:MAX_SLIDES]


def find_slides(text, files):
    """The slides a message names by number (see slides_at)."""
    ref = slide_reference(text)
    return slides_at(*ref, files) if ref else []


def slides_at(chapter, numbers, files, count=None):
    """These slides of a chapter, whole and in order: [(text, metadata)]. count(file): its
    number of slides, or None. Without a chapter it only answers when there is one slide
    file (else it would be a guess). Two courses can both have a chapter 5: then both files' slides are given."""
    if chapter is None:
        files = files if len(files) == 1 else []
    else:
        files = [f for f in files if chapter_reference(f) == chapter]
    found = []
    for name in files:
        for n in numbers:
            with _db_lock:                       # 'page' for slides saved as PDF
                rows = _db.execute("SELECT pid, location, text FROM pieces WHERE source = ? "
                                   "AND location IN (?, ?)", (name, f"slide {n}", f"page {n}")).fetchall()
            rows.sort(key=lambda r: int(r[0].rsplit("|", 1)[1]))
            found.extend((doc, {"source": name, "location": loc}) for _, loc, doc in rows)
            total = count(name) if count and not rows else None
            if total and n > total:
                found.append((f"(This slide does not exist: the file has only {total} slides, fewer slides than {n}.)",
                              {"source": name, "location": f"slide {n}"}))
            elif total:
                found.append(("(This slide exists, but no text is stored for it: it is only a picture. Use the "
                              "attached picture; without one, say that you cannot see it.)",
                              {"source": name, "location": f"slide {n}"}))
            elif not rows:
                found.append(("(This file is in the materials, but no text is stored for this slide: "
                              "it is only a picture (use it if it is attached), or the file has fewer slides.)",
                              {"source": name, "location": f"slide {n}"}))
    return found


def search(text, groups):
    """Search several groups of files with one question.
    groups: [(label, file names, how many pieces)]. Returns [(label, text, metadata)].
    Keyword and meaning search together; keyword search alone when the meaning index
    cannot be used."""
    groups = [(label, list(files), n) for label, files, n in groups if files and n > 0]
    if not groups:
        return []
    embedding = None
    if _collection() is not None:
        try:
            embedding = _chroma["embedder"]([text])
        except Exception as e:
            print("  (meaning search failed, keyword search only:", str(e)[:120], ")")
    found = []
    for label, files, n in groups:
        try:
            meaning = [p for p in _meaning(embedding, files, 10) if not is_toc(p[3])]
        except Exception as e:
            print("  (meaning search failed, keyword search only:", str(e)[:120], ")")
            meaning = []
        keyword = [p for p in _keyword(text, files, 15)
                   if not is_toc(p[3]) and coverage(text, p[3]) >= 0.5][:10]
        found.extend((label, doc, {"source": src, "location": loc})
                     for _, src, loc, doc in _fuse([meaning, keyword], n))
    return found
