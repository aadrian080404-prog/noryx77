"""Stateful SQLite test recipient enforcing monotonic fencing and idempotency.

This is a reference/test resource, not a production provider adapter. The
lease_verifier must authenticate an opaque proof and return the exact durable
lease it represents. The effect and recipient fence are committed atomically
inside this SQLite resource.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import sqlite3
import threading
import time
from functools import wraps
from typing import Callable

from .recovery_leases import DurableExecutionLease
from .sqlite_utils import enable_wal


@dataclass(frozen=True, slots=True)
class RecipientEffectReceipt:
    recipient_id: str
    operation_id: str
    resource_id: str
    action_digest: str
    fencing_token: int
    recovery_epoch: int
    outcome: str
    commit_sequence: int
    receipt_digest: str


class RecipientFenceRejected(PermissionError):
    """The recipient rejected a stale, conflicting or unauthenticated request."""


def _bounded_identifier(value: object, *, field: str) -> str:
    if type(value) is not str or not value.strip():
        raise RecipientFenceRejected(f"{field}_required")
    try:
        if len(value.encode("utf-8", errors="strict")) > 256:
            raise RecipientFenceRejected(f"{field}_invalid")
    except UnicodeEncodeError:
        raise RecipientFenceRejected(f"{field}_invalid_unicode") from None
    return value




def _serialize_recipient_connection(method):
    """Keep one SQLite connection's transaction boundary thread-safe."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapped

class SQLiteFencedTestRecipient:
    """Atomic stateful resource used to test recipient-side fence enforcement.

    It deliberately does not claim cryptographic receipt signing or remote
    provider finality. Authentication is delegated to a required verifier
    callback, and the callback's output is checked against every request field.
    """

    def __init__(
        self,
        sqlite_path: str,
        *,
        recipient_id: str,
        lease_verifier: Callable[[bytes], DurableExecutionLease],
        clock=None,
    ) -> None:
        if type(sqlite_path) is not str or not sqlite_path.strip() or sqlite_path == ":memory:":
            raise ValueError("durable_recipient_path_required")
        if type(recipient_id) is not str or not recipient_id.strip():
            raise ValueError("recipient_id_required")
        try:
            if len(recipient_id.encode("utf-8", errors="strict")) > 256:
                raise ValueError("recipient_id_invalid")
        except UnicodeEncodeError:
            raise ValueError("recipient_id_invalid_unicode") from None
        if not callable(lease_verifier):
            raise ValueError("lease_verifier_required")
        if clock is not None and not callable(clock):
            raise ValueError("recipient_clock_required")
        self._recipient_id = recipient_id
        self._verify = lease_verifier
        self._clock = time.time if clock is None else clock
        self._lock = threading.RLock()
        self._db = sqlite3.connect(
            sqlite_path, timeout=30, isolation_level=None, check_same_thread=False,
        )
        enable_wal(self._db)
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS recipient_fences ("
            "resource_id TEXT PRIMARY KEY, highest_token INTEGER NOT NULL, "
            "last_operation_id TEXT NOT NULL, last_action_digest TEXT NOT NULL)"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS recipient_operations ("
            "operation_id TEXT PRIMARY KEY, resource_id TEXT NOT NULL, "
            "action_digest TEXT NOT NULL, fencing_token INTEGER NOT NULL, "
            "recovery_epoch INTEGER NOT NULL, outcome TEXT NOT NULL, "
            "commit_sequence INTEGER NOT NULL, receipt_digest TEXT NOT NULL)"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS recipient_resources ("
            "resource_id TEXT PRIMARY KEY, value BLOB NOT NULL, "
            "commit_sequence INTEGER NOT NULL)"
        )
        self._closed = False

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("recipient_closed")

    @staticmethod
    def _receipt_digest(
        recipient_id: str, operation_id: str, resource_id: str,
        action_digest: str, fencing_token: int, recovery_epoch: int,
        outcome: str, commit_sequence: int,
    ) -> str:
        canonical = json.dumps(
            [recipient_id, operation_id, resource_id, action_digest,
             fencing_token, recovery_epoch, outcome, commit_sequence],
            separators=(",", ":"), ensure_ascii=True,
        ).encode("ascii")
        return hashlib.sha256(canonical).hexdigest()

    @_serialize_recipient_connection
    def apply_fenced(
        self, *, lease_proof: bytes, operation_id: str,
        resource_id: str, canonical_payload: bytes,
    ) -> RecipientEffectReceipt:
        self._ensure_open()
        if type(lease_proof) is not bytes or not lease_proof:
            raise RecipientFenceRejected("lease_proof_required")
        operation_id = _bounded_identifier(operation_id, field="operation_id")
        resource_id = _bounded_identifier(resource_id, field="resource_id")
        if len(lease_proof) > 4096:
            raise RecipientFenceRejected("lease_proof_invalid")
        if type(canonical_payload) is not bytes:
            raise RecipientFenceRejected("canonical_payload_required")

        # Verify the opaque proof before opening the resource transaction.
        try:
            lease = self._verify(lease_proof)
        except Exception:
            raise RecipientFenceRejected("lease_proof_invalid") from None
        if type(lease) is not DurableExecutionLease:
            raise RecipientFenceRejected("verified_lease_required")
        digest = hashlib.sha256(canonical_payload).hexdigest()
        if (
            lease.resource_id != resource_id
            or lease.provider_operation_id != operation_id
            or lease.action_digest != digest
            or lease.status not in {"active", "committed"}
            or type(lease.fencing_token) is not int or lease.fencing_token < 1
            or type(lease.recovery_epoch) is not int or lease.recovery_epoch < 0
            or type(lease.expires_at) is not int
        ):
            raise RecipientFenceRejected("lease_request_binding_invalid")

        self._db.execute("BEGIN IMMEDIATE")
        try:
            # Recheck after acquiring the resource transaction: time spent
            # waiting behind another writer must not extend an active lease.
            existing = self._db.execute(
                "SELECT resource_id, action_digest, fencing_token, recovery_epoch, "
                "outcome, commit_sequence, receipt_digest "
                "FROM recipient_operations WHERE operation_id=?",
                (operation_id,),
            ).fetchone()
            if existing is not None:
                if (
                    existing[0] != resource_id or existing[1] != digest
                    or existing[2] != lease.fencing_token
                    or existing[3] != lease.recovery_epoch
                    or existing[4] != "committed"
                ):
                    raise RecipientFenceRejected("operation_replay_conflict")
                expected_receipt_digest = self._receipt_digest(
                    self._recipient_id, operation_id, resource_id, digest,
                    lease.fencing_token, lease.recovery_epoch, existing[4], existing[5],
                )
                if (
                    type(existing[5]) is not int or existing[5] < 1
                    or type(existing[6]) is not str
                    or existing[6] != expected_receipt_digest
                ):
                    raise RecipientFenceRejected("stored_receipt_integrity_failed")
                self._db.execute("COMMIT")
                return RecipientEffectReceipt(
                    self._recipient_id, operation_id, resource_id, digest,
                    lease.fencing_token, lease.recovery_epoch, existing[4],
                    existing[5], existing[6],
                )

            # Re-read the authoritative lease after acquiring the recipient
            # transaction. The first verification may have raced a revocation
            # while this writer waited for SQLite. The verifier must therefore
            # be a bounded, read-only lookup of current lease state; it must not
            # perform settlement or acquire the recipient DB in reverse order.
            try:
                current_lease = self._verify(lease_proof)
            except Exception:
                raise RecipientFenceRejected("lease_revalidation_failed") from None
            if type(current_lease) is not DurableExecutionLease or current_lease != lease:
                raise RecipientFenceRejected("lease_changed_before_effect_commit")

            # Expiry and active status gate new effects, not retrieval of an
            # already committed idempotent receipt. Check after transaction
            # acquisition so lock wait time cannot extend a lease.
            if lease.status != "active":
                raise RecipientFenceRejected("lease_expired_or_inactive_before_effect_commit")
            try:
                current_time = self._clock()
            except Exception:
                raise RecipientFenceRejected("recipient_clock_unavailable") from None
            if type(current_time) is not int or current_time < 0:
                raise RecipientFenceRejected("recipient_clock_invalid")
            if current_time >= lease.expires_at:
                raise RecipientFenceRejected("lease_expired_or_inactive_before_effect_commit")

            fence = self._db.execute(
                "SELECT highest_token, last_operation_id, last_action_digest "
                "FROM recipient_fences WHERE resource_id=?",
                (resource_id,),
            ).fetchone()
            if fence is not None:
                if lease.fencing_token < fence[0]:
                    raise RecipientFenceRejected("stale_fencing_token")
                if lease.fencing_token == fence[0]:
                    if operation_id != fence[1] or digest != fence[2]:
                        raise RecipientFenceRejected("fencing_token_conflict")
                    raise RecipientFenceRejected("fence_operation_record_missing")

            row = self._db.execute(
                "SELECT commit_sequence FROM recipient_resources WHERE resource_id=?",
                (resource_id,),
            ).fetchone()
            sequence = (row[0] if row else 0) + 1
            receipt_digest = self._receipt_digest(
                self._recipient_id, operation_id, resource_id, digest,
                lease.fencing_token, lease.recovery_epoch, "committed", sequence,
            )
            # This table is the test resource's actual state. Its mutation,
            # fence advancement and idempotency receipt share one transaction.
            self._db.execute(
                "INSERT INTO recipient_resources(resource_id,value,commit_sequence) "
                "VALUES(?,?,?) ON CONFLICT(resource_id) DO UPDATE SET "
                "value=excluded.value, commit_sequence=excluded.commit_sequence",
                (resource_id, canonical_payload, sequence),
            )
            self._db.execute(
                "INSERT INTO recipient_fences(resource_id,highest_token,last_operation_id,last_action_digest) "
                "VALUES(?,?,?,?) ON CONFLICT(resource_id) DO UPDATE SET "
                "highest_token=excluded.highest_token, "
                "last_operation_id=excluded.last_operation_id, "
                "last_action_digest=excluded.last_action_digest",
                (resource_id, lease.fencing_token, operation_id, digest),
            )
            self._db.execute(
                "INSERT INTO recipient_operations(operation_id,resource_id,action_digest,"
                "fencing_token,recovery_epoch,outcome,commit_sequence,receipt_digest) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (operation_id, resource_id, digest, lease.fencing_token,
                 lease.recovery_epoch, "committed", sequence, receipt_digest),
            )
            self._db.execute("COMMIT")
            return RecipientEffectReceipt(
                self._recipient_id, operation_id, resource_id, digest,
                lease.fencing_token, lease.recovery_epoch, "committed",
                sequence, receipt_digest,
            )
        except BaseException:
            if self._db.in_transaction:
                self._db.execute("ROLLBACK")
            raise

    @_serialize_recipient_connection
    def read_resource(self, resource_id: str) -> tuple[bytes, int] | None:
        self._ensure_open()
        row = self._db.execute(
            "SELECT value, commit_sequence FROM recipient_resources WHERE resource_id=?",
            (resource_id,),
        ).fetchone()
        return None if row is None else (row[0], row[1])

    @_serialize_recipient_connection
    def highest_fence(self, resource_id: str) -> int | None:
        self._ensure_open()
        row = self._db.execute(
            "SELECT highest_token FROM recipient_fences WHERE resource_id=?",
            (resource_id,),
        ).fetchone()
        return None if row is None else row[0]

    @_serialize_recipient_connection
    def close(self) -> None:
        if not self._closed:
            self._db.close()
            self._closed = True
