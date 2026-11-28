"""Searching the course materials on the phone.

The materials come packed in course_materials.db (made on the PC by
build_materials.py). The search is by keywords (BM25, the classic search-engine
score), done by SQLite's FTS5. If this phone's SQLite has no FTS5, a small search
written in Python is used instead (it reads the pieces once, a few seconds).
"""
import math
import re
import sqlite3
import threading
from collections import Counter, defaultdict
from pathlib import Path

DB_FILE = Path(__file__).resolve().parent / "course_materials.db"

# How many pieces to take from each group, like the PC app (agent.find_material)
GROUPS = [("LECTURE SLIDES", "slides", 3), ("HOMEWORK QUESTIONS", "homework", 2),
          ("BOOK/OTHER", "other", 3)]

# Common words that would match everything
STOP = set("""a an and are as at be but by can do does for from how i in into is it
its me my of on or so tell than that the their them then there these this to
was we what when where which who why will with you your please explain give show
about between difference""".split())

_lock = threading.Lock()
_con = None
_fts = False
_fallback = None          # the Python index, only when FTS5 is missing


def available():
    return DB_FILE.is_file()


def _open():
    global _con, _fts
    if _con is None:
        _con = sqlite3.connect(f"file:{DB_FILE}?mode=ro", uri=True, check_same_thread=False)
        try:
            _con.execute("SELECT rowid FROM pieces_fts WHERE pieces_fts MATCH 'tcp' LIMIT 1")
            _fts = True
        except sqlite3.Error:
            _fts = False
    return _con


def words(text):
    return [w for w in re.findall(r"\w+", text.lower()) if w not in STOP and len(w) > 1]


def count():
    if not available():
        return 0
    with _lock:
        return _open().execute("SELECT COUNT(*) FROM pieces").fetchone()[0]


def files():
    """{group: [file names]} of what the phone has."""
    if not available():
        return {}
    with _lock:
        rows = _open().execute("SELECT DISTINCT grp, source FROM pieces ORDER BY source").fetchall()
    out = defaultdict(list)
    for grp, source in rows:
        out[grp].append(source)
    return dict(out)


def summary():
    """What this copy holds, in words: 'slides, homework and study notes'."""
    names = [s.lower() for files_ in files().values() for s in files_]
    parts = []
    if files().get("slides"):
        parts.append("slides")
    if files().get("homework"):
        parts.append("homework")
    if any(n.endswith(".md") for n in names):
        parts.append("study notes")
    if any(not n.endswith(".md") for n in files().get("other", [])):
        parts.append("books")
    return ", ".join(parts[:-1]) + (" and " if len(parts) > 1 else "") + parts[-1] if parts else "notes"


# ---------- the Python search, for phones without FTS5 ----------

class _PyIndex:
    def __init__(self, con):
        self.postings = defaultdict(list)       # word -> [(piece id, count)]
        self.length, self.group = {}, {}
        for pid, grp, text in con.execute("SELECT id, grp, text FROM pieces"):
            c = Counter(words(text))
            self.length[pid], self.group[pid] = sum(c.values()), grp
            for w, n in c.items():
                self.postings[w].append((pid, n))
        self.avg = sum(self.length.values()) / max(len(self.length), 1)

    def search(self, query, grp, n, k1=1.2, b=0.75):
        total = len(self.length)
        scores = defaultdict(float)
        for w in set(words(query)):
            plist = self.postings.get(w, [])
            if not plist:
                continue
            idf = math.log(1 + (total - len(plist) + 0.5) / (len(plist) + 0.5))
            for pid, tf in plist:
                if self.group[pid] == grp:
                    norm = tf + k1 * (1 - b + b * self.length[pid] / self.avg)
                    scores[pid] += idf * tf * (k1 + 1) / norm
        return sorted(scores, key=scores.get, reverse=True)[:n]


def warm_up():
    """Open the file now (and build the Python index if needed), so the first
    question is fast. Safe to call from a background thread."""
    global _fallback
    if not available():
        return
    with _lock:
        con = _open()
        if not _fts and _fallback is None:
            _fallback = _PyIndex(con)


# ---------- searching ----------

def _fts_query(text):
    # each word quoted (so words like AND/NEAR are not commands), joined by OR;
    # BM25 then ranks pieces that have more (and rarer) of the words first
    return " OR ".join(f'"{w}"' for w in dict.fromkeys(words(text)))


def search(text, groups=GROUPS):
    """[(label, source, location, text)]: the best pieces from each group."""
    if not available() or not words(text):
        return []
    warm_up()
    found = []
    with _lock:
        con = _open()
        for label, grp, n in groups:
            if _fts:
                rows = con.execute(
                    "SELECT p.source, p.location, p.text FROM pieces_fts "
                    "JOIN pieces p ON p.id = pieces_fts.rowid "
                    "WHERE pieces_fts MATCH ? AND p.grp = ? "
                    "ORDER BY bm25(pieces_fts) LIMIT ?", (_fts_query(text), grp, n)).fetchall()
            else:
                ids = _fallback.search(text, grp, n)
                rows = [con.execute("SELECT source, location, text FROM pieces WHERE id = ?",
                                    (i,)).fetchone() for i in ids]
            found.extend((label, s, loc, t) for s, loc, t in rows)
    return found


def as_context(found):
    """The excerpts as text for Gemini, the same layout as the PC app."""
    return "\n\n".join(f"[{label}: {source} - {location}]\n{text}"
                       for label, source, location, text in found)


def search_course_materials(query: str) -> dict:
    """Search the course materials (lecture slides, homework questions, study notes)
    by keywords. Use it when the excerpts you were given do not fit the question,
    or when the student wrote in Arabic: the materials are in English, so search
    with English technical keywords (for example 'TCP three-way handshake SYN ACK').
    Returns the best matching excerpts with their file and page or slide."""
    found = search(query)
    if not found:
        return {"excerpts": [], "note": "Nothing matched. Try other English keywords, "
                                        "or answer from general knowledge and say so."}
    return {"excerpts": [{"kind": label, "file": s, "where": loc, "text": t}
                         for label, s, loc, t in found]}
