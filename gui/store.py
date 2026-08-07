"""SQLite persistence for Ace Studio: threads and messages, grouped + searchable."""

import os
import sqlite3
import time

from . import config


def _conn():
    os.makedirs(config.DATA_DIR, exist_ok=True)
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS threads (
            id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
            workdir TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, thread_id INTEGER NOT NULL,
            role TEXT NOT NULL, text TEXT NOT NULL, created REAL NOT NULL)""")


def create_thread(title, workdir):
    now = time.time()
    with _conn() as c:
        cur = c.execute("INSERT INTO threads (title, workdir, created, updated) "
                        "VALUES (?,?,?,?)", (title, workdir, now, now))
        return cur.lastrowid


def add_message(thread_id, role, text):
    now = time.time()
    with _conn() as c:
        c.execute("INSERT INTO messages (thread_id, role, text, created) VALUES (?,?,?,?)",
                  (thread_id, role, text, now))
        c.execute("UPDATE threads SET updated=? WHERE id=?", (now, thread_id))


def get_messages(thread_id):
    with _conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT role, text FROM messages WHERE thread_id=? ORDER BY id", (thread_id,))]


def recent_threads(limit=1):
    """The most-recently-updated threads (for the empty-state 'Continue' row)."""
    with _conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM threads ORDER BY updated DESC LIMIT ?", (limit,))]


def list_threads_grouped(query=""):
    """Return {workdir: [threads]} newest-first; a query matches titles OR message text."""
    with _conn() as c:
        if query:
            like = f"%{query}%"
            rows = c.execute(
                """SELECT DISTINCT t.* FROM threads t LEFT JOIN messages m ON m.thread_id=t.id
                   WHERE t.title LIKE ? OR m.text LIKE ? ORDER BY t.updated DESC""",
                (like, like)).fetchall()
        else:
            rows = c.execute("SELECT * FROM threads ORDER BY updated DESC").fetchall()
    grouped = {}
    for r in rows:
        grouped.setdefault(r["workdir"], []).append(dict(r))
    return grouped
