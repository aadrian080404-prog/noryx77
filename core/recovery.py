"""Explicit recovery state machine; no implicit return to normal."""
from __future__ import annotations

from enum import Enum
import sqlite3
from threading import Condition, RLock
from typing import Callable, TypeVar

from .sqlite_utils import enable_wal


class RecoveryState(str, Enum):
    NORMAL = "normal"
    INCIDENT = "incident"
    LOCKDOWN = "lockdown"
    TRUSTED_ONLY = "trusted_only"
    RECOVERY = "recovery"
    VERIFIED = "verified"


T = TypeVar("T")


class RecoveryController:
    """Fail-closed recovery state machine with explicit trust restoration.

    The monotonic epoch makes recovery changes observable to in-flight work.
    run_if_normal additionally serializes the final guarded operation with
    recovery transitions, closing the authorization-to-commit TOCTOU window.
    """

    def __init__(self, *, max_concurrent_operations: int = 2, sqlite_path: str | None = None) -> None:
        if type(max_concurrent_operations) is not int or not 1 <= max_concurrent_operations <= 256:
            raise ValueError("invalid_recovery_concurrency_bound")
        if sqlite_path is not None:
            if type(sqlite_path) is not str or not sqlite_path.strip() or sqlite_path == ":memory:":
                raise ValueError("durable_recovery_path_required")
            try:
                path_length = len(sqlite_path.encode("utf-8"))
            except UnicodeEncodeError:
                raise ValueError("durable_recovery_path_invalid_unicode") from None
            if path_length > 4096:
                raise ValueError("durable_recovery_path_invalid")
        self._db = None if sqlite_path is None else sqlite3.connect(
            sqlite_path, timeout=30, isolation_level=None, check_same_thread=False,
        )
        self._closed = False
        self._state = RecoveryState.NORMAL
        self._epoch = 0
        if self._db is not None:
            enable_wal(self._db)
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS recovery_state ("
                "singleton INTEGER PRIMARY KEY CHECK(singleton=1), state TEXT NOT NULL, epoch INTEGER NOT NULL)"
            )
            self._db.execute("INSERT OR IGNORE INTO recovery_state VALUES (1, 'normal', 0)")
            self._refresh_persisted_state()
        self._lock = RLock()
        self._condition = Condition(self._lock)
        self._max_concurrent_operations = max_concurrent_operations
        self._active_operations = 0
        self._transitioning = False

    def _refresh_persisted_state(self) -> None:
        if self._db is None:
            return
        row = self._db.execute(
            "SELECT state, epoch FROM recovery_state WHERE singleton=1"
        ).fetchone()
        if (
            type(row) is not tuple or len(row) != 2
            or type(row[0]) is not str or type(row[1]) is not int or row[1] < 0
        ):
            raise RuntimeError("persisted_recovery_state_malformed")
        try:
            self._state = RecoveryState(row[0])
        except ValueError:
            raise RuntimeError("persisted_recovery_state_malformed") from None

        self._epoch = row[1]

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("recovery_controller_closed")

    @property
    def durable(self) -> bool:
        """Whether recovery state is backed by a durable local SQLite store."""
        with self._lock:
            self._ensure_open()
            return self._db is not None

    @property
    def state(self) -> RecoveryState:
        with self._lock:
            self._ensure_open()
            self._refresh_persisted_state()
            return self._state

    @property
    def epoch(self) -> int:
        with self._lock:
            self._ensure_open()
            self._refresh_persisted_state()
            return self._epoch

    def snapshot(self) -> tuple[RecoveryState, int]:
        with self._lock:
            self._ensure_open()
            self._refresh_persisted_state()
            return self._state, self._epoch

    def require_normal(self, expected_epoch: int | None = None) -> None:
        if expected_epoch is not None and (
            type(expected_epoch) is not int or expected_epoch < 0
        ):
            raise ValueError("invalid_recovery_epoch")
        with self._lock:
            self._ensure_open()
            self._refresh_persisted_state()
            if self._transitioning:
                raise PermissionError("recovery_transition_in_progress")
            if self._state is not RecoveryState.NORMAL:
                raise PermissionError("recovery_state_denies_execution")
            if expected_epoch is not None and self._epoch != expected_epoch:
                raise PermissionError("recovery_state_changed")

    @property
    def active_operations(self) -> int:
        with self._condition:
            return self._active_operations

    @property
    def transitioning(self) -> bool:
        with self._condition:
            return self._transitioning

    def run_concurrent_if_normal(self, operation: Callable[[], T], *, expected_epoch: int | None = None) -> T:
        """Run bounded independent work only with an in-process recovery fence.

        SQLite-backed recovery state is shared across controller instances, but
        this admission counter is process-local. Until durable cross-process
        leases and fencing are implemented, concurrent admission is denied for
        a durable controller rather than implying protection it cannot provide.
        """
        if not callable(operation):
            raise TypeError("operation_required")
        with self._condition:
            self._ensure_open()
            if self._db is not None:
                raise PermissionError("durable_concurrent_admission_unavailable")
            while self._active_operations >= self._max_concurrent_operations:
                self.require_normal(expected_epoch=expected_epoch)
                self._condition.wait()
            self.require_normal(expected_epoch=expected_epoch)
            self._active_operations += 1
        try:
            return operation()
        finally:
            with self._condition:
                self._active_operations -= 1
                self._condition.notify_all()

    def run_if_normal(self, operation: Callable[[], T], *, expected_epoch: int | None = None) -> T:
        """Run one critical operation while recovery remains NORMAL.

        Recovery transitions cannot interleave with operation because both
        paths use the same re-entrant lock. The operation itself must remain
        bounded and must not invoke external recovery transitions.
        """
        if not callable(operation):
            raise TypeError("operation_required")
        with self._lock:
            self._ensure_open()
            if self._db is not None:
                # This boundary must own the durable transaction it commits or
                # rolls back. Never absorb a caller's unrelated transaction.
                if self._db.in_transaction:
                    raise PermissionError("recovery_transaction_already_active")
                # The durable write lock fences a concurrent recovery transition
                # in another controller/process during this bounded commit section.
                self._db.execute("BEGIN IMMEDIATE")
                try:
                    self._refresh_persisted_state()
                    self.require_normal(expected_epoch=expected_epoch)
                    result = operation()
                    self._db.execute("COMMIT")
                    return result
                except BaseException:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise
            self.require_normal(expected_epoch=expected_epoch)
            return operation()

    def _transition(self, expected: RecoveryState, target: RecoveryState, reason: str) -> None:
        with self._condition:
            while self._transitioning:
                self._condition.wait()
            self._ensure_open()
            self._refresh_persisted_state()
            if self._state is not expected:
                raise PermissionError(reason)
            self._transitioning = True
            try:
                while self._active_operations:
                    self._condition.wait()
                if self._db is not None:
                    self._db.execute("BEGIN IMMEDIATE")
                    try:
                        self._refresh_persisted_state()
                        if self._state is not expected:
                            raise PermissionError(reason)
                        next_epoch = self._epoch + 1
                        self._db.execute(
                            "UPDATE recovery_state SET state=?, epoch=? WHERE singleton=1",
                            (target.value, next_epoch),
                        )
                        self._db.execute("COMMIT")
                        self._state = target
                        self._epoch = next_epoch
                    except BaseException:
                        if self._db.in_transaction:
                            self._db.execute("ROLLBACK")
                        raise
                else:
                    self._state = target
                    self._epoch += 1
            finally:
                self._transitioning = False
                self._condition.notify_all()

    def incident(self) -> None:
        self._transition(RecoveryState.NORMAL, RecoveryState.INCIDENT, "incident_transition_denied")

    def lockdown(self) -> None:
        self._transition(RecoveryState.INCIDENT, RecoveryState.LOCKDOWN, "lockdown_requires_incident")

    def trusted_only(self) -> None:
        self._transition(RecoveryState.LOCKDOWN, RecoveryState.TRUSTED_ONLY, "trusted_only_requires_lockdown")

    def recover(self) -> None:
        self._transition(RecoveryState.TRUSTED_ONLY, RecoveryState.RECOVERY, "recovery_requires_trusted_only")

    def verify(self, verified: bool) -> None:
        if verified is not True:
            raise PermissionError("verification_required")
        self._transition(RecoveryState.RECOVERY, RecoveryState.VERIFIED, "verification_required")

    def resume(self) -> None:
        self._transition(RecoveryState.VERIFIED, RecoveryState.NORMAL, "resume_requires_verification")

    def close(self) -> None:
        """Fence new admissions and drain in-flight local work before shutdown."""
        with self._condition:
            # Serialize shutdown with recovery transitions and other closers.
            # Re-check _closed after waiting: another closer may have finished.
            while self._transitioning:
                self._condition.wait()
            if self._closed:
                return
            # A shutdown must not mark the controller closed while an admitted
            # operation is still executing. Reuse the transition fence so new
            # callers fail closed while existing work drains.
            self._transitioning = True
            try:
                while self._active_operations:
                    self._condition.wait()
                if self._db is not None:
                    self._db.close()
                self._closed = True
            finally:
                self._transitioning = False
                self._condition.notify_all()

    def __enter__(self) -> "RecoveryController":
        with self._lock:
            self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
