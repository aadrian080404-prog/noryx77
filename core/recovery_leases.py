"""Durable, fail-closed execution leases bound to RecoveryController state.

This primitive does not dispatch provider effects. A lease may be settled only
with an explicit terminal outcome; expiry alone never makes an operation
replayable. The database must be the same durable SQLite file used by
RecoveryController so lease admission and recovery transitions share a lock.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import sqlite3
import threading
import time
from functools import wraps
from typing import Callable

from .sqlite_utils import enable_wal


_DIGEST = re.compile(r"[0-9a-f]{64}")


def _required_text(value: object, field: str, *, max_bytes: int = 256) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError(f"{field}_required")
    try:
        size = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError(f"{field}_invalid_unicode") from None
    if size > max_bytes:
        raise ValueError(f"{field}_too_long")
    return value


def _digest(value: object, field: str) -> str:
    if type(value) is not str or _DIGEST.fullmatch(value) is None:
        raise ValueError(f"{field}_invalid_digest")
    return value


@dataclass(frozen=True, slots=True)
class DurableExecutionLease:
    execution_id: str
    resource_id: str
    action_digest: str
    provider_operation_id: str
    recovery_epoch: int
    fencing_token: int
    owner_id: str
    expires_at: int
    status: str = "active"




def _serialize_store_access(method):
    """Serialize use of one SQLite connection across caller threads."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapped

class DurableExecutionLeaseStore:
    """SQLite lease registry sharing RecoveryController's durable state DB.

    An expired or indeterminate lease remains active and blocks reacquisition.
    A caller must first reconcile the external operation, then settle the lease
    with an independently obtained proof digest. This class is admission and
    fencing infrastructure, not proof that a provider effect was committed.
    """

    def __init__(
        self, sqlite_path: str, *,
        reconciliation_verifier: Callable[[DurableExecutionLease, str, str], bool] | None = None,
    ) -> None:
        _required_text(sqlite_path, "durable_lease_path", max_bytes=4096)
        if reconciliation_verifier is not None and not callable(reconciliation_verifier):
            raise ValueError("reconciliation_verifier_invalid")
        self._reconciliation_verifier = reconciliation_verifier
        self._lock = threading.RLock()
        if sqlite_path == ":memory:":
            raise ValueError("durable_lease_path_required")
        self._db = sqlite3.connect(
            sqlite_path, timeout=30, isolation_level=None, check_same_thread=False,
        )
        enable_wal(self._db)
        self._db.execute("PRAGMA synchronous=FULL")
        self._closed = False
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS recovery_lease_counters ("
            "resource_id TEXT PRIMARY KEY, fencing_token INTEGER NOT NULL CHECK(fencing_token > 0))"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS recovery_execution_leases ("
            "execution_id TEXT PRIMARY KEY, resource_id TEXT NOT NULL, "
            "action_digest TEXT NOT NULL, provider_operation_id TEXT NOT NULL, "
            "recovery_epoch INTEGER NOT NULL, fencing_token INTEGER NOT NULL, "
            "owner_id TEXT NOT NULL, expires_at INTEGER NOT NULL, status TEXT NOT NULL, "
            "proof_digest TEXT, created_at INTEGER NOT NULL)"
        )
        self._db.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS recovery_one_active_lease_per_resource "
            "ON recovery_execution_leases(resource_id) WHERE status IN ('active','indeterminate')"
        )

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("durable_lease_store_closed")

    def _recovery_snapshot(self) -> tuple[str, int]:
        try:
            row = self._db.execute(
                "SELECT state, epoch FROM recovery_state WHERE singleton=1"
            ).fetchone()
        except sqlite3.Error:
            raise RuntimeError("durable_recovery_state_required") from None
        if (
            type(row) is not tuple or len(row) != 2 or type(row[0]) is not str
            or type(row[1]) is not int or row[1] < 0
        ):
            raise RuntimeError("persisted_recovery_state_malformed")
        return row[0], row[1]

    @staticmethod
    def _lease(row: tuple) -> DurableExecutionLease:
        return DurableExecutionLease(*row)

    @_serialize_store_access
    def acquire(
        self, *, execution_id: str, resource_id: str, action_digest: str,
        provider_operation_id: str, recovery_epoch: int, owner_id: str,
        ttl_seconds: int = 30, now: int | None = None,
    ) -> DurableExecutionLease:
        execution_id = _required_text(execution_id, "execution_id")
        resource_id = _required_text(resource_id, "resource_id")
        provider_operation_id = _required_text(provider_operation_id, "provider_operation_id")
        owner_id = _required_text(owner_id, "owner_id")
        action_digest = _digest(action_digest, "action_digest")
        if type(recovery_epoch) is not int or recovery_epoch < 0:
            raise ValueError("invalid_recovery_epoch")
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 3600:
            raise ValueError("invalid_lease_ttl")
        issued = int(time.time()) if now is None else now
        if type(issued) is not int or issued < 1:
            raise ValueError("invalid_lease_time")
        self._ensure_open()
        self._db.execute("BEGIN IMMEDIATE")
        try:
            state, epoch = self._recovery_snapshot()
            if state != "normal":
                raise PermissionError("recovery_state_denies_lease")
            if epoch != recovery_epoch:
                raise PermissionError("recovery_epoch_changed")
            if self._db.execute(
                "SELECT 1 FROM recovery_execution_leases WHERE execution_id=?",
                (execution_id,),
            ).fetchone() is not None:
                raise PermissionError("recovery_execution_already_claimed")
            if self._db.execute(
                "SELECT 1 FROM recovery_execution_leases WHERE resource_id=? AND status IN ('active','indeterminate')",
                (resource_id,),
            ).fetchone() is not None:
                raise PermissionError("recovery_resource_lease_held")
            row = self._db.execute(
                "SELECT fencing_token FROM recovery_lease_counters WHERE resource_id=?",
                (resource_id,),
            ).fetchone()
            token = 1 if row is None else row[0] + 1
            if type(token) is not int or token < 1:
                raise RuntimeError("recovery_fencing_counter_malformed")
            self._db.execute(
                "INSERT INTO recovery_lease_counters(resource_id,fencing_token) VALUES(?,?) "
                "ON CONFLICT(resource_id) DO UPDATE SET fencing_token=excluded.fencing_token",
                (resource_id, token),
            )
            expires = issued + ttl_seconds
            self._db.execute(
                "INSERT INTO recovery_execution_leases "
                "(execution_id,resource_id,action_digest,provider_operation_id,recovery_epoch,"
                "fencing_token,owner_id,expires_at,status,proof_digest,created_at) "
                "VALUES(?,?,?,?,?,?,?,?, 'active',NULL,?)",
                (execution_id, resource_id, action_digest, provider_operation_id,
                 recovery_epoch, token, owner_id, expires, issued),
            )
            self._db.execute("COMMIT")
            return DurableExecutionLease(
                execution_id, resource_id, action_digest, provider_operation_id,
                recovery_epoch, token, owner_id, expires,
            )
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    @_serialize_store_access
    def assert_current(
        self, lease: DurableExecutionLease, *, now: int | None = None,
    ) -> None:
        if type(lease) is not DurableExecutionLease:
            raise ValueError("durable_lease_required")
        current_time = int(time.time()) if now is None else now
        if type(current_time) is not int or current_time < 1:
            raise ValueError("invalid_lease_time")
        self._ensure_open()
        self._db.execute("BEGIN IMMEDIATE")
        try:
            state, epoch = self._recovery_snapshot()
            row = self._db.execute(
                "SELECT execution_id,resource_id,action_digest,provider_operation_id,"
                "recovery_epoch,fencing_token,owner_id,expires_at,status "
                "FROM recovery_execution_leases WHERE execution_id=?",
                (lease.execution_id,),
            ).fetchone()
            if row is None:
                raise PermissionError("recovery_lease_fence_mismatch")
            persisted = self._lease(row)
            if (
                persisted.execution_id != lease.execution_id
                or persisted.resource_id != lease.resource_id
                or persisted.action_digest != lease.action_digest
                or persisted.provider_operation_id != lease.provider_operation_id
                or persisted.recovery_epoch != lease.recovery_epoch
                or persisted.fencing_token != lease.fencing_token
                or persisted.owner_id != lease.owner_id
                or persisted.expires_at != lease.expires_at
            ):
                raise PermissionError("recovery_lease_fence_mismatch")
            if persisted.status != "active":
                raise PermissionError("recovery_lease_not_active")
            if current_time >= lease.expires_at:
                raise PermissionError("recovery_lease_expired_requires_reconciliation")
            if state != "normal" or epoch != lease.recovery_epoch:
                raise PermissionError("recovery_epoch_changed")
            counter = self._db.execute(
                "SELECT fencing_token FROM recovery_lease_counters WHERE resource_id=?",
                (lease.resource_id,),
            ).fetchone()
            if counter != (lease.fencing_token,):
                raise PermissionError("recovery_fencing_token_stale")
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    @_serialize_store_access
    def assert_binding(
        self, lease: DurableExecutionLease, *, execution_id: str,
        resource_id: str, action_digest: str, provider_operation_id: str,
        recovery_epoch: int, owner_id: str, now: int | None = None,
    ) -> None:
        """Validate caller-derived operation bindings and the persisted live fence.

        This is a gateway-side admission check only. It does not replace an
        atomic fencing-token check by the external effect recipient.
        """
        if type(lease) is not DurableExecutionLease:
            raise ValueError("durable_lease_required")
        expected_execution = _required_text(execution_id, "execution_id")
        expected_resource = _required_text(resource_id, "resource_id")
        expected_digest = _digest(action_digest, "action_digest")
        expected_operation = _required_text(
            provider_operation_id, "provider_operation_id",
        )
        expected_owner = _required_text(owner_id, "owner_id")
        if type(recovery_epoch) is not int or recovery_epoch < 0:
            raise ValueError("invalid_recovery_epoch")
        if (
            lease.execution_id != expected_execution
            or lease.resource_id != expected_resource
            or lease.action_digest != expected_digest
            or lease.provider_operation_id != expected_operation
            or lease.recovery_epoch != recovery_epoch
            or lease.owner_id != expected_owner
        ):
            raise PermissionError("recovery_lease_binding_mismatch")
        self.assert_current(lease, now=now)

    @_serialize_store_access
    def settle(
        self, lease: DurableExecutionLease, *, outcome: str,
        proof_digest: str, now: int | None = None,
    ) -> DurableExecutionLease:
        if outcome not in {"committed", "not_applied"}:
            raise ValueError("recovery_lease_terminal_outcome_invalid")
        proof_digest = _digest(proof_digest, "proof_digest")
        verifier = self._reconciliation_verifier
        if verifier is None:
            raise PermissionError("independent_settlement_verifier_required")
        # Reject forged/stale lease claims before invoking an independent
        # verifier. Revalidate the persisted row again inside the write
        # transaction because the preflight and verifier are not atomic.
        self.assert_current(lease, now=now)
        try:
            verified = verifier(lease, outcome, proof_digest)
        except Exception:
            # The independent verifier is an external trust boundary. Do not
            # leak adapter exceptions or allow them to alter lease state.
            raise PermissionError("independent_settlement_verifier_failed") from None
        if verified is not True:
            raise PermissionError("independent_settlement_proof_rejected")
        self._ensure_open()
        self._db.execute("BEGIN IMMEDIATE")
        try:
            state, epoch = self._recovery_snapshot()
            row = self._db.execute(
                "SELECT execution_id,resource_id,action_digest,provider_operation_id,"
                "recovery_epoch,fencing_token,owner_id,expires_at,status "
                "FROM recovery_execution_leases WHERE execution_id=?",
                (lease.execution_id,),
            ).fetchone()
            if row is None or self._lease(row) != lease:
                raise PermissionError("recovery_lease_fence_mismatch")
            if lease.status != "active":
                raise PermissionError("recovery_lease_not_active")
            settlement_time = int(time.time()) if now is None else now
            if type(settlement_time) is not int or settlement_time < 1:
                raise ValueError("invalid_lease_time")
            if settlement_time >= lease.expires_at:
                raise PermissionError("recovery_lease_expired_requires_reconciliation")
            if state != "normal" or epoch != lease.recovery_epoch:
                raise PermissionError("recovery_epoch_changed")
            changed = self._db.execute(
                "UPDATE recovery_execution_leases SET status=?, proof_digest=? "
                "WHERE execution_id=? AND fencing_token=? AND status='active'",
                (outcome, proof_digest, lease.execution_id, lease.fencing_token),
            ).rowcount
            if changed != 1:
                raise PermissionError("recovery_lease_settlement_conflict")
            self._db.execute("COMMIT")
            return DurableExecutionLease(
                lease.execution_id, lease.resource_id, lease.action_digest,
                lease.provider_operation_id, lease.recovery_epoch,
                lease.fencing_token, lease.owner_id, lease.expires_at,
                outcome,
            )
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    @_serialize_store_access
    def reconcile(
        self, lease: DurableExecutionLease, *, outcome: str,
        proof_digest: str, now: int | None = None,
    ) -> DurableExecutionLease:
        """Release an expired/indeterminate resource only after external proof review.

        The configured verifier must independently validate the proof bundle
        represented by proof_digest. Recovery may be in incident mode: this
        operation closes an existing uncertainty and never admits new work.
        """
        if outcome not in {"committed", "not_applied"}:
            raise ValueError("recovery_lease_terminal_outcome_invalid")
        if type(lease) is not DurableExecutionLease or lease.status not in {"active", "indeterminate"}:
            raise ValueError("durable_reconcilable_lease_required")
        current_time = int(time.time()) if now is None else now
        if type(current_time) is not int or current_time < 1:
            raise ValueError("invalid_lease_time")
        if current_time < lease.expires_at:
            raise PermissionError("recovery_lease_not_expired")
        proof_digest = _digest(proof_digest, "proof_digest")
        verifier = self._reconciliation_verifier
        if verifier is None:
            raise PermissionError("independent_reconciliation_verifier_required")
        # Validate the persisted claim before asking an independent verifier
        # to spend work on it; repeat the comparison in the final write txn.
        self._ensure_open()
        self._db.execute("BEGIN IMMEDIATE")
        try:
            row = self._db.execute(
                "SELECT execution_id,resource_id,action_digest,provider_operation_id,"
                "recovery_epoch,fencing_token,owner_id,expires_at,status "
                "FROM recovery_execution_leases WHERE execution_id=?",
                (lease.execution_id,),
            ).fetchone()
            if row is None or self._lease(row) != lease:
                raise PermissionError("recovery_lease_settlement_conflict")
            if row[8] not in {"active", "indeterminate"}:
                raise PermissionError("recovery_lease_not_reconcilable")
            self._db.execute("COMMIT")
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise
        try:
            verified = verifier(lease, outcome, proof_digest)
        except Exception:
            # Reconciliation can release an expired resource fence. An
            # unavailable verifier must leave the uncertain lease untouched.
            raise PermissionError("independent_reconciliation_verifier_failed") from None
        if verified is not True:
            raise PermissionError("independent_reconciliation_proof_rejected")
        self._db.execute("BEGIN IMMEDIATE")
        try:
            row = self._db.execute(
                "SELECT execution_id,resource_id,action_digest,provider_operation_id,"
                "recovery_epoch,fencing_token,owner_id,expires_at,status "
                "FROM recovery_execution_leases WHERE execution_id=?",
                (lease.execution_id,),
            ).fetchone()
            if row is None or self._lease(row) != lease:
                raise PermissionError("recovery_lease_settlement_conflict")
            if row[8] not in {"active", "indeterminate"}:
                raise PermissionError("recovery_lease_not_reconcilable")
            changed = self._db.execute(
                "UPDATE recovery_execution_leases SET status=?, proof_digest=? "
                "WHERE execution_id=? AND fencing_token=? AND status IN ('active','indeterminate')",
                (outcome, proof_digest, lease.execution_id, lease.fencing_token),
            ).rowcount
            if changed != 1:
                raise PermissionError("recovery_lease_settlement_conflict")
            self._db.execute("COMMIT")
            return DurableExecutionLease(
                lease.execution_id, lease.resource_id, lease.action_digest,
                lease.provider_operation_id, lease.recovery_epoch,
                lease.fencing_token, lease.owner_id, lease.expires_at, outcome,
            )
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    @_serialize_store_access
    def mark_indeterminate(self, lease: DurableExecutionLease) -> DurableExecutionLease:
        """Permanently block automatic replay when provider outcome is unknown."""
        self._ensure_open()
        self._db.execute("BEGIN IMMEDIATE")
        try:
            row = self._db.execute(
                "SELECT execution_id,resource_id,action_digest,provider_operation_id,"
                "recovery_epoch,fencing_token,owner_id,expires_at,status "
                "FROM recovery_execution_leases WHERE execution_id=?",
                (lease.execution_id,),
            ).fetchone()
            if row is None or self._lease(row) != lease or lease.status != "active":
                raise PermissionError("recovery_lease_settlement_conflict")
            changed = self._db.execute(
                "UPDATE recovery_execution_leases SET status='indeterminate' "
                "WHERE execution_id=? AND fencing_token=? AND status='active'",
                (lease.execution_id, lease.fencing_token),
            ).rowcount
            if changed != 1:
                raise PermissionError("recovery_lease_settlement_conflict")
            self._db.execute("COMMIT")
            return DurableExecutionLease(
                lease.execution_id, lease.resource_id, lease.action_digest,
                lease.provider_operation_id, lease.recovery_epoch,
                lease.fencing_token, lease.owner_id, lease.expires_at,
                "indeterminate",
            )
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    @_serialize_store_access
    def close(self) -> None:
        if not self._closed:
            self._db.close()
            self._closed = True
