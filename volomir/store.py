"""SQLite storage for images, metadata and tags."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import PurePosixPath

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS images (
    path TEXT PRIMARY KEY,          -- POSIX, relative to data/
    year TEXT, week TEXT, article_url TEXT,
    title TEXT, image_url TEXT, external_link TEXT, source_text TEXT,
    description TEXT, tags TEXT,    -- tags = JSON {category: [values]}
    model TEXT, tagged_at TEXT,
    status TEXT NOT NULL DEFAULT 'pending'   -- pending | tagged | error | edited
);
CREATE INDEX IF NOT EXISTS idx_status ON images(status);
CREATE INDEX IF NOT EXISTS idx_article ON images(article_url);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(images)")}
    for col in ("raw_response", "prompt_version"):
        if col not in cols:
            con.execute(f"ALTER TABLE images ADD COLUMN {col} TEXT")
    return con


@contextmanager
def db():
    con = connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def to_key(path: str) -> str:
    """'data\\2025\\Semana_01\\x.jpg' -> '2025/Semana_01/x.jpg'"""
    p = PurePosixPath(path.replace("\\", "/"))
    parts = p.parts[1:] if p.parts and p.parts[0] == "data" else p.parts
    return "/".join(parts)


def year_week(key: str) -> tuple[str, str]:
    parts = key.split("/")
    return (parts[0] if parts else "Unknown", parts[1] if len(parts) > 2 else "Unknown")


def upsert_meta(con, key: str, **fields):
    year, week = year_week(key)
    fields = {"year": year, "week": week, **fields}
    cols = ", ".join(fields)
    marks = ", ".join("?" for _ in fields)
    updates = ", ".join(f"{c}=excluded.{c}" for c in fields)
    con.execute(f"INSERT INTO images (path, {cols}) VALUES (?, {marks}) "
                f"ON CONFLICT(path) DO UPDATE SET {updates}", [key, *fields.values()])


def save_tags(con, key: str, tags: dict, model: str, status: str = "tagged",
              raw: str | None = None, prompt_version: str | None = None):
    """tags: validated dict; 'description' goes to its own column, subject/painter/brand stay in tags JSON."""
    tags = dict(tags)
    desc = tags.pop("description", "")
    con.execute("UPDATE images SET tags=?, description=?, model=?, tagged_at=?, status=?, "
                "raw_response=COALESCE(?, raw_response), prompt_version=COALESCE(?, prompt_version) WHERE path=?",
                (json.dumps(tags, ensure_ascii=False), desc, model,
                 datetime.now(timezone.utc).isoformat(timespec="seconds"), status, raw, prompt_version, key))


def mark_error(con, key: str, msg: str):
    con.execute("UPDATE images SET status='error', description=? WHERE path=? AND status IN ('pending','error')", (msg[:500], key))


def article_known(con, url: str) -> bool:
    return con.execute("SELECT 1 FROM images WHERE article_url=? LIMIT 1", (url,)).fetchone() is not None
