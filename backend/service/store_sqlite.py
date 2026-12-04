import json
import os
import sqlite3
from contextlib import contextmanager

from .store import Store

SCHEMA = "CREATE TABLE IF NOT EXISTS runs (session_id TEXT PRIMARY KEY, payload TEXT NOT NULL)"


class SqliteStore(Store):
    name = "sqlite"

    def __init__(self, path: str):
        self.path = path
        directory = os.path.dirname(os.path.abspath(path))
        os.makedirs(directory, exist_ok=True)
        with self._connect() as conn:
            conn.execute(SCHEMA)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.path)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def save(self, run_data: dict) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO runs (session_id, payload) VALUES (?, ?) "
                "ON CONFLICT(session_id) DO UPDATE SET payload=excluded.payload",
                (run_data["session_id"], json.dumps(run_data, ensure_ascii=False)),
            )

    def load(self, session_id: str):
        with self._connect() as conn:
            row = conn.execute("SELECT payload FROM runs WHERE session_id = ?", (session_id,)).fetchone()
        if not row:
            return None
        try:
            data = json.loads(row[0])
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    def sessions(self) -> list:
        with self._connect() as conn:
            rows = conn.execute("SELECT session_id FROM runs ORDER BY session_id").fetchall()
        return [row[0] for row in rows]
