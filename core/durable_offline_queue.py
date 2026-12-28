"""Durable encrypted SQLite outbox for offline execution reconciliation.

Records enter as PREPARED and become sync-visible only after the caller
confirms its authoritative state commit. A restart never promotes PREPARED
records implicitly; callers must reconcile them against the StateJournal.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from typing import Protocol

from .offline import (
    MAX_QUEUE_ITEMS,
    MAX_PAYLOAD_BYTES,
    OfflineConflictError,
    OfflineDeniedError,
    OfflineExecution,
    _OFFLINE_RECONCILIATION_AUTHORITY,
    _OFFLINE_ACKNOWLEDGEMENT_AUTHORITY,
    SyncEnvelope,
    _bounded,
    _digest,
)
from .sqlite_utils import enable_wal


class DurableOfflineCipher(Protocol):
    def encrypt(self, plaintext: bytes, *, aad: bytes) -> bytes: ...
    def decrypt(self, ciphertext: bytes, *, aad: bytes) -> bytes: ...


class DurableOfflineSyncQueue:
    """SQLite-backed encrypted outbox with explicit commit reconciliation.

    Only execution_id, sequence, status and ciphertext metadata remain
    queryable in SQLite. Execution metadata and payload are encrypted together.
    PREPARED rows are never returned by snapshot() and cannot be acknowledged.
    """

    PREPARED = "prepared"
    COMMITTED = "committed"

    def __init__(
        self,
        path: str,
        cipher: DurableOfflineCipher,
        *,
        max_items: int = MAX_QUEUE_ITEMS,
    ) -> None:
        if type(path) is not str or not path.strip() or path == ":memory:":
            raise ValueError("durable_offline_queue_path_required")
        try:
            if len(path.encode("utf-8")) > 4096:
                raise ValueError("durable_offline_queue_path_invalid")
        except UnicodeEncodeError:
            raise ValueError("durable_offline_queue_path_invalid_unicode") from None
        if not callable(getattr(cipher, "encrypt", None)) or not callable(getattr(cipher, "decrypt", None)):
            raise TypeError("offline_authenticated_cipher_required")
        if type(max_items) is not int or not 1 <= max_items <= MAX_QUEUE_ITEMS:
            raise ValueError("invalid_max_items")
        self._cipher = cipher
        self._max_items = max_items
        self._lock = threading.RLock()
        self._closed = False
        self._db = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)
        enable_wal(self._db)
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS offline_outbox_meta ("
            "singleton INTEGER PRIMARY KEY CHECK(singleton=1), next_sequence INTEGER NOT NULL CHECK(next_sequence>=1))"
        )
        self._db.execute(
            "INSERT OR IGNORE INTO offline_outbox_meta(singleton,next_sequence) VALUES (1,1)"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS offline_outbox ("
            "execution_id TEXT PRIMARY KEY, sequence INTEGER NOT NULL UNIQUE, "
            "ciphertext BLOB NOT NULL, record_digest TEXT NOT NULL, "
            "status TEXT NOT NULL CHECK(status IN ('prepared','committed')))"
        )
        self._validate_rows()

    @staticmethod
    def _aad(execution_id: str, sequence: int) -> bytes:
        return f"noryx7/offline-sync/v2/{execution_id}/{sequence}".encode("utf-8")

    @staticmethod
    def _serialize(execution: OfflineExecution, payload: bytes) -> bytes:
        body = {
            "execution": {
                "execution_id": execution.execution_id,
                "principal_id": execution.principal_id,
                "operation": execution.operation,
                "capability": execution.capability,
                "payload_digest": execution.payload_digest,
                "base_state_version": execution.base_state_version,
            },
            "payload": payload.hex(),
        }
        return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    def _deserialize(self, execution_id: str, sequence: int, ciphertext: bytes, record_digest: str) -> tuple[OfflineExecution, bytes]:
        if type(ciphertext) is not bytes or not ciphertext or _digest(ciphertext) != record_digest:
            raise OfflineDeniedError("offline_record_integrity_failed")
        try:
            plaintext = self._cipher.decrypt(ciphertext, aad=self._aad(execution_id, sequence))
            if type(plaintext) is not bytes or not plaintext or len(plaintext) > MAX_PAYLOAD_BYTES * 3:
                raise ValueError
            body = json.loads(plaintext.decode("utf-8"))
            if type(body) is not dict or set(body) != {"execution", "payload"}:
                raise ValueError
            raw = body["execution"]
            if type(raw) is not dict or set(raw) != {
                "execution_id", "principal_id", "operation", "capability",
                "payload_digest", "base_state_version",
            }:
                raise ValueError
            execution = OfflineExecution(**raw)
            payload = bytes.fromhex(body["payload"])
            if execution.execution_id != execution_id or not payload or len(payload) > MAX_PAYLOAD_BYTES:
                raise ValueError
            if _digest(payload) != execution.payload_digest:
                raise ValueError
            return execution, payload
        except OfflineDeniedError:
            raise
        except Exception as exc:
            raise OfflineDeniedError("offline_payload_integrity_failed") from exc

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("offline_queue_closed")

    def _validate_rows(self) -> None:
        # Capture a consistent SQLite snapshot, then release both the queue
        # lock and transaction before invoking the authenticated cipher.
        with self._lock:
            self._ensure_open()
            self._db.execute("BEGIN")
            try:
                rows = self._db.execute(
                    "SELECT execution_id,sequence,ciphertext,record_digest,status "
                    "FROM offline_outbox ORDER BY sequence"
                ).fetchall()
                next_sequence = self._db.execute(
                    "SELECT next_sequence FROM offline_outbox_meta WHERE singleton=1"
                ).fetchone()
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

        captured = tuple(
            (row[0], row[1], bytes(row[2]), row[3], row[4])
            for row in rows
        )
        if len(captured) > self._max_items:
            raise MemoryError("offline_sync_queue_capacity_exceeded")
        previous = 0
        for execution_id, sequence, ciphertext, record_digest, status in captured:
            if type(execution_id) is not str or type(sequence) is not int or sequence <= previous:
                raise OfflineDeniedError("offline_queue_sequence_invalid")
            if status not in (self.PREPARED, self.COMMITTED):
                raise OfflineDeniedError("offline_queue_status_invalid")
            self._deserialize(execution_id, sequence, ciphertext, record_digest)
            previous = sequence
        if (
            next_sequence is None or type(next_sequence[0]) is not int
            or next_sequence[0] <= previous
        ):
            raise OfflineDeniedError("offline_queue_sequence_invalid")

        # Another queue instance may have changed the database while the
        # cipher was running. Fail closed rather than accepting a mixed view.
        with self._lock:
            self._ensure_open()
            current_rows = self._db.execute(
                "SELECT execution_id,sequence,ciphertext,record_digest,status "
                "FROM offline_outbox ORDER BY sequence"
            ).fetchall()
            current = tuple(
                (row[0], row[1], bytes(row[2]), row[3], row[4])
                for row in current_rows
            )
            current_next_sequence = self._db.execute(
                "SELECT next_sequence FROM offline_outbox_meta WHERE singleton=1"
            ).fetchone()
            if current != captured or current_next_sequence != next_sequence:
                raise OfflineConflictError("offline_queue_changed_during_validation")

    def enqueue(self, execution: OfflineExecution, payload: bytes) -> SyncEnvelope:
        if type(execution) is not OfflineExecution:
            raise TypeError("offline_execution_required")
        if type(payload) is not bytes or not 0 < len(payload) <= MAX_PAYLOAD_BYTES:
            raise ValueError("invalid_payload")
        if _digest(payload) != execution.payload_digest:
            raise OfflineDeniedError("offline_payload_mismatch")
        # Reserve a monotonic sequence in a short SQLite transaction, then
        # invoke the authenticated cipher outside both the DB transaction and
        # queue lock. A failed encryption may leave a harmless sequence gap.
        with self._lock:
            self._ensure_open()
            self._db.execute("BEGIN IMMEDIATE")
            try:
                existing = self._db.execute(
                    "SELECT sequence,ciphertext,record_digest FROM offline_outbox WHERE execution_id=?",
                    (execution.execution_id,),
                ).fetchone()
                if existing is None:
                    count = self._db.execute("SELECT COUNT(*) FROM offline_outbox").fetchone()[0]
                    if count >= self._max_items:
                        raise OfflineDeniedError("offline_sync_queue_full")
                    sequence = self._db.execute(
                        "SELECT next_sequence FROM offline_outbox_meta WHERE singleton=1"
                    ).fetchone()[0]
                    self._db.execute(
                        "UPDATE offline_outbox_meta SET next_sequence=? WHERE singleton=1",
                        (sequence + 1,),
                    )
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

        if existing is not None:
            old_execution, old_payload = self._deserialize(
                execution.execution_id, existing[0], bytes(existing[1]), existing[2]
            )
            if old_execution != execution or old_payload != payload:
                raise OfflineConflictError("identity_conflict")
            return SyncEnvelope(execution, bytes(existing[1]), existing[2], existing[0])

        encrypted = self._cipher.encrypt(
            self._serialize(execution, payload),
            aad=self._aad(execution.execution_id, sequence),
        )
        if type(encrypted) is not bytes or not encrypted:
            raise OfflineDeniedError("encryption_required")
        digest = _digest(encrypted)

        # A second queue instance may have inserted the same execution while
        # encryption ran. Resolve that race without calling the cipher under
        # SQLite's write lock; the reserved sequence is allowed to be unused.
        with self._lock:
            self._ensure_open()
            self._db.execute("BEGIN IMMEDIATE")
            try:
                existing = self._db.execute(
                    "SELECT sequence,ciphertext,record_digest FROM offline_outbox WHERE execution_id=?",
                    (execution.execution_id,),
                ).fetchone()
                if existing is None:
                    count = self._db.execute("SELECT COUNT(*) FROM offline_outbox").fetchone()[0]
                    if count >= self._max_items:
                        raise OfflineDeniedError("offline_sync_queue_full")
                    self._db.execute(
                        "INSERT INTO offline_outbox VALUES (?,?,?,?,?)",
                        (execution.execution_id, sequence, encrypted, digest, self.PREPARED),
                    )
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

        if existing is not None:
            old_execution, old_payload = self._deserialize(
                execution.execution_id, existing[0], bytes(existing[1]), existing[2]
            )
            if old_execution != execution or old_payload != payload:
                raise OfflineConflictError("identity_conflict")
            return SyncEnvelope(execution, bytes(existing[1]), existing[2], existing[0])
        return SyncEnvelope(execution, encrypted, digest, sequence)

    def mark_committed(self, execution_id: str, *, _authority=None) -> None:
        if _authority is not _OFFLINE_RECONCILIATION_AUTHORITY:
            raise PermissionError("offline_commit_requires_authoritative_runtime")
        _bounded(execution_id, "execution_id")
        with self._lock:
            self._ensure_open()
            cursor = self._db.execute(
                "UPDATE offline_outbox SET status=? WHERE execution_id=? AND status=?",
                (self.COMMITTED, execution_id, self.PREPARED),
            )
            if cursor.rowcount == 0:
                row = self._db.execute(
                    "SELECT status FROM offline_outbox WHERE execution_id=?", (execution_id,)
                ).fetchone()
                if row is None:
                    raise KeyError(execution_id)
                if row[0] != self.COMMITTED:
                    raise OfflineConflictError("offline_commit_state_conflict")

    def prepared_execution_ids(self) -> tuple[str, ...]:
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(
                "SELECT execution_id FROM offline_outbox WHERE status=? ORDER BY sequence",
                (self.PREPARED,),
            ).fetchall()
            return tuple(row[0] for row in rows)

    def prepared_execution(self, execution_id: str) -> OfflineExecution | None:
        _bounded(execution_id, "execution_id")
        with self._lock:
            self._ensure_open()
            row = self._db.execute(
                "SELECT sequence,ciphertext,record_digest,status "
                "FROM offline_outbox WHERE execution_id=?",
                (execution_id,),
            ).fetchone()
            if row is None or row[3] != self.PREPARED:
                return None
            sequence, ciphertext, record_digest = row[0], bytes(row[1]), row[2]

        # Authenticated decryption is a composition callback. Run it outside
        # the queue lock, then revalidate the exact row before returning data.
        execution, _payload = self._deserialize(
            execution_id, sequence, ciphertext, record_digest,
        )
        if type(execution) is not OfflineExecution:
            raise OfflineDeniedError("offline_prepared_execution_malformed")
        with self._lock:
            self._ensure_open()
            current = self._db.execute(
                "SELECT sequence,record_digest,status FROM offline_outbox WHERE execution_id=?",
                (execution_id,),
            ).fetchone()
            if (
                current is None or current[0] != sequence
                or current[1] != record_digest or current[2] != self.PREPARED
            ):
                raise OfflineConflictError("offline_prepared_record_changed_during_decryption")
        return execution

    def reconcile(self, *, committed: set[str], not_committed: set[str], _authority=None) -> dict[str, int]:
        """Resolve PREPARED rows only when called by OfflineRuntime after journal lookup."""
        if _authority is not _OFFLINE_RECONCILIATION_AUTHORITY:
            raise PermissionError("offline_reconciliation_requires_authoritative_runtime")
        if type(committed) is not set or type(not_committed) is not set or committed & not_committed:
            raise ValueError("invalid_offline_reconciliation_sets")
        for item in committed | not_committed:
            _bounded(item, "execution_id")
        promoted = discarded = 0
        with self._lock:
            self._ensure_open()
            self._db.execute("BEGIN IMMEDIATE")
            try:
                for execution_id in committed:
                    cursor = self._db.execute(
                        "UPDATE offline_outbox SET status=? WHERE execution_id=? AND status=?",
                        (self.COMMITTED, execution_id, self.PREPARED),
                    )
                    promoted += cursor.rowcount
                for execution_id in not_committed:
                    cursor = self._db.execute(
                        "DELETE FROM offline_outbox WHERE execution_id=? AND status=?",
                        (execution_id, self.PREPARED),
                    )
                    discarded += cursor.rowcount
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
        return {"promoted": promoted, "discarded": discarded}

    def decrypt(self, execution_id: str) -> bytes:
        _bounded(execution_id, "execution_id")
        with self._lock:
            self._ensure_open()
            row = self._db.execute(
                "SELECT sequence,ciphertext,record_digest,status "
                "FROM offline_outbox WHERE execution_id=?",
                (execution_id,),
            ).fetchone()
            if row is None:
                raise KeyError(execution_id)
            sequence, ciphertext, record_digest, status = (
                row[0], bytes(row[1]), row[2], row[3],
            )

        # Cipher callbacks are composition code: never invoke them while the
        # queue lock is held. Re-read the exact row before returning plaintext.
        _execution, payload = self._deserialize(
            execution_id, sequence, ciphertext, record_digest,
        )
        with self._lock:
            self._ensure_open()
            current = self._db.execute(
                "SELECT sequence,ciphertext,record_digest,status "
                "FROM offline_outbox WHERE execution_id=?",
                (execution_id,),
            ).fetchone()
            if (
                current is None
                or current[0] != sequence
                or bytes(current[1]) != ciphertext
                or current[2] != record_digest
                or current[3] != status
            ):
                raise OfflineConflictError("offline_record_changed_during_decryption")
        return payload

    def snapshot(self) -> tuple[SyncEnvelope, ...]:
        with self._lock:
            self._ensure_open()
            rows = self._db.execute(
                "SELECT execution_id,sequence,ciphertext,record_digest FROM offline_outbox "
                "WHERE status=? ORDER BY sequence", (self.COMMITTED,)
            ).fetchall()
            captured = tuple(
                (execution_id, sequence, bytes(ciphertext), digest)
                for execution_id, sequence, ciphertext, digest in rows
            )

        # Decrypt every committed row outside the queue lock. The snapshot is
        # returned only if the committed row set is still byte-for-byte stable.
        result = []
        for execution_id, sequence, ciphertext, digest in captured:
            execution, _ = self._deserialize(
                execution_id, sequence, ciphertext, digest,
            )
            result.append(SyncEnvelope(execution, ciphertext, digest, sequence))

        with self._lock:
            self._ensure_open()
            current_rows = self._db.execute(
                "SELECT execution_id,sequence,ciphertext,record_digest FROM offline_outbox "
                "WHERE status=? ORDER BY sequence", (self.COMMITTED,)
            ).fetchall()
            current = tuple(
                (execution_id, sequence, bytes(ciphertext), digest)
                for execution_id, sequence, ciphertext, digest in current_rows
            )
            if current != captured:
                raise OfflineConflictError("offline_snapshot_changed_during_decryption")
        return tuple(result)

    def acknowledge(self, execution_id: str, *, _authority=None) -> None:
        if _authority is not _OFFLINE_ACKNOWLEDGEMENT_AUTHORITY:
            raise PermissionError("offline_acknowledgement_requires_runtime_authority")
        _bounded(execution_id, "execution_id")
        with self._lock:
            self._ensure_open()
            cursor = self._db.execute(
                "DELETE FROM offline_outbox WHERE execution_id=? AND status=?",
                (execution_id, self.COMMITTED),
            )
            if cursor.rowcount == 0:
                row = self._db.execute(
                    "SELECT status FROM offline_outbox WHERE execution_id=?", (execution_id,)
                ).fetchone()
                if row is None:
                    return
                raise OfflineConflictError("offline_prepared_record_cannot_be_acknowledged")

    def __len__(self) -> int:
        with self._lock:
            self._ensure_open()
            return self._db.execute("SELECT COUNT(*) FROM offline_outbox").fetchone()[0]

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._db.close()
                self._closed = True

    def __enter__(self) -> "DurableOfflineSyncQueue":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
