"""Shared fail-closed SQLite initialization primitives."""
from __future__ import annotations

import math
import sqlite3
import time


def enable_wal(db: sqlite3.Connection, *, timeout_seconds: float = 30.0) -> None:
    """Enable WAL with bounded retry for transient cross-process lock races.

    WAL mode is persistent database metadata. Independent processes opening a
    newly-created database can contend while changing journal mode. Retry only
    SQLite BUSY/LOCKED outcomes; never silently accept another journal mode.
    """
    if not isinstance(db, sqlite3.Connection):
        raise TypeError("sqlite_connection_required")
    if type(timeout_seconds) not in (int, float):
        raise ValueError("sqlite_wal_timeout_must_be_positive")
    try:
        timeout = float(timeout_seconds)
    except (OverflowError, ValueError):
        raise ValueError("sqlite_wal_timeout_must_be_positive") from None
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("sqlite_wal_timeout_must_be_positive")
    deadline = time.monotonic() + timeout
    delay = 0.005
    while True:
        try:
            row = db.execute("PRAGMA journal_mode=WAL").fetchone()
            if type(row) is not tuple or len(row) != 1 or row[0] != "wal":
                raise RuntimeError("sqlite_wal_mode_unavailable")
            return
        except sqlite3.OperationalError as exc:
            code = getattr(exc, "sqlite_errorcode", None)
            primary_code = code & 0xFF if type(code) is int else None
            if primary_code not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                raise
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise
            time.sleep(min(delay, remaining))
            delay = min(delay * 2, 0.1)
