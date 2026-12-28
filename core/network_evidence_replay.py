"""Durable single-authority replay guard for authenticated NSCL evidence.

This SQLite reference protects concurrent workers sharing one database file.
It is not a distributed consensus service and must not be presented as a
cross-node replay authority without a separately verified shared store.
"""
from __future__ import annotations

import sqlite3
import threading
from collections.abc import Callable

from .sqlite_utils import enable_wal


class SQLiteNetworkEvidenceReplayGuard:
    """Atomically consume evidence IDs until their signed expiry timestamp."""

    def __init__(self, path: str, *, clock: Callable[[], int]) -> None:
        if type(path) is not str or not path.strip() or path == ":memory:":
            raise ValueError("network_evidence_replay_path_required")
        try:
            if len(path.encode("utf-8", errors="strict")) > 4096:
                raise ValueError("network_evidence_replay_path_invalid")
        except UnicodeEncodeError:
            raise ValueError("network_evidence_replay_path_invalid_unicode") from None
        if not callable(clock):
            raise TypeError("network_evidence_replay_clock_required")
        self._clock = clock
        self._lock = threading.RLock()
        self._closed = False
        self._db = sqlite3.connect(
            path, timeout=30, isolation_level=None, check_same_thread=False,
        )
        enable_wal(self._db)
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS network_evidence_replay ("
            "evidence_id TEXT PRIMARY KEY, expires_at INTEGER NOT NULL "
            "CHECK(expires_at>=0))"
        )

    def __call__(self, evidence_id: str, expires_at: int) -> bool:
        if type(evidence_id) is not str or not evidence_id.strip():
            return False
        try:
            if len(evidence_id.encode("utf-8", errors="strict")) > 256:
                return False
        except UnicodeEncodeError:
            return False
        if type(expires_at) is not int or expires_at < 0:
            return False
        with self._lock:
            if self._closed:
                return False
            try:
                now = self._clock()
                if type(now) is not int or now < 0 or expires_at <= now:
                    return False
                self._db.execute("BEGIN IMMEDIATE")
                # BEGIN IMMEDIATE may wait behind another writer. Re-read the
                # trusted clock after acquiring the transaction so evidence
                # cannot be consumed after its signed expiry while queued.
                committed_at = self._clock()
                if (
                    type(committed_at) is not int or committed_at < 0
                    or expires_at <= committed_at
                ):
                    self._db.execute("ROLLBACK")
                    return False
                self._db.execute(
                    "DELETE FROM network_evidence_replay WHERE expires_at<=?",
                    (committed_at,),
                )
                self._db.execute(
                    "INSERT INTO network_evidence_replay(evidence_id,expires_at) "
                    "VALUES (?,?)",
                    (evidence_id, expires_at),
                )
                self._db.execute("COMMIT")
                return True
            except sqlite3.IntegrityError:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                return False
            except Exception:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                return False

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._db.close()
            self._closed = True
