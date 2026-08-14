"""
The ONLY module in EdgeDash that may import sqlite3.

All database reads and writes go through this interface.
Swapping the backend (e.g. to Postgres) requires changes to this file only.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone
from typing import Any

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

_DDL_LISTINGS = """
CREATE TABLE IF NOT EXISTS listings (
    id          TEXT PRIMARY KEY,
    title       TEXT,
    company     TEXT,
    location    TEXT,
    url         TEXT,
    description TEXT,
    source      TEXT,
    posted_at   TEXT,
    fetched_at  TEXT,
    fit_score   INTEGER,
    fit_reason  TEXT
)
"""

_DDL_SKILL_GAPS = """
CREATE TABLE IF NOT EXISTS skill_gaps (
    skill     TEXT PRIMARY KEY,
    frequency INTEGER,
    last_seen TEXT
)
"""

_DDL_CYCLE_LOG = """
CREATE TABLE IF NOT EXISTS cycle_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    agent           TEXT,
    started_at      TEXT,
    finished_at     TEXT,
    records_touched INTEGER,
    status          TEXT,
    notes           TEXT
)
"""


# ---------------------------------------------------------------------------
# Connection helper
# ---------------------------------------------------------------------------

def _connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def init_db(path: str) -> None:
    """Create all tables if they do not already exist."""
    with _connect(path) as conn:
        conn.execute(_DDL_LISTINGS)
        conn.execute(_DDL_SKILL_GAPS)
        conn.execute(_DDL_CYCLE_LOG)


def make_listing_id(source: str, url: str) -> str:
    """Return a stable SHA-256 hex digest used as the listing primary key."""
    payload = f"{source}::{url}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def upsert_listings(path: str, rows: list[dict[str, Any]]) -> int:
    """
    Insert listings that do not already exist (dedup by primary key).

    Returns the count of genuinely new rows inserted.
    Each row dict must contain at minimum: source, url, title, company,
    location, description, posted_at.  fetched_at is set automatically.
    """
    if not rows:
        return 0

    fetched_at = _utc_now()
    inserted = 0

    with _connect(path) as conn:
        for row in rows:
            listing_id = make_listing_id(row["source"], row["url"])
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO listings
                    (id, title, company, location, url, description,
                     source, posted_at, fetched_at, fit_score, fit_reason)
                VALUES
                    (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)
                """,
                (
                    listing_id,
                    row.get("title"),
                    row.get("company"),
                    row.get("location"),
                    row.get("url"),
                    row.get("description"),
                    row.get("source"),
                    row.get("posted_at"),
                    fetched_at,
                ),
            )
            inserted += cursor.rowcount

    return inserted


def count_unscored(path: str) -> int:
    """Return the number of listings that have not yet been scored."""
    with _connect(path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM listings WHERE fit_score IS NULL"
        ).fetchone()
    return int(row[0])


def last_fetch_time(path: str) -> str | None:
    """Return the most recent fetched_at timestamp, or None if no listings exist."""
    with _connect(path) as conn:
        row = conn.execute(
            "SELECT MAX(fetched_at) FROM listings"
        ).fetchone()
    return row[0] if row else None


def log_cycle(
    path: str,
    agent: str,
    started_at: str,
    finished_at: str,
    records_touched: int,
    status: str,
    notes: str = "",
) -> None:
    """Write one row to cycle_log recording the outcome of an agent run."""
    with _connect(path) as conn:
        conn.execute(
            """
            INSERT INTO cycle_log
                (agent, started_at, finished_at, records_touched, status, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (agent, started_at, finished_at, records_touched, status, notes),
        )


def get_listings(
    path: str,
    limit: int = 100,
    min_score: int | None = None,
) -> list[dict[str, Any]]:
    """
    Return listings ordered by fit_score descending.

    Filters to fit_score >= min_score when provided; otherwise returns all
    scored listings first, then unscored.
    """
    with _connect(path) as conn:
        if min_score is not None:
            rows = conn.execute(
                """
                SELECT * FROM listings
                WHERE fit_score >= ?
                ORDER BY fit_score DESC
                LIMIT ?
                """,
                (min_score, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM listings
                ORDER BY fit_score DESC NULLS LAST
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _utc_now() -> str:
    return datetime.now(tz=timezone.utc).isoformat()
