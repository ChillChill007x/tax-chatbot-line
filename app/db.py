"""SQLite connection + schema (built-in sqlite3 — no extra ORM dependency needed for this scope)."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import DATABASE_URL

_SQLITE_PREFIX = "sqlite:///"


def _resolve_sqlite_path(database_url: str) -> str:
    if not database_url.startswith(_SQLITE_PREFIX):
        raise ValueError(f"Unsupported DATABASE_URL (must start with '{_SQLITE_PREFIX}'): {database_url}")
    return database_url[len(_SQLITE_PREFIX):]


DB_PATH = _resolve_sqlite_path(DATABASE_URL)

SCHEMA = """
CREATE TABLE IF NOT EXISTS message_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    received_at DATETIME NOT NULL,
    replied_at DATETIME,
    response_time_ms INTEGER,
    intent TEXT,
    success BOOLEAN DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_message_log_received_at ON message_log(received_at);
"""


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH)
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    if DB_PATH not in (":memory:", ""):
        Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        conn.commit()
