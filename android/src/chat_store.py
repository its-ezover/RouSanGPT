"""The chat history on the phone (the PC version is history_store.py).

Every chat is one row in a small SQLite file in the app's own storage folder:
its title (the first question), what is shown on screen, and the conversation in
Gemini's format, so an old chat can be continued.
"""
import json
import os
import sqlite3
import threading
import time
from datetime import date, datetime
from pathlib import Path

KEEP_SHOWN = 200          # messages kept on screen per chat
KEEP_CONTENTS = 80        # conversation entries kept per chat (Gemini sees the last 40)


def _data_dir():
    # Flet gives every app its own writable folder (on Android, inside the app's data)
    folder = os.environ.get("FLET_APP_STORAGE_DATA") or str(Path.home() / ".rousangpt")
    Path(folder).mkdir(parents=True, exist_ok=True)
    return Path(folder)


class ChatStore:
    def __init__(self, path=None):
        self.path = Path(path) if path else _data_dir() / "chats.db"
        self._lock = threading.Lock()
        self._con = sqlite3.connect(self.path, check_same_thread=False)
        self._con.execute("""CREATE TABLE IF NOT EXISTS chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, updated REAL,
            model_index INTEGER DEFAULT 0, shown TEXT, contents TEXT)""")
        # (version 1.6.7 had no quiz column: add it to its file)
        if "quiz" not in [c[1] for c in self._con.execute("PRAGMA table_info(chats)")]:
            self._con.execute("ALTER TABLE chats ADD COLUMN quiz TEXT")
        self._con.commit()

    def list(self):
        """[{id, title, updated}], newest first."""
        with self._lock:
            rows = self._con.execute(
                "SELECT id, title, updated FROM chats ORDER BY updated DESC").fetchall()
        return [{"id": i, "title": t, "updated": u} for i, t, u in rows]

    def load(self, chat_id):
        with self._lock:
            row = self._con.execute("SELECT title, model_index, shown, contents, quiz FROM chats "
                                    "WHERE id = ?", (chat_id,)).fetchone()
        if row is None:
            return None
        return {"id": chat_id, "title": row[0], "model_index": row[1] or 0,
                "shown": json.loads(row[2] or "[]"), "contents": json.loads(row[3] or "[]"),
                "quiz": json.loads(row[4] or "{}")}

    def save(self, chat_id, title, shown, contents, model_index=0, quiz=None):
        """Saves a chat and returns its id (a new id when chat_id is None). quiz: its quiz
        (questions, answers and score), kept so that it can go on after a restart."""
        values = (title, time.time(), model_index, json.dumps(shown[-KEEP_SHOWN:]),
                  json.dumps(contents[-KEEP_CONTENTS:]),
                  json.dumps({k: (quiz or {}).get(k) for k in ("questions", "answered")} if quiz else {}))
        with self._lock:
            if chat_id is None:
                cur = self._con.execute("INSERT INTO chats (title, updated, model_index, "
                                        "shown, contents, quiz) VALUES (?, ?, ?, ?, ?, ?)", values)
                chat_id = cur.lastrowid
            else:
                self._con.execute("UPDATE chats SET title = ?, updated = ?, model_index = ?, "
                                  "shown = ?, contents = ?, quiz = ? WHERE id = ?", values + (chat_id,))
            self._con.commit()
        return chat_id

    def rename(self, chat_id, title):
        with self._lock:
            self._con.execute("UPDATE chats SET title = ? WHERE id = ?", (title, chat_id))
            self._con.commit()

    def delete(self, chat_id):
        with self._lock:
            self._con.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
            self._con.commit()

    def delete_all(self):
        with self._lock:
            self._con.execute("DELETE FROM chats")
            self._con.commit()


def make_title(question, size=40):
    """A chat's title: its first question, shortened."""
    text = " ".join(question.split())
    return text if len(text) <= size else text[:size - 1].rstrip() + "…"


def when(timestamp):
    """'Today 14:05', 'Yesterday', '3 Nov' or '3 Nov 2025' for the chat list."""
    t = datetime.fromtimestamp(timestamp)
    days = (date.today() - t.date()).days
    if days <= 0:
        return f"Today {t:%H:%M}"
    if days == 1:
        return "Yesterday"
    return f"{t.day} {t:%b}" + ("" if t.year == date.today().year else f" {t.year}")
