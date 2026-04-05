"""
Storage layer: JSONL files + SQLite index.
- JSONL: One file per day for raw storage and archival
- SQLite: Indexed for queries by date, urgency, impact vector
"""

from __future__ import annotations

import json
from loguru import logger
import sqlite3
from datetime import date, datetime
from pathlib import Path

from src.config import DB_PATH, JSONL_DIR
from src.schemas import IntelligenceBrief


def _ensure_db():
    """Create the SQLite database and tables if they don't exist."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS briefs (
            extraction_id TEXT PRIMARY KEY,
            extraction_date TEXT NOT NULL,
            headline TEXT NOT NULL,
            urgency_score INTEGER NOT NULL,
            impact_vector TEXT NOT NULL,
            affected_sectors TEXT,
            strategic_synthesis TEXT,
            verified_source_url TEXT,
            source_name TEXT,
            source_type TEXT,
            tags TEXT,
            full_json TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_date ON briefs(extraction_date)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_urgency ON briefs(urgency_score DESC)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_impact ON briefs(impact_vector)
    """)
    conn.commit()
    conn.close()


def store_briefs(briefs: list[IntelligenceBrief]) -> int:
    """
    Store a list of IntelligenceBrief objects.
    Writes to both JSONL (append) and SQLite (upsert).
    Returns the number of new items stored.
    """
    if not briefs:
        return 0

    _ensure_db()

    today = date.today().isoformat()
    jsonl_path = JSONL_DIR / f"{today}.jsonl"

    stored = 0
    conn = sqlite3.connect(str(DB_PATH))

    for brief in briefs:
        full_json = brief.model_dump_json()

        # ── JSONL ──
        with open(jsonl_path, "a", encoding="utf-8") as f:
            f.write(full_json + "\n")

        # ── SQLite ──
        try:
            conn.execute(
                """
                INSERT OR IGNORE INTO briefs
                (extraction_id, extraction_date, headline, urgency_score,
                 impact_vector, affected_sectors, strategic_synthesis,
                 verified_source_url, source_name, source_type, tags, full_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    brief.extraction_id,
                    today,
                    brief.headline,
                    brief.urgency_score,
                    brief.impact_analysis.impact_vector.value,
                    json.dumps(brief.impact_analysis.affected_sectors),
                    brief.strategic_synthesis,
                    brief.verified_source_url,
                    brief.source_metadata.source_name,
                    brief.source_metadata.source_type.value,
                    json.dumps(brief.tags),
                    full_json,
                ),
            )
            stored += 1
        except sqlite3.IntegrityError:
            pass  # Duplicate extraction_id

    conn.commit()
    conn.close()

    logger.info(f"Stored {stored} briefs (JSONL: {jsonl_path}, SQLite: {DB_PATH})")
    return stored


def get_todays_briefs(
    min_urgency: int = 1,
    impact_vector: str | None = None,
    sector_filter: list[str] | None = None,
) -> list[IntelligenceBrief]:
    """
    Retrieve today's briefs from SQLite, with optional filters.
    Returns IntelligenceBrief objects sorted by urgency (highest first).
    """
    _ensure_db()
    today = date.today().isoformat()
    conn = sqlite3.connect(str(DB_PATH))

    query = "SELECT full_json FROM briefs WHERE extraction_date = ? AND urgency_score >= ?"
    params: list = [today, min_urgency]

    if impact_vector:
        query += " AND impact_vector = ?"
        params.append(impact_vector)

    query += " ORDER BY urgency_score DESC"

    rows = conn.execute(query, params).fetchall()
    conn.close()

    briefs = []
    for (full_json,) in rows:
        try:
            brief = IntelligenceBrief.model_validate_json(full_json)

            # Apply sector filter if specified
            if sector_filter and "all" not in sector_filter:
                brief_sectors = {
                    s.lower() for s in brief.impact_analysis.affected_sectors
                }
                filter_sectors = {s.lower() for s in sector_filter}
                if not brief_sectors & filter_sectors:
                    continue

            briefs.append(brief)
        except Exception as e:
            logger.warning(f"Failed to deserialize brief: {e}")

    return briefs


def get_briefs_by_date(
    target_date: str,
    min_urgency: int = 1,
) -> list[IntelligenceBrief]:
    """Retrieve briefs for a specific date."""
    _ensure_db()
    conn = sqlite3.connect(str(DB_PATH))

    rows = conn.execute(
        "SELECT full_json FROM briefs WHERE extraction_date = ? AND urgency_score >= ? ORDER BY urgency_score DESC",
        (target_date, min_urgency),
    ).fetchall()
    conn.close()

    briefs = []
    for (full_json,) in rows:
        try:
            briefs.append(IntelligenceBrief.model_validate_json(full_json))
        except Exception:
            pass

    return briefs


def get_stats() -> dict:
    """Get summary statistics from the database."""
    _ensure_db()
    conn = sqlite3.connect(str(DB_PATH))

    total = conn.execute("SELECT COUNT(*) FROM briefs").fetchone()[0]
    today = date.today().isoformat()
    today_count = conn.execute(
        "SELECT COUNT(*) FROM briefs WHERE extraction_date = ?", (today,)
    ).fetchone()[0]

    urgency_dist = conn.execute(
        "SELECT urgency_score, COUNT(*) FROM briefs WHERE extraction_date = ? GROUP BY urgency_score ORDER BY urgency_score DESC",
        (today,),
    ).fetchall()

    conn.close()

    return {
        "total_all_time": total,
        "total_today": today_count,
        "urgency_distribution": {str(score): count for score, count in urgency_dist},
    }
