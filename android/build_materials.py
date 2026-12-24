"""Pack the PC app's course materials into one small file for the phone.

The PC app keeps the materials in a Chroma database, and searches it with a model
that is too heavy for a phone. This script copies the same text pieces into a
plain SQLite file with a full-text (keyword) index. The phone searches it with
Python's built-in sqlite3: no extra packages, no model, works offline.

Run it on the PC:
    python build_materials.py                 # everything except the answer keys
    python build_materials.py --no-books      # no textbooks (slides, homework, study notes)
    python build_materials.py --only-notes    # nothing that others wrote: for an app that you give away
    python build_materials.py --no-notes      # leave out RouSanGPT's study notes
    python build_materials.py --db PATH       # a different data folder (or course_db folder)
    python build_materials.py --out ../course_materials.db   # for the PC installer

It writes course_materials.db into this folder, and collect.py packs it into the app. Run it again after adding materials on the PC.
It reads the PC app's materials file (course_materials.db in its data folder) or,
for an older PC app, its Chroma database (course_db).
"""
import argparse
import os
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "course_materials.db"

# Same rules as knowledge.py on the PC (copied, so this script needs nothing from the PC app)
ANSWER_KEY_WORDS = {"solution", "solutions", "answer", "answers"}
HOMEWORK_WORDS = {"hw", "homework", "homeworks", "assignment", "assignments",
                  "question", "questions"}


def classify(name):
    n = name.lower()
    words = set(re.split(r"[^a-z]+", n))
    if words & ANSWER_KEY_WORDS:
        return "answers"
    if n.endswith((".pptx", ".ppt")):
        return "slides"
    if words & HOMEWORK_WORDS:
        return "homework"
    if n.endswith(".pdf") and re.match(r"ch(apter)?[\s_-]*\d", n):
        return "slides"
    return "other"


def find_course_db():
    """The installed app's data first, then the repo's own: its materials file
    (course_materials.db), or an older app's Chroma folder (course_db)."""
    folders = []
    if os.environ.get("ROUSANGPT_DATA_DIR"):
        folders.append(Path(os.environ["ROUSANGPT_DATA_DIR"]).expanduser())
    folders += [Path.home() / ".local/share/RouSanGPT/data",
                Path(os.environ.get("LOCALAPPDATA", "~")).expanduser() / "RouSanGPT/data",
                HERE.parent]
    for f in folders:
        if (f / "course_materials.db").is_file() and f / "course_materials.db" != OUT:
            return f / "course_materials.db"
        if (f / "course_db" / "chroma.sqlite3").is_file():
            return f / "course_db"
    return None


NOTES = HERE.parent / "study_notes"     # RouSanGPT's own study notes (original, public)


def split_text(text, size=800, overlap=150):
    """The same cutting as the PC app (ingest_lib.split_text)."""
    pieces, start = [], 0
    while start < len(text):
        pieces.append(text[start:start + size])
        start += size - overlap
    return pieces


def read_notes(folder=NOTES):
    """(source, location, text) for every section of every study-notes file: each '## '
    section is cut into pieces, and every piece starts with its topic so a keyword
    search finds it by the section name too."""
    for path in sorted(folder.glob("*.md")):
        title, heading, lines = path.stem, "introduction", []
        sections = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                sections.append((heading, lines))
                heading, lines = line[3:].strip(), []
            elif not line.startswith("# "):
                lines.append(line)
        sections.append((heading, lines))
        for heading, body in sections:
            text = "\n".join(body).strip()
            if text:
                for piece in split_text(text):
                    yield path.name, heading, f"{title} - {heading}\n{piece}"


def read_pieces(course_db):
    """(source, location, text) for every piece. Reads the PC app's materials file, or
    Chroma's SQLite file, directly (read-only), so the PC app can stay open."""
    if course_db.is_file():                          # the PC app's materials file
        con = sqlite3.connect(f"file:{course_db}?mode=ro", uri=True)
        yield from con.execute("SELECT source, location, text FROM pieces ORDER BY id")
        con.close()
        return
    con = sqlite3.connect(f"file:{course_db / 'chroma.sqlite3'}?mode=ro", uri=True)
    rows = {}
    for emb_id, key, value in con.execute(
            "SELECT id, key, string_value FROM embedding_metadata "
            "WHERE key IN ('chroma:document', 'source', 'location')"):
        rows.setdefault(emb_id, {})[key] = value
    con.close()
    for r in rows.values():
        if r.get("chroma:document", "").strip() and r.get("source"):
            yield r["source"], r.get("location", ""), r["chroma:document"]


def main():
    global OUT
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--db", type=Path, help="a data folder, course_materials.db or course_db folder "
                                                 "(default: found by itself)")
    parser.add_argument("--out", type=Path, default=OUT, help="where to write (default: course_materials.db in this folder)")
    parser.add_argument("--no-notes", action="store_true", help="leave out the study notes")
    parser.add_argument("--no-books", action="store_true",
                        help="leave out the textbooks and other big files (keep slides and homework)")
    parser.add_argument("--only-notes", action="store_true",
                        help="only RouSanGPT's own study notes: no slides, homework or books, so the app is free of other people's copyright")
    args = parser.parse_args()

    OUT = args.out.resolve()
    course_db = args.db or find_course_db()
    if course_db is not None and course_db.is_dir() and (course_db / "course_materials.db").is_file():
        course_db = course_db / "course_materials.db"
    if args.only_notes:
        course_db = None
    elif course_db is None or not (course_db.is_file() or (course_db / "chroma.sqlite3").is_file()):
        sys.exit("Could not find the course materials (course_materials.db or course_db). "
                 "Add materials in the PC app first, or pass --db PATH.")
    print("Reading", course_db or NOTES)

    skip = {"answers"} | ({"other"} if args.no_books else set())
    kept, counts = [], {}
    for source, location, text in read_pieces(course_db) if course_db else ():
        group = classify(source)
        if group in skip or source.endswith(".md"):   # (notes are packed fresh below)
            continue
        kept.append((source, location, group, text))
        counts[source] = counts.get(source, 0) + 1
    if not args.no_notes:                             # our own notes: always allowed
        for source, location, text in read_notes():
            kept.append((source, location, "other", text))
            counts[source] = counts.get(source, 0) + 1
    if not kept:
        sys.exit("No materials to pack (the database is empty).")

    tmp = OUT.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript("""
        CREATE TABLE pieces (id INTEGER PRIMARY KEY, source TEXT, location TEXT,
                             grp TEXT, text TEXT);
        CREATE TABLE info (key TEXT PRIMARY KEY, value TEXT);
    """)
    con.executemany("INSERT INTO pieces (source, location, grp, text) VALUES (?, ?, ?, ?)",
                    sorted(kept))
    try:
        # the keyword index; the phone falls back to its own search if it lacks FTS5
        con.execute("CREATE VIRTUAL TABLE pieces_fts USING fts5(text, content='pieces', "
                    "content_rowid='id', tokenize='unicode61 remove_diacritics 2')")
        con.execute("INSERT INTO pieces_fts (rowid, text) SELECT id, text FROM pieces")
        con.execute("INSERT INTO pieces_fts (pieces_fts) VALUES ('optimize')")
    except sqlite3.OperationalError as e:
        print("  (no FTS5 on this PC, the phone will build its own index:", e, ")")
    con.execute("INSERT INTO info VALUES ('pieces', ?)", (str(len(kept)),))
    con.commit()
    con.execute("VACUUM")
    con.close()
    tmp.replace(OUT)

    for name in sorted(counts):
        print(f"  {counts[name]:5}  [{classify(name)}]  {name}")
    print(f"\n{len(kept)} pieces from {len(counts)} files -> {OUT} "
          f"({OUT.stat().st_size / 1e6:.1f} MB)")
    names = {"answers": "answer keys", "other": "textbooks and other files"}
    if skip:
        print("Left out:", ", ".join(names[g] for g in sorted(skip)))


if __name__ == "__main__":
    main()
