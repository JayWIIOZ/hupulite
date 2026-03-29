from __future__ import annotations

import sqlite3
import threading

from api.settings import DATA_DIR, DB_PATH

_lock = threading.Lock()


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def connect() -> sqlite3.Connection:
    ensure_data_dir()
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    if table not in ("news_detail", "score_game"):
        raise ValueError("invalid table for migration")
    cur = conn.execute(f"PRAGMA table_info({table})")
    return {row[1] for row in cur.fetchall()}


def _migrate(conn: sqlite3.Connection) -> None:
    cols = _table_columns(conn, "news_detail")
    if "replies_json" not in cols:
        conn.execute("ALTER TABLE news_detail ADD COLUMN replies_json TEXT")

    sg = _table_columns(conn, "score_game")
    for col, decl in (
        ("team_1_logo", "TEXT"),
        ("team_2_logo", "TEXT"),
        ("team_1_slug", "TEXT"),
        ("team_2_slug", "TEXT"),
        ("live_period", "TEXT"),
        ("live_clock", "TEXT"),
    ):
        if col not in sg:
            conn.execute(f"ALTER TABLE score_game ADD COLUMN {col} {decl}")


def init_schema() -> None:
    with _lock:
        conn = connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS news_list_item (
                  tid TEXT PRIMARY KEY,
                  sort_order INTEGER NOT NULL,
                  title TEXT NOT NULL,
                  time_display TEXT,
                  author_display TEXT,
                  replies INTEGER NOT NULL DEFAULT 0,
                  views INTEGER,
                  source_url TEXT,
                  voice_list_url TEXT,
                  source_list_url TEXT,
                  list_fetched_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS news_detail (
                  tid TEXT PRIMARY KEY,
                  title TEXT,
                  author_json TEXT,
                  content_html TEXT,
                  published_display TEXT,
                  replies INTEGER,
                  hits INTEGER,
                  images_json TEXT,
                  replies_json TEXT,
                  detail_fetched_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS score_game (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  game_date TEXT NOT NULL,
                  game_id TEXT,
                  team_1 TEXT,
                  team_2 TEXT,
                  team_1_logo TEXT,
                  team_2_logo TEXT,
                  team_1_slug TEXT,
                  team_2_slug TEXT,
                  score_1 INTEGER,
                  score_2 INTEGER,
                  status TEXT,
                  live_period TEXT,
                  live_clock TEXT,
                  batch_fetched_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_score_game_date
                  ON score_game (game_date);

                CREATE TABLE IF NOT EXISTS cache_meta (
                  key TEXT PRIMARY KEY,
                  value TEXT,
                  updated_at TEXT NOT NULL
                );
                """
            )
            _migrate(conn)
            conn.commit()
        finally:
            conn.close()


def with_db(fn, *args, **kwargs):
    """Run ``fn(conn, *args, **kwargs)`` with a single connection and lock."""
    with _lock:
        conn = connect()
        try:
            return fn(conn, *args, **kwargs)
        finally:
            conn.close()
