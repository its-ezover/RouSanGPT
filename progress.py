"""What the student knows: which topics were read or watched, which questions were right.
Kept in chats.db on this computer, never sent anywhere.

    note("nat", "wrong")      events: read, lesson, right, wrong
    status("nat")             "new", "seen", "know" or "again"
    review()                  the topics to look at now, the most urgent first

A right answer moves a topic one box up when its time has come, a wrong one sends it back to the
first box; a topic comes back after the days of its box (spaced repetition: just before it would
be forgotten). Ten right answers in one evening are not ten boxes.
"""
import sqlite3
import threading
import time
from contextlib import closing

from app_paths import CHATS_DB

DAYS = (0, 1, 3, 7, 16, 35)              # box -> days until the topic comes back
DAY = 86400
_lock = threading.Lock()


def _connect():
    conn = sqlite3.connect(CHATS_DB)
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS progress (topic TEXT PRIMARY KEY, read INTEGER DEFAULT 0, lesson INTEGER DEFAULT 0, "
                 "right INTEGER DEFAULT 0, wrong INTEGER DEFAULT 0, box INTEGER DEFAULT 0, due REAL DEFAULT 0, last REAL DEFAULT 0, "
                 "missed INTEGER DEFAULT 0)")
    return conn


def note(topic, event, now=None):
    """Remember one thing the student did with a topic."""
    if event not in ("read", "lesson", "right", "wrong"):
        raise ValueError(event)
    now = time.time() if now is None else now
    with _lock, closing(_connect()) as conn, conn:
        conn.execute("INSERT OR IGNORE INTO progress (topic) VALUES (?)", (topic,))
        conn.execute(f'UPDATE progress SET "{event}" = "{event}" + 1, last = ? WHERE topic = ?', (now, topic))
        if event == "right":
            row = conn.execute("SELECT box, due FROM progress WHERE topic = ?", (topic,)).fetchone()
            if not row["box"] or row["due"] <= now:
                box = min(len(DAYS) - 1, row["box"] + 1)
                conn.execute("UPDATE progress SET box = ?, due = ? WHERE topic = ?", (box, now + DAYS[box] * DAY, topic))
            conn.execute("UPDATE progress SET missed = 0 WHERE topic = ?", (topic,))
        elif event == "wrong":
            conn.execute("UPDATE progress SET box = 0, due = ?, missed = 1 WHERE topic = ?", (now, topic))


def everything():
    """{topic: its row}"""
    with _lock, closing(_connect()) as conn:
        return {r["topic"]: dict(r) for r in conn.execute("SELECT * FROM progress").fetchall()}


def status(topic, rows=None):
    row = (everything() if rows is None else rows).get(topic)
    if not row:
        return "new"
    if row["missed"]:
        return "again"
    return "know" if row["box"] >= 2 or row["right"] >= 2 else "seen"


def review(now=None, most=6):
    """Topics to look at again: the ones answered wrong, then the ones whose time has come."""
    now = time.time() if now is None else now
    rows = [r for r in everything().values() if r["missed"] or (r["right"] and r["due"] <= now)]
    rows.sort(key=lambda r: (not r["missed"], r["due"]))
    return [r["topic"] for r in rows][:most]


def forget():
    """Settings > Clear my progress."""
    with _lock, closing(_connect()) as conn, conn:
        conn.execute("DELETE FROM progress")
