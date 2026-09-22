"""Writes System Log rows to SQLite.

Privacy: never stores raw message content or financial figures — only metadata
needed to measure response time and intent distribution (per team's data
privacy agreement, REQUIREMENTS.md 6.8). user_id is hashed before storage.
"""
import hashlib
from datetime import datetime
from typing import Optional

from app.db import get_connection


def _mask_user_id(user_id: str) -> str:
    return hashlib.sha256(user_id.encode("utf-8")).hexdigest()[:16]


def log_message(
    user_id: str,
    received_at: datetime,
    intent: str,
    success: bool,
    replied_at: Optional[datetime] = None,
) -> None:
    response_time_ms = None
    if replied_at is not None:
        response_time_ms = int((replied_at - received_at).total_seconds() * 1000)

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO message_log (user_id, received_at, replied_at, response_time_ms, intent, success)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                _mask_user_id(user_id),
                received_at.isoformat(),
                replied_at.isoformat() if replied_at else None,
                response_time_ms,
                intent,
                1 if success else 0,
            ),
        )
        conn.commit()
