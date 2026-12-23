"""Local SQLite storage for fictional demonstration call results."""
import sqlite3
from contextlib import closing


class TestResults:
    def __init__(self, path):
        self.path = path

    def save(self, call_id, example, result):
        with closing(sqlite3.connect(self.path, timeout=.5)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS demo_calls (
                call_id TEXT PRIMARY KEY, example TEXT NOT NULL, result TEXT NOT NULL,
                recorded_at TEXT DEFAULT CURRENT_TIMESTAMP
            )""")
            db.execute("INSERT OR IGNORE INTO demo_calls(call_id, example, result) VALUES (?, ?, ?)",
                       (call_id, example, result))
