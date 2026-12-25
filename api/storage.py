"""Models and table contents in one SQLite file. The browser decides what is inside both."""
import sqlite3
from contextlib import closing
from pathlib import Path

KINDS = ("models", "tables")


class Storage:
    def __init__(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.file = folder / "studio.sqlite3"
        with closing(self._open()) as db, db:
            db.execute("PRAGMA journal_mode = WAL")
            for kind in KINDS:
                db.execute(f"CREATE TABLE IF NOT EXISTS {kind} (id TEXT PRIMARY KEY, body BLOB NOT NULL, updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")

    def _open(self):
        return sqlite3.connect(self.file, timeout=10)

    def _run(self, kind, sql, values=()):
        assert kind in KINDS
        with closing(self._open()) as db, db:
            return db.execute(sql.format(kind), values).fetchall()

    def keys(self, kind):
        return [r[0] for r in self._run(kind, "SELECT id FROM {} ORDER BY id")]

    def all(self, kind):
        return [r[0] for r in self._run(kind, "SELECT body FROM {} ORDER BY id")]

    def get(self, kind, key):
        rows = self._run(kind, "SELECT body FROM {} WHERE id = ?", (key,))
        return rows[0][0] if rows else None

    def put(self, kind, key, body):
        self._run(kind, "INSERT INTO {} (id, body) VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET body = excluded.body, updated = CURRENT_TIMESTAMP", (key, body))

    def drop(self, kind, key):
        self._run(kind, "DELETE FROM {} WHERE id = ?", (key,))
