"""Bounded KKU client with persistent, conservative per-key usage accounting.

Only usage metadata and hashed key identifiers are stored. An uncertain request
keeps its reservation, so a timeout cannot silently restore spent quota.
"""
import hashlib
import json
from datetime import datetime, timedelta, timezone
import time
import sqlite3

import httpx

from app import config, db


def enabled():
    return config.AI_ENABLED and bool(config.AI_KEYS)


def _day():
    return datetime.now(timezone(timedelta(hours=config.AI_QUOTA_UTC_OFFSET))).date().isoformat()


def _reserve(amount):
    db.init_db()
    with db.get_connection() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS ai_usage (day TEXT, key_id TEXT, tokens INTEGER NOT NULL DEFAULT 0, blocked_until REAL NOT NULL DEFAULT 0, PRIMARY KEY(day,key_id))")
        conn.commit()
        conn.execute("BEGIN IMMEDIATE")
        day = _day()
        candidates = []
        for key in config.AI_KEYS:
            key_id = hashlib.sha256(key.encode()).hexdigest()
            conn.execute("INSERT OR IGNORE INTO ai_usage(day,key_id) VALUES (?,?)", (day, key_id))
            used, blocked = conn.execute("SELECT tokens,blocked_until FROM ai_usage WHERE day=? AND key_id=?", (day, key_id)).fetchone()
            if used + amount <= config.AI_DAILY_TOKENS and blocked <= time.time():
                candidates.append((used, key_id, key))
        if not candidates:
            conn.commit()
            return None
        _, key_id, key = min(candidates)
        conn.execute("UPDATE ai_usage SET tokens=tokens+? WHERE day=? AND key_id=?", (amount, day, key_id))
        conn.commit()
        return day, key_id, key


def _settle(ticket, reserved, actual=None, cooldown=0):
    day, key_id, _ = ticket
    with db.get_connection() as conn:
        conn.execute("UPDATE ai_usage SET tokens=tokens+?, blocked_until=MAX(blocked_until,?) WHERE day=? AND key_id=?",
                     ((actual - reserved) if actual is not None else 0, time.time() + cooldown if cooldown else 0, day, key_id))
        conn.commit()


def complete(messages):
    """Return content or None. Never expose provider responses, prompts or keys in logs."""
    if not enabled() or not config.AI_BASE_URL.startswith("https://"):
        return None
    # UTF-8 byte length plus overhead deliberately overestimates typical tokens.
    reservation = len(json.dumps(messages, ensure_ascii=False).encode("utf-8")) + 256 + config.AI_MAX_OUTPUT
    try:
        ticket = _reserve(reservation)
        if ticket is None:
            return None
        with httpx.Client(timeout=config.AI_TIMEOUT, follow_redirects=False) as client:
            response = client.post(config.AI_BASE_URL + "/chat/completions",
                headers={"Authorization": "Bearer " + ticket[2]},
                json={"model": config.AI_MODEL, "messages": messages,
                      "max_tokens": config.AI_MAX_OUTPUT, "stream": False})
        if response.status_code != 200:
            # A rate limit may be provider/account-wide: do not immediately retry
            # against another key. Future requests may use other available keys.
            cooldown = 86400 if response.status_code in (401, 403) else 60
            if response.status_code == 429:
                try:
                    cooldown = max(60, min(86400, int(response.headers.get("Retry-After", "60"))))
                except ValueError:
                    cooldown = 60
            _settle(ticket, reservation, cooldown=cooldown)
            return None
        data = response.json()
        usage = data.get("usage") or {}
        actual = usage.get("total_tokens")
        _settle(ticket, reservation, actual if type(actual) is int and actual >= 0 else None)
        choice = data["choices"][0]
        content = choice["message"]["content"]
        if choice.get("finish_reason") != "stop" or not isinstance(content, str) or not content.strip():
            return None
        return content.strip() if len(content) <= 3500 else None
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError, OSError, sqlite3.Error):
        return None


def usage_summary():
    """Local operator-only report. It cannot see usage from IntelSphere chat."""
    db.init_db()
    with db.get_connection() as conn:
        exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ai_usage'").fetchone()
        rows = dict(conn.execute("SELECT key_id,tokens FROM ai_usage WHERE day=?", (_day(),)).fetchall()) if exists else {}
    return [{"key_number": i + 1, "local_tokens_or_reserved": rows.get(hashlib.sha256(k.encode()).hexdigest(), 0),
             "daily_local_limit": config.AI_DAILY_TOKENS} for i, k in enumerate(config.AI_KEYS)]
