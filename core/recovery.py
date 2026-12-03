"""Explicit recovery state machine; no implicit return to normal."""
from __future__ import annotations

from enum import Enum
from threading import Condition, RLock
from typing import Callable, TypeVar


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
    ``run_if_normal`` additionally serializes the final guarded operation with
    recovery transitions, closing the authorization-to-commit TOCTOU window.
    """

    def __init__(self, *, max_concurrent_operations: int = 2) -> None:
        if isinstance(max_concurrent_operations, bool) or not isinstance(max_concurrent_operations, int) or not 1 <= max_concurrent_operations <= 256:
            raise ValueError("invalid_recovery_concurrency_bound")
        self._state = RecoveryState.NORMAL
        self._epoch = 0
        self._lock = RLock()
        self._condition = Condition(self._lock)
        self._max_concurrent_operations = max_concurrent_operations
        self._active_operations = 0
        self._transitioning = False

    @property
    def state(self) -> RecoveryState:
        with self._lock:
            return self._state

    @property
    def epoch(self) -> int:
        with self._lock:
            return self._epoch

    def snapshot(self) -> tuple[RecoveryState, int]:
        with self._lock:
            return self._state, self._epoch

    def require_normal(self, expected_epoch: int | None = None) -> None:
        with self._lock:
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
        """Run bounded independent work while fencing recovery transitions.

        Admission increments the in-flight count under the same condition used
        by transitions. The operation runs without holding the controller lock,
        so independent admitted work may overlap. A transition first closes
        admission, then waits for all admitted operations to finish before
        changing state and epoch. This is an in-process fence, not a distributed
        lease and it cannot undo external side effects already submitted.
        """
        if not callable(operation):
            raise TypeError("operation_required")
        with self._condition:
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

        Recovery transitions cannot interleave with ``operation`` because both
        paths use the same re-entrant lock. The operation itself must remain
        bounded and must not invoke external recovery transitions.
        """
        if not callable(operation):
            raise TypeError("operation_required")
        with self._lock:
            self.require_normal(expected_epoch=expected_epoch)
            return operation()

    def _transition(self, expected: RecoveryState, target: RecoveryState, reason: str) -> None:
        with self._condition:
            while self._transitioning:
                self._condition.wait()
            if self._state is not expected:
                raise PermissionError(reason)
            self._transitioning = True
            try:
                while self._active_operations:
                    self._condition.wait()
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
