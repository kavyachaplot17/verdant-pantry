"""Centralized SQLite tool-execution observability logging for Verdant Pantry."""

from contextlib import closing
import sqlite3
from typing import Any, Optional

import src.setup_db as setup_db


def log_tool_execution(
    session_id: Optional[str],
    tool_name: str,
    execution_time_ms: float,
    status: str,
) -> None:
    """Persist a single tool execution timing and status record without sensitive payloads."""
    try:
        with closing(sqlite3.connect(setup_db.DB_PATH, timeout=5.0)) as conn:
            with conn:
                conn.execute(
                    """
                    INSERT INTO tool_logs (session_id, tool_name, execution_time_ms, status)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        session_id,
                        tool_name,
                        round(float(execution_time_ms), 2),
                        status,
                    ),
                )
    except sqlite3.Error:
        # Observability logging must never break user-facing shopping flows.
        pass


def get_recent_tool_logs(
    session_id: Optional[str] = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Return recent tool execution logs for the Agent Tool Trace panel."""
    try:
        with closing(sqlite3.connect(setup_db.DB_PATH, timeout=5.0)) as conn:
            conn.row_factory = sqlite3.Row
            if session_id:
                rows = conn.execute(
                    """
                    SELECT id, session_id, tool_name, execution_time_ms, status, created_at
                    FROM tool_logs
                    WHERE session_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (session_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, session_id, tool_name, execution_time_ms, status, created_at
                    FROM tool_logs
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [dict(row) for row in rows]
    except sqlite3.Error:
        return []
