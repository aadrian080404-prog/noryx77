"""Explicit key lifecycle state machine for production key boundaries.

Key material remains outside NORYX7. The lifecycle manager tracks identity and
policy metadata only; an external KMS/HSM remains responsible for key material.
SQLite mode persists lifecycle metadata but is not a KMS/HSM or key custody system.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import sqlite3
from threading import RLock
from contextlib import contextmanager

from .sqlite_utils import enable_wal


class KeyState(str, Enum):
    ACTIVE = "active"
    RETIRING = "retiring"
    REVOKED = "revoked"


@dataclass(frozen=True)
class KeyRecord:
    key_id: str
    version: int
    state: KeyState


class ExternalKeyBoundary:
    """Interface implemented by a KMS/HSM adapter; never stores raw keys here."""

    def get_key(self, key_id: str, version: int) -> bytes:
        raise NotImplementedError


class KeyLifecycle:
    """Fail-closed lifecycle metadata with optional durable SQLite backing."""

    def __init__(self, *, sqlite_path: str | None = None) -> None:
        if sqlite_path is not None:
            if type(sqlite_path) is not str or not sqlite_path.strip() or sqlite_path == ":memory:":
                raise ValueError("durable_key_lifecycle_path_required")
            try:
                path_length = len(sqlite_path.encode("utf-8"))
            except UnicodeEncodeError:
                raise ValueError("durable_key_lifecycle_path_invalid_unicode") from None
            if path_length > 4096:
                raise ValueError("durable_key_lifecycle_path_invalid")
        self._records: dict[str, KeyRecord] = {}
        self._history: dict[tuple[str, int], KeyRecord] = {}
        self._lock = RLock()
        self._closed = False
        self._db = None
        if sqlite_path is not None:
            self._db = sqlite3.connect(
                sqlite_path, timeout=30, isolation_level=None, check_same_thread=False,
            )
            enable_wal(self._db)
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS key_lifecycle_records ("
                "key_id TEXT NOT NULL, version INTEGER NOT NULL, state TEXT NOT NULL, "
                "PRIMARY KEY(key_id, version))"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS key_lifecycle_current ("
                "key_id TEXT PRIMARY KEY, current_version INTEGER NOT NULL)"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS key_lifecycle_events ("
                "sequence INTEGER PRIMARY KEY AUTOINCREMENT, key_id TEXT NOT NULL, "
                "version INTEGER NOT NULL, state TEXT NOT NULL, action TEXT NOT NULL, "
                "previous_digest TEXT NOT NULL, event_digest TEXT NOT NULL)"
            )
            orphan = self._db.execute(
                "SELECT 1 FROM key_lifecycle_current c LEFT JOIN key_lifecycle_records r "
                "ON r.key_id=c.key_id AND r.version=c.current_version "
                "WHERE r.key_id IS NULL LIMIT 1"
            ).fetchone()
            if orphan is not None:
                raise RuntimeError("persisted_key_lifecycle_malformed")
            for row in self._db.execute(
                "SELECT key_id, version, state FROM key_lifecycle_records"
            ):
                record = self._record_from_row(row)
                self._history[(record.key_id, record.version)] = record
            for row in self._db.execute(
                "SELECT r.key_id, r.version, r.state FROM key_lifecycle_current c "
                "JOIN key_lifecycle_records r ON r.key_id=c.key_id AND r.version=c.current_version"
            ):
                record = self._record_from_row(row)
                self._records[record.key_id] = record
            if self._db.execute("SELECT 1 FROM key_lifecycle_events LIMIT 1").fetchone() is None:
                # A legacy snapshot anchors present metadata; it is not a reconstruction
                # of transitions that occurred before the audit ledger existed.
                for record in sorted(self._history.values(), key=lambda item: (item.key_id, item.version)):
                    self._append_audit_event(record, "legacy_snapshot")
            self._validate_audit_chain()

    @staticmethod
    def _audit_digest(payload: dict[str, object]) -> str:
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(encoded.encode("utf-8", errors="strict")).hexdigest()

    def _append_audit_event(self, record: KeyRecord, action: str) -> None:
        if self._db is None:
            return
        previous = self._db.execute(
            "SELECT event_digest FROM key_lifecycle_events ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        previous_digest = previous[0] if previous else ""
        payload = {
            "key_id": record.key_id, "version": record.version,
            "state": record.state.value, "action": action,
            "previous_digest": previous_digest,
        }
        digest = self._audit_digest(payload)
        self._db.execute(
            "INSERT INTO key_lifecycle_events "
            "(key_id, version, state, action, previous_digest, event_digest) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (record.key_id, record.version, record.state.value, action, previous_digest, digest),
        )

    def _validate_audit_chain(self) -> None:
        if self._db is None:
            return

        # Refresh the complete durable snapshot before comparing it with the
        # append-only event stream. A long-lived instance must not trust stale
        # in-memory history after another process updates the same SQLite file.
        persisted_history = {}
        for row in self._db.execute(
            "SELECT key_id, version, state FROM key_lifecycle_records"
        ):
            record = self._record_from_row(row)
            persisted_history[(record.key_id, record.version)] = record
        persisted_current = {}
        for row in self._db.execute(
            "SELECT r.key_id, r.version, r.state FROM key_lifecycle_current c "
            "JOIN key_lifecycle_records r ON r.key_id=c.key_id AND r.version=c.current_version"
        ):
            record = self._record_from_row(row)
            persisted_current[record.key_id] = record
        current_count = self._db.execute(
            "SELECT COUNT(*) FROM key_lifecycle_current"
        ).fetchone()[0]
        if type(current_count) is not int or len(persisted_current) != current_count:
            raise RuntimeError("persisted_key_lifecycle_malformed")

        previous_digest = ""
        latest = {}
        expected_sequence = 1
        for row in self._db.execute(
            "SELECT sequence, key_id, version, state, action, previous_digest, event_digest "
            "FROM key_lifecycle_events ORDER BY sequence"
        ):
            if type(row) is not tuple or len(row) != 7:
                raise RuntimeError("persisted_key_lifecycle_audit_invalid")
            sequence, key_id, version, state, action, recorded_previous, recorded_digest = row
            if (
                type(sequence) is not int or sequence != expected_sequence
                or type(key_id) is not str or type(version) is not int
                or type(state) is not str or type(action) is not str
                or type(recorded_previous) is not str
                or type(recorded_digest) is not str
            ):
                raise RuntimeError("persisted_key_lifecycle_audit_invalid")
            payload = {
                "key_id": key_id, "version": version, "state": state,
                "action": action, "previous_digest": recorded_previous,
            }
            if (
                recorded_previous != previous_digest
                or recorded_digest != self._audit_digest(payload)
                or action not in {"legacy_snapshot", "register", "rotate_retire", "rotate_activate", "retire", "revoke", "revoke_version"}
            ):
                raise RuntimeError("persisted_key_lifecycle_audit_invalid")
            expected_sequence += 1
            if (
                (action in {"register", "rotate_activate"} and state != "active")
                or (action in {"rotate_retire", "retire"} and state != "retiring")
                or (action == "revoke" and state != "revoked")
            ):
                raise RuntimeError("persisted_key_lifecycle_audit_invalid")
            record = self._record_from_row((key_id, version, state))
            previous_digest = recorded_digest
            latest[(record.key_id, record.version)] = record
        if latest != persisted_history:
            raise RuntimeError("persisted_key_lifecycle_audit_state_mismatch")
        self._history = persisted_history
        self._records = persisted_current

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("key_lifecycle_closed")

    @classmethod
    def _record_from_row(cls, row) -> KeyRecord:
        if type(row) is not tuple or len(row) != 3:
            raise RuntimeError("persisted_key_lifecycle_malformed")
        key_id, version, state = row
        try:
            cls._validate_key_id(key_id)
            if type(version) is not int or version < 1 or type(state) is not str:
                raise ValueError("invalid_persisted_key_record")
            return KeyRecord(key_id, version, KeyState(state))
        except (TypeError, ValueError):
            raise RuntimeError("persisted_key_lifecycle_malformed") from None

    def close(self) -> None:
        with self._lock:
            if self._db is not None and not self._closed:
                self._db.close()
            self._closed = True

    @staticmethod
    def _validate_key_id(key_id: str) -> None:
        if type(key_id) is not str or not key_id.strip():
            raise ValueError("invalid_key_id")
        try:
            encoded_length = len(key_id.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError("invalid_key_id") from None
        if encoded_length > 256:
            raise ValueError("invalid_key_id")

    def _db_current(self, key_id: str) -> KeyRecord | None:
        row = self._db.execute(
            "SELECT r.key_id, r.version, r.state FROM key_lifecycle_current c "
            "JOIN key_lifecycle_records r ON r.key_id=c.key_id AND r.version=c.current_version "
            "WHERE c.key_id=?", (key_id,),
        ).fetchone()
        if row is None:
            return None
        return self._record_from_row(row)

    @contextmanager
    def active_key_guard(self, key_id: str):
        """Serialize protected use against key retirement/revocation.

        Nested guards on the same lifecycle instance reuse the outer transaction.
        This lets a storage layer and its version-aware cipher share one fence
        without opening a second SQLite transaction or releasing the cross-
        process write lock before ciphertext publication.
        """
        self._validate_key_id(key_id)
        with self._lock:
            self._ensure_open()
            if self._db is None:
                record = self._records.get(key_id)
                if record is None:
                    raise KeyError("unknown_key_id")
                if record.state is not KeyState.ACTIVE:
                    raise PermissionError("key_not_active")
                yield record
                if self._records.get(key_id) != record:
                    raise PermissionError("key_lifecycle_changed_during_use")
                return
            owns_transaction = not self._db.in_transaction
            if owns_transaction:
                self._db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_audit_chain()
                record = self._db_current(key_id)
                if record is None:
                    raise KeyError("unknown_key_id")
                if record.state is not KeyState.ACTIVE:
                    raise PermissionError("key_not_active")
                yield record
                if owns_transaction:
                    self._db.execute("ROLLBACK")
            except BaseException:
                if owns_transaction and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    @contextmanager
    def decryption_key_guard(self, key_id: str, version: int):
        """Hold revocation ordering across one exact historical-key use.

        ACTIVE and RETIRING versions may decrypt; REVOKED versions may not.
        SQLite mode uses BEGIN IMMEDIATE so a concurrent process cannot revoke
        the version between authorization, external key retrieval and use.
        """
        self._validate_key_id(key_id)
        if type(version) is not int or version < 1:
            raise ValueError("invalid_key_version")
        with self._lock:
            self._ensure_open()
            if self._db is None:
                record = self._history.get((key_id, version))
                if record is None:
                    raise KeyError("unknown_key_version")
                if record.state is KeyState.REVOKED:
                    raise PermissionError("key_version_revoked")
                yield record
                if self._history.get((key_id, version)) != record:
                    raise PermissionError("key_lifecycle_changed_during_use")
                return
            owns_transaction = not self._db.in_transaction
            if owns_transaction:
                self._db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_audit_chain()
                row = self._db.execute(
                    "SELECT key_id, version, state FROM key_lifecycle_records "
                    "WHERE key_id=? AND version=?", (key_id, version),
                ).fetchone()
                record = self._record_from_row(row) if row is not None else None
                if record is None:
                    raise KeyError("unknown_key_version")
                if record.state is KeyState.REVOKED:
                    raise PermissionError("key_version_revoked")
                yield record
                if owns_transaction:
                    self._db.execute("ROLLBACK")
            except BaseException:
                if owns_transaction and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def register(self, key_id: str, *, version: int = 1) -> KeyRecord:
        self._validate_key_id(key_id)
        if type(version) is not int or version < 1:
            raise ValueError("invalid_key_version")
        with self._lock:
            self._ensure_open()
            if self._db is None:
                if key_id in self._records:
                    raise ValueError("key_id_already_registered")
                record = KeyRecord(key_id, version, KeyState.ACTIVE)
                self._records[key_id] = record
                self._history[(key_id, version)] = record
                return record
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_audit_chain()
                if self._db.execute(
                    "SELECT 1 FROM key_lifecycle_current WHERE key_id=?", (key_id,),
                ).fetchone():
                    raise ValueError("key_id_already_registered")
                record = KeyRecord(key_id, version, KeyState.ACTIVE)
                self._db.execute(
                    "INSERT INTO key_lifecycle_records VALUES (?,?,?)",
                    (key_id, version, record.state.value),
                )
                self._db.execute(
                    "INSERT INTO key_lifecycle_current VALUES (?,?)", (key_id, version),
                )
                self._append_audit_event(record, "register")
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            self._records[key_id] = record
            self._history[(key_id, version)] = record
            return record

    def rotate(self, key_id: str) -> KeyRecord:
        self._validate_key_id(key_id)
        with self._lock:
            self._ensure_open()
            if self._db is None:
                current = self._records.get(key_id)
                if current is None:
                    raise KeyError("unknown_key_id")
                if current.state is KeyState.REVOKED:
                    raise PermissionError("revoked_key_cannot_rotate")
                if current.state is KeyState.RETIRING:
                    raise PermissionError("retiring_key_cannot_reactivate")
                retiring = KeyRecord(key_id, current.version, KeyState.RETIRING)
                record = KeyRecord(key_id, current.version + 1, KeyState.ACTIVE)
                self._history[(key_id, current.version)] = retiring
                self._history[(key_id, record.version)] = record
                self._records[key_id] = record
                return record
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_audit_chain()
                current = self._db_current(key_id)
                if current is None:
                    raise KeyError("unknown_key_id")
                if current.state is KeyState.REVOKED:
                    raise PermissionError("revoked_key_cannot_rotate")
                if current.state is KeyState.RETIRING:
                    raise PermissionError("retiring_key_cannot_reactivate")
                retiring = KeyRecord(key_id, current.version, KeyState.RETIRING)
                record = KeyRecord(key_id, current.version + 1, KeyState.ACTIVE)
                self._db.execute(
                    "UPDATE key_lifecycle_records SET state=? WHERE key_id=? AND version=?",
                    (retiring.state.value, key_id, current.version),
                )
                self._db.execute(
                    "INSERT INTO key_lifecycle_records VALUES (?,?,?)",
                    (key_id, record.version, record.state.value),
                )
                self._db.execute(
                    "UPDATE key_lifecycle_current SET current_version=? WHERE key_id=?",
                    (record.version, key_id),
                )
                self._append_audit_event(retiring, "rotate_retire")
                self._append_audit_event(record, "rotate_activate")
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            self._history[(key_id, current.version)] = retiring
            self._history[(key_id, record.version)] = record
            self._records[key_id] = record
            return record

    def retire(self, key_id: str) -> KeyRecord:
        self._validate_key_id(key_id)
        with self._lock:
            self._ensure_open()
            if self._db is None:
                current = self._records.get(key_id)
                if current is None:
                    raise KeyError("unknown_key_id")
                if current.state is KeyState.REVOKED:
                    raise PermissionError("revoked_key_cannot_retire")
                record = KeyRecord(key_id, current.version, KeyState.RETIRING)
                self._records[key_id] = record
                self._history[(key_id, current.version)] = record
                return record
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_audit_chain()
                current = self._db_current(key_id)
                if current is None:
                    raise KeyError("unknown_key_id")
                if current.state is KeyState.REVOKED:
                    raise PermissionError("revoked_key_cannot_retire")
                record = KeyRecord(key_id, current.version, KeyState.RETIRING)
                self._db.execute(
                    "UPDATE key_lifecycle_records SET state=? WHERE key_id=? AND version=?",
                    (record.state.value, key_id, current.version),
                )
                self._append_audit_event(record, "retire")
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
            self._records[key_id] = record
            self._history[(key_id, current.version)] = record
            return record

    def revoke(self, key_id: str) -> KeyRecord:
        self._validate_key_id(key_id)
        with self._lock:
            self._ensure_open()
            if self._db is None:
                current = self._records.get(key_id)
                if current is None:
                    raise KeyError("unknown_key_id")
                record = KeyRecord(key_id, current.version, KeyState.REVOKED)
                self._records[key_id] = record
                self._history[(key_id, current.version)] = record
                return record
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_audit_chain()
                current = self._db_current(key_id)
                if current is None:
                    raise KeyError("unknown_key_id")
                record = KeyRecord(key_id, current.version, KeyState.REVOKED)
                self._db.execute(
                    "UPDATE key_lifecycle_records SET state=? WHERE key_id=? AND version=?",
                    (record.state.value, key_id, current.version),
                )
                self._append_audit_event(record, "revoke")
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
            self._records[key_id] = record
            self._history[(key_id, current.version)] = record
            return record

    def revoke_version(self, key_id: str, version: int) -> KeyRecord:
        """Revoke one exact version without silently revoking other versions."""
        self._validate_key_id(key_id)
        if type(version) is not int or version < 1:
            raise ValueError("invalid_key_version")
        with self._lock:
            self._ensure_open()
            if self._db is None:
                current = self._history.get((key_id, version))
                if current is None:
                    raise KeyError("unknown_key_version")
                if current.state is KeyState.REVOKED:
                    return current
                revoked = KeyRecord(key_id, version, KeyState.REVOKED)
                self._history[(key_id, version)] = revoked
                latest = self._records.get(key_id)
                if latest is not None and latest.version == version:
                    self._records[key_id] = revoked
                return revoked
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._validate_audit_chain()
                row = self._db.execute(
                    "SELECT key_id, version, state FROM key_lifecycle_records "
                    "WHERE key_id=? AND version=?", (key_id, version),
                ).fetchone()
                if row is None:
                    raise KeyError("unknown_key_version")
                current = self._record_from_row(row)
                if current.state is KeyState.REVOKED:
                    self._db.execute("COMMIT")
                    return current
                revoked = KeyRecord(key_id, version, KeyState.REVOKED)
                self._db.execute(
                    "UPDATE key_lifecycle_records SET state=? WHERE key_id=? AND version=?",
                    (revoked.state.value, key_id, version),
                )
                self._append_audit_event(revoked, "revoke_version")
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
            self._history[(key_id, version)] = revoked
            latest = self._db_current(key_id)
            if latest is not None:
                self._records[key_id] = latest
            return revoked

    def use_active_key(
        self,
        key_id: str,
        boundary: ExternalKeyBoundary,
        operation,
        *,
        min_bytes: int = 16,
        max_bytes: int = 4096,
    ):
        """Run one trusted crypto operation while active-key use is fenced.

        Raw key bytes are scoped to the callback and are never returned by this
        lifecycle API. The callback must not retain or export the material.
        """
        if not isinstance(boundary, ExternalKeyBoundary):
            raise TypeError("external_key_boundary_required")
        if not callable(operation):
            raise TypeError("key_operation_required")
        if type(min_bytes) is not int or type(max_bytes) is not int:
            raise ValueError("invalid_external_key_size_policy")
        if not 1 <= min_bytes <= max_bytes <= 65536:
            raise ValueError("invalid_external_key_size_policy")
        with self.active_key_guard(key_id) as record:
            try:
                material = boundary.get_key(record.key_id, record.version)
            except Exception:
                raise PermissionError("external_key_resolution_failed") from None
            if type(material) is not bytes or not min_bytes <= len(material) <= max_bytes:
                raise PermissionError("external_key_material_invalid")
            return operation(record, material)

    def resolve_active_key(
        self, key_id: str, boundary: ExternalKeyBoundary, *,
        min_bytes: int = 16, max_bytes: int = 4096,
    ) -> tuple[KeyRecord, bytes]:
        """Compatibility tombstone: raw lifecycle key export is forbidden."""
        if not isinstance(boundary, ExternalKeyBoundary):
            raise TypeError("external_key_boundary_required")
        if type(min_bytes) is not int or type(max_bytes) is not int:
            raise ValueError("invalid_external_key_size_policy")
        if not 1 <= min_bytes <= max_bytes <= 65536:
            raise ValueError("invalid_external_key_size_policy")
        raise PermissionError("scoped_key_operation_required")

    def use_decryption_key(
        self,
        key_id: str,
        version: int,
        boundary: ExternalKeyBoundary,
        operation,
        *,
        min_bytes: int = 16,
        max_bytes: int = 4096,
    ):
        """Run one trusted decrypt operation under the exact-version revocation fence."""
        if not isinstance(boundary, ExternalKeyBoundary):
            raise TypeError("external_key_boundary_required")
        if type(version) is not int or version < 1:
            raise ValueError("invalid_key_version")
        if not callable(operation):
            raise TypeError("key_operation_required")
        if type(min_bytes) is not int or type(max_bytes) is not int:
            raise ValueError("invalid_external_key_size_policy")
        if not 1 <= min_bytes <= max_bytes <= 65536:
            raise ValueError("invalid_external_key_size_policy")
        with self.decryption_key_guard(key_id, version) as record:
            try:
                material = boundary.get_key(record.key_id, record.version)
            except Exception:
                raise PermissionError("external_key_resolution_failed") from None
            if type(material) is not bytes or not min_bytes <= len(material) <= max_bytes:
                raise PermissionError("external_key_material_invalid")
            return operation(record, material)

    def resolve_decryption_key(
        self, key_id: str, version: int, boundary: ExternalKeyBoundary, *,
        min_bytes: int = 16, max_bytes: int = 4096,
    ) -> tuple[KeyRecord, bytes]:
        """Compatibility tombstone: raw lifecycle key export is forbidden."""
        if not isinstance(boundary, ExternalKeyBoundary):
            raise TypeError("external_key_boundary_required")
        if type(version) is not int or version < 1:
            raise ValueError("invalid_key_version")
        if type(min_bytes) is not int or type(max_bytes) is not int:
            raise ValueError("invalid_external_key_size_policy")
        if not 1 <= min_bytes <= max_bytes <= 65536:
            raise ValueError("invalid_external_key_size_policy")
        raise PermissionError("scoped_key_operation_required")

    def require_active(self, key_id: str) -> KeyRecord:
        self._validate_key_id(key_id)
        with self._lock:
            self._ensure_open()
            if self._db is None:
                record = self._records.get(key_id)
            else:
                # The audit chain and active-version lookup must share one
                # SQLite snapshot; otherwise a concurrent rotation/revocation
                # could interleave between validation and authorization.
                owns_transaction = not self._db.in_transaction
                if owns_transaction:
                    self._db.execute("BEGIN")
                try:
                    self._validate_audit_chain()
                    record = self._db_current(key_id)
                    if owns_transaction:
                        self._db.execute("COMMIT")
                except BaseException:
                    if owns_transaction and self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise
            if record is None:
                raise KeyError("unknown_key_id")
            self._records[key_id] = record
            if record.state is not KeyState.ACTIVE:
                raise PermissionError("key_not_active")
            return record

    def get_version(self, key_id: str, version: int) -> KeyRecord:
        self._validate_key_id(key_id)
        if type(version) is not int or version < 1:
            raise ValueError("invalid_key_version")
        with self._lock:
            self._ensure_open()
            if self._db is None:
                record = self._history.get((key_id, version))
            else:
                # Audit evidence and the requested version must be read from
                # the same SQLite snapshot, even during concurrent rotation.
                owns_transaction = not self._db.in_transaction
                if owns_transaction:
                    self._db.execute("BEGIN")
                try:
                    self._validate_audit_chain()
                    row = self._db.execute(
                        "SELECT key_id, version, state FROM key_lifecycle_records "
                        "WHERE key_id=? AND version=?", (key_id, version),
                    ).fetchone()
                    record = self._record_from_row(row) if row is not None else None
                    if owns_transaction:
                        self._db.execute("COMMIT")
                except BaseException:
                    if owns_transaction and self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise
            if record is None:
                raise KeyError("unknown_key_version")
            self._history[(key_id, version)] = record
            return record

    def snapshot(self) -> tuple[KeyRecord, ...]:
        """Return the current version of each logical key identifier."""
        with self._lock:
            self._ensure_open()
            if self._db is None:
                return tuple(self._records[key] for key in sorted(self._records))
            owns_transaction = not self._db.in_transaction
            if owns_transaction:
                self._db.execute("BEGIN")
            try:
                self._validate_audit_chain()
                rows = self._db.execute(
                    "SELECT r.key_id, r.version, r.state FROM key_lifecycle_current c "
                    "JOIN key_lifecycle_records r ON r.key_id=c.key_id AND r.version=c.current_version "
                    "ORDER BY r.key_id"
                ).fetchall()
                records = tuple(self._record_from_row(row) for row in rows)
                if owns_transaction:
                    self._db.execute("COMMIT")
            except BaseException:
                if owns_transaction and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
            self._records = {record.key_id: record for record in records}
            return records

    def history(self) -> tuple[KeyRecord, ...]:
        """Return every tracked version, including retired and revoked versions."""
        with self._lock:
            self._ensure_open()
            if self._db is None:
                return tuple(
                    self._history[key]
                    for key in sorted(self._history, key=lambda item: (item[0], item[1]))
                )
            owns_transaction = not self._db.in_transaction
            if owns_transaction:
                self._db.execute("BEGIN")
            try:
                self._validate_audit_chain()
                rows = self._db.execute(
                    "SELECT key_id, version, state FROM key_lifecycle_records ORDER BY key_id, version"
                ).fetchall()
                records = tuple(self._record_from_row(row) for row in rows)
                if owns_transaction:
                    self._db.execute("COMMIT")
            except BaseException:
                if owns_transaction and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
            self._history = {(record.key_id, record.version): record for record in records}
            return records
