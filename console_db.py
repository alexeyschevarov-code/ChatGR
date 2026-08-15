"""
SQLite-хранилище консольного ChatGR 0.7.x.
Таблицы: profile, messages, achievements, sessions, meta.
JSON остаётся зеркалом/бэкапом; миграция — один раз при пустой БД.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    data TEXT NOT NULL,
    updated TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    datetime TEXT NOT NULL,
    user_text TEXT NOT NULL,
    bot_text TEXT NOT NULL,
    topic TEXT
);
CREATE TABLE IF NOT EXISTS achievements (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started TEXT NOT NULL,
    ended TEXT,
    messages INTEGER DEFAULT 0,
    version TEXT
);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def meta_get(conn: sqlite3.Connection, key: str, default: Optional[str] = None) -> Optional[str]:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def meta_set(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    conn.commit()


def save_profile_data(conn: sqlite3.Connection, profile: dict) -> None:
    payload = json.dumps(profile, ensure_ascii=False)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO profile(id, data, updated) VALUES(1, ?, ?) "
        "ON CONFLICT(id) DO UPDATE SET data = excluded.data, updated = excluded.updated",
        (payload, now),
    )
    # achievements mirror
    ach = profile.get("achievements") or []
    names = profile.get("_achievement_names") or {}
    for ach_id in ach:
        name = names.get(ach_id, ach_id)
        conn.execute(
            "INSERT INTO achievements(id, name) VALUES(?, ?) "
            "ON CONFLICT(id) DO UPDATE SET name = excluded.name",
            (ach_id, name),
        )
    conn.commit()


def load_profile_data(conn: sqlite3.Connection) -> Optional[dict]:
    row = conn.execute("SELECT data FROM profile WHERE id = 1").fetchone()
    if not row:
        return None
    try:
        data = json.loads(row["data"])
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def replace_messages(conn: sqlite3.Connection, history: list) -> None:
    conn.execute("DELETE FROM messages")
    for item in history:
        conn.execute(
            "INSERT INTO messages(datetime, user_text, bot_text, topic) VALUES(?,?,?,?)",
            (
                item.get("datetime") or "",
                item.get("user") or "",
                item.get("bot") or "",
                item.get("topic"),
            ),
        )
    conn.commit()


def load_messages(conn: sqlite3.Connection) -> list:
    rows = conn.execute(
        "SELECT datetime, user_text, bot_text, topic FROM messages ORDER BY id"
    ).fetchall()
    return [
        {
            "datetime": r["datetime"],
            "user": r["user_text"],
            "bot": r["bot_text"],
            "topic": r["topic"],
        }
        for r in rows
    ]


def start_session(conn: sqlite3.Connection, version: str) -> int:
    cur = conn.execute(
        "INSERT INTO sessions(started, messages, version) VALUES(?,?,?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 0, version),
    )
    conn.commit()
    return int(cur.lastrowid)


def end_session(conn: sqlite3.Connection, session_id: Optional[int], messages: int) -> None:
    if not session_id:
        return
    conn.execute(
        "UPDATE sessions SET ended = ?, messages = ? WHERE id = ?",
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), messages, session_id),
    )
    conn.commit()


def migrate_json_files(
    conn: sqlite3.Connection,
    profile_path: Path,
    history_path: Path,
    achievement_names: Optional[dict] = None,
) -> dict[str, Any]:
    """
    Если в SQLite ещё нет профиля — подтянуть из JSON.
    Возвращает {migrated: bool, profile: dict|None, history: list|None}.
    """
    result: dict[str, Any] = {"migrated": False, "profile": None, "history": None}
    if load_profile_data(conn) is not None:
        result["profile"] = load_profile_data(conn)
        result["history"] = load_messages(conn)
        return result

    profile = None
    if profile_path.exists():
        try:
            profile = json.loads(profile_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            profile = None

    history = []
    if history_path.exists():
        try:
            raw = json.loads(history_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                history = raw
            elif isinstance(raw, dict) and isinstance(raw.get("messages"), list):
                history = raw["messages"]
        except (OSError, json.JSONDecodeError):
            history = []

    if profile is not None:
        if achievement_names:
            profile = dict(profile)
            profile["_achievement_names"] = achievement_names
        save_profile_data(conn, profile)
        result["profile"] = profile
        result["migrated"] = True

    if history:
        replace_messages(conn, history)
        result["history"] = history
        result["migrated"] = True

    meta_set(conn, "migrated_at", datetime.now().isoformat(timespec="seconds"))
    meta_set(conn, "schema_version", "1.0.0")
    return result
