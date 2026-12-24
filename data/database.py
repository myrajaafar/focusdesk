"""SQLite persistence for FocusDesk.

Connections are opened and closed per operation so the Windows file lock
is always released before the next write.
"""

import os
import sqlite3
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(__file__), "focusdesk.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    noise REAL, lux REAL, presence INTEGER,
    session_min REAL, next_block_min REAL,
    mode TEXT, dnd INTEGER, lamp TEXT, source TEXT
);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    message TEXT NOT NULL,
    critical INTEGER NOT NULL DEFAULT 0,
    dismissed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS overrides (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    kind TEXT NOT NULL,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS thresholds (
    kind TEXT PRIMARY KEY,
    value REAL NOT NULL,
    updated TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    kind TEXT NOT NULL,
    detail TEXT
);
"""


def connect(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path=DB_PATH):
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)


def _now():
    return datetime.now().isoformat(timespec="seconds")


def add_history(ctx, decision, db_path=DB_PATH):
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO history (ts, noise, lux, presence, session_min,"
            " next_block_min, mode, dnd, lamp, source) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (_now(), ctx.get("noise"), ctx.get("lux"), ctx.get("presence"),
             ctx.get("session_min"), ctx.get("next_block_min"),
             decision["mode"], int(decision["dnd"]), decision["lamp"],
             ctx.get("source", "internal")),
        )


def add_alert(message, critical, db_path=DB_PATH):
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO alerts (ts, message, critical) VALUES (?,?,?)",
            (_now(), message, int(critical)),
        )


def add_override(kind, value, db_path=DB_PATH):
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO overrides (ts, kind, value) VALUES (?,?,?)",
            (_now(), kind, str(value)),
        )


def log_event(kind, detail="", db_path=DB_PATH):
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO events (ts, kind, detail) VALUES (?,?,?)",
            (_now(), kind, detail),
        )


def get_threshold(kind, default, db_path=DB_PATH):
    with connect(db_path) as conn:
        row = conn.execute("SELECT value FROM thresholds WHERE kind=?", (kind,)).fetchone()
    return float(row["value"]) if row else float(default)


def set_threshold(kind, value, db_path=DB_PATH):
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO thresholds (kind, value, updated) VALUES (?,?,?) "
            "ON CONFLICT(kind) DO UPDATE SET value=excluded.value, updated=excluded.updated",
            (kind, float(value), _now()),
        )


def reset_thresholds(db_path=DB_PATH):
    with connect(db_path) as conn:
        conn.execute("DELETE FROM thresholds")


def recent_history(minutes=30, db_path=DB_PATH):
    cutoff = (datetime.now() - timedelta(minutes=minutes)).isoformat(timespec="seconds")
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM history WHERE ts >= ? ORDER BY ts", (cutoff,)).fetchall()
    return [dict(r) for r in rows]


def recent_alerts(limit=50, db_path=DB_PATH):
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def recent_overrides(limit=50, db_path=DB_PATH):
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM overrides ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def threshold_history(kind, db_path=DB_PATH):
    with connect(db_path) as conn:
        rows = conn.execute(
            "SELECT ts, detail FROM events WHERE kind=? ORDER BY id", (f"threshold:{kind}",)).fetchall()
    return [(r["ts"], float(r["detail"])) for r in rows]
