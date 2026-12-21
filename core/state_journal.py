"""Durable, crash-recoverable journal for verified NORYX7 state commits.

The journal stores canonical state snapshots and identity metadata. State
payloads are encrypted only when a caller supplies an AuthenticatedCipher and
stable key ID; legacy callers without them retain plaintext compatibility.
SQLite provides transactional durability; the application remains responsible
for key custody and OS/filesystem protections.
"""
from __future__ import annotations

from dataclasses import asdict
import base64
import hashlib
import json
from contextlib import nullcontext
import sqlite3
from threading import RLock
from typing import Any

from .state import NORYXState, StateCommit
from .crypto import AuthenticatedCipher, EncryptedEnvelope
from .canonical_digest import canonical_json_bytes
from .key_lifecycle import KeyLifecycle

from .sqlite_utils import enable_wal


def _reject_nonfinite_json_constant(value: str):
    raise ValueError("non_finite_json_constant")


def _reject_duplicate_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_object_key")
        result[key] = value
    return result


class StateJournal:
    """Append-only durable commit journal with replay and tamper checks."""

    SCHEMA_VERSION = 1

    def __init__(self, path: str, *, max_commits: int = 10_000, cipher: AuthenticatedCipher | None = None, key_id: str | None = None, require_encryption: bool = False, key_lifecycle: KeyLifecycle | None = None) -> None:
        if type(path) is not str or not path.strip():
            raise ValueError("journal_path_required")
        if path == ":memory:":
            raise ValueError("journal_path_must_be_durable")
        try:
            if len(path.encode("utf-8")) > 4096:
                raise ValueError("journal_path_invalid")
        except UnicodeEncodeError:
            raise ValueError("journal_path_invalid_unicode") from None
        if type(max_commits) is not int or max_commits < 1:
            raise ValueError("max_commits_must_be_positive")
        if type(require_encryption) is not bool:
            raise ValueError("invalid_state_journal_encryption_policy")
        if require_encryption and (cipher is None or key_id is None):
            raise ValueError("state_journal_encryption_required")
        if key_lifecycle is not None and cipher is None:
            raise ValueError("key_lifecycle_requires_encrypted_state_journal")
        if (cipher is None) != (key_id is None):
            raise ValueError("state_journal_cipher_and_key_id_required_together")
        if cipher is not None and not isinstance(cipher, AuthenticatedCipher):
            raise TypeError("invalid_state_journal_cipher")
        if key_id is not None:
            if type(key_id) is not str or not key_id.strip():
                raise ValueError("invalid_state_journal_key_id")
            try:
                if len(key_id.encode("utf-8")) > 256:
                    raise ValueError("invalid_state_journal_key_id")
            except UnicodeEncodeError:
                raise ValueError("invalid_state_journal_key_id") from None
        if key_lifecycle is not None and type(key_lifecycle) is not KeyLifecycle:
            raise TypeError("invalid_state_journal_key_lifecycle")
        if key_lifecycle is not None and cipher is None:
            raise ValueError("key_lifecycle_requires_encrypted_state_journal")
        self.path = path
        self.max_commits = max_commits
        self._cipher = cipher
        self._key_id = key_id
        self._require_encryption = require_encryption
        self._key_lifecycle = key_lifecycle
        self._lock = RLock()
        self._closed = False
        self._db = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)
        enable_wal(self._db)
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS state_commits ("
            "execution_id TEXT PRIMARY KEY, task_id TEXT NOT NULL, state_json TEXT NOT NULL, "
            "verification_stage TEXT NOT NULL, sequence INTEGER NOT NULL UNIQUE, "
            "principal_id TEXT NOT NULL, principal_key_fingerprint TEXT NOT NULL, "
            "record_digest TEXT NOT NULL, schema_version INTEGER NOT NULL)"
        )

    @property
    def encrypted(self) -> bool:
        """Whether persisted state payloads are protected by authenticated encryption."""
        return self._cipher is not None

    @property
    def key_lifecycle_configured(self) -> bool:
        """Whether new journal writes are gated by the configured key lifecycle."""
        return self._key_lifecycle is not None

    @staticmethod
    def _canonical(commit: StateCommit) -> str:
        payload: dict[str, Any] = {
            "execution_id": commit.execution_id,
            "task_id": commit.task_id,
            "state": asdict(commit.state),
            "verification_stage": commit.verification_stage,
            "sequence": commit.sequence,
            "principal_id": commit.principal_id,
            "principal_key_fingerprint": commit.principal_key_fingerprint,
        }
        return canonical_json_bytes(payload).decode("utf-8")

    @classmethod
    def _digest(cls, commit: StateCommit) -> str:
        return hashlib.sha256(cls._canonical(commit).encode("utf-8")).hexdigest()

    @staticmethod
    def _state_aad(
        execution_id: str, task_id: str, verification_stage: str, sequence: int,
        principal_id: str, principal_key_fingerprint: str,
    ) -> bytes:
        metadata = {
            "execution_id": execution_id,
            "task_id": task_id,
            "verification_stage": verification_stage,
            "sequence": sequence,
            "principal_id": principal_id,
            "principal_key_fingerprint": principal_key_fingerprint,
        }
        return (
            b"noryx7/state-journal/v1/"
            + json.dumps(metadata, sort_keys=True, separators=(",", ":")).encode("utf-8")
        )

    def _serialize_state(self, commit: StateCommit) -> str:
        plaintext = canonical_json_bytes(asdict(commit.state))
        if self._cipher is None:
            return plaintext.decode("utf-8")
        if self._key_lifecycle is not None:
            # A revoked or retiring key may still be needed to recover older
            # records, but it must not protect new durable state commits.
            self._key_lifecycle.require_active(self._key_id)
        aad = self._state_aad(
            commit.execution_id, commit.task_id, commit.verification_stage,
            commit.sequence, commit.principal_id, commit.principal_key_fingerprint,
        )
        envelope = self._cipher.encrypt(plaintext, key_id=self._key_id, aad=aad)
        if (
            type(envelope) is not EncryptedEnvelope
            or not envelope.is_well_formed()
            or envelope.key_id != self._key_id
            or envelope.aad != aad
        ):
            raise RuntimeError("state_journal_encryption_envelope_invalid")
        return json.dumps({
            "__noryx7_encrypted__": True,
            "key_id": envelope.key_id,
            "nonce": base64.b64encode(envelope.nonce).decode("ascii"),
            "ciphertext": base64.b64encode(envelope.ciphertext).decode("ascii"),
            "aad": base64.b64encode(envelope.aad).decode("ascii"),
            "version": envelope.version,
            "algorithm": envelope.algorithm,
            "key_version": envelope.key_version,
        }, sort_keys=True, separators=(",", ":"))

    def _deserialize_state(
        self, execution_id: str, task_id: str, verification_stage: str,
        sequence: int, principal_id: str, fingerprint: str, state_json: str,
    ) -> NORYXState:
        try:
            payload = json.loads(state_json, parse_constant=_reject_nonfinite_json_constant, object_pairs_hook=_reject_duplicate_json_object)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise RuntimeError("invalid_state_journal_payload") from exc
        encrypted_payload = (
            type(payload) is dict
            and payload.get("__noryx7_encrypted__") is True
        )
        # Supplying a cipher is an explicit encrypted-storage configuration.
        # Do not let a plaintext row downgrade that configuration merely
        # because the stricter protected-profile flag was not also enabled.
        if (self._require_encryption or self._cipher is not None) and not encrypted_payload:
            raise RuntimeError("state_journal_plaintext_record_forbidden")
        if encrypted_payload:
            if self._cipher is None:
                raise RuntimeError("state_journal_decryption_key_required")
            try:
                envelope = EncryptedEnvelope(
                    key_id=payload["key_id"],
                    nonce=base64.b64decode(payload["nonce"], validate=True),
                    ciphertext=base64.b64decode(payload["ciphertext"], validate=True),
                    aad=base64.b64decode(payload["aad"], validate=True),
                    version=payload["version"],
                    algorithm=payload["algorithm"],
                    key_version=payload.get("key_version"),
                )
                if envelope.key_id != self._key_id:
                    raise RuntimeError("state_journal_key_id_mismatch")
                expected_aad = self._state_aad(
                    execution_id, task_id, verification_stage, sequence, principal_id, fingerprint
                )
                if envelope.aad != expected_aad:
                    raise RuntimeError("state_journal_identity_binding_failed")
                payload = json.loads(
                    self._cipher.decrypt(envelope).decode("utf-8"),
                    parse_constant=_reject_nonfinite_json_constant,
                    object_pairs_hook=_reject_duplicate_json_object,
                )
            except RuntimeError:
                raise
            except Exception as exc:
                raise RuntimeError("state_journal_decryption_failed") from exc
        if not isinstance(payload, dict):
            raise RuntimeError("invalid_state_journal_payload")
        try:
            return NORYXState(**payload)
        except (TypeError, ValueError) as exc:
            raise RuntimeError("invalid_state_journal_state") from exc

    def _from_row(self, row: tuple[Any, ...]) -> StateCommit:
        try:
            if type(row) is not tuple or len(row) != 9:
                raise ValueError
            (
                execution_id, task_id, state_json, verification_stage, sequence,
                principal_id, fingerprint, digest, schema,
            ) = row
            text_fields = (
                (execution_id, 256), (task_id, 256), (state_json, None),
                (verification_stage, 64), (principal_id, 256),
                (fingerprint, 64), (digest, 64),
            )
            for value, max_bytes in text_fields:
                if type(value) is not str or not value:
                    raise ValueError
                encoded = value.encode("utf-8")
                if max_bytes is not None and len(encoded) > max_bytes:
                    raise ValueError
            if (
                type(sequence) is not int or sequence < 1
                or type(schema) is not int
                or type(fingerprint) is not str or len(fingerprint) != 64
                or any(char not in "0123456789abcdef" for char in fingerprint)
                or type(digest) is not str or len(digest) != 64
                or any(char not in "0123456789abcdef" for char in digest)
                or verification_stage != "runtime_result"
            ):
                raise ValueError
        except (TypeError, ValueError, UnicodeError):
            raise RuntimeError("persisted_state_commit_malformed") from None
        if schema != self.SCHEMA_VERSION:
            raise RuntimeError("unsupported_journal_schema")
        state = self._deserialize_state(
            execution_id, task_id, verification_stage, sequence, principal_id, fingerprint, state_json
        )
        commit = StateCommit(execution_id, task_id, state, verification_stage, sequence, principal_id, fingerprint)
        if self._digest(commit) != digest:
            raise RuntimeError("state_journal_integrity_failure")
        return commit

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("state_journal_closed")

    def append(self, commit: StateCommit) -> None:
        if type(commit) is not StateCommit:
            raise TypeError("state_commit_required")
        key_guard = (
            self._key_lifecycle.active_key_guard(self._key_id)
            if self._key_lifecycle is not None else nullcontext()
        )
        with self._lock, key_guard:
            self._ensure_open()
            # Lock before reading constraints to prevent cross-process check/insert races.
            # When a caller already owns a transaction, append participates in
            # that transaction and leaves its commit/rollback decision to the caller.
            owns_transaction = not self._db.in_transaction
            if owns_transaction:
                self._db.execute("BEGIN IMMEDIATE")
            try:
                # Refuse to append onto a journal whose existing records are
                # malformed, tampered, or non-contiguous. This check runs under
                # the same SQLite write transaction as the append.
                self.recover()
                if self._db.execute(
                    "SELECT 1 FROM state_commits WHERE execution_id=?", (commit.execution_id,)
                ).fetchone():
                    raise PermissionError("execution_already_journaled")
                count = self._db.execute("SELECT COUNT(*) FROM state_commits").fetchone()[0]
                if count >= self.max_commits:
                    raise MemoryError("journal_capacity_exceeded")
                highest = self._db.execute(
                    "SELECT COALESCE(MAX(sequence), 0) FROM state_commits"
                ).fetchone()[0]
                if commit.sequence != highest + 1:
                    raise RuntimeError("state_journal_sequence_conflict")
                digest = self._digest(commit)
                state_json = self._serialize_state(commit)
                self._db.execute(
                    "INSERT INTO state_commits VALUES (?,?,?,?,?,?,?,?,?)",
                    (commit.execution_id, commit.task_id, state_json, commit.verification_stage,
                     commit.sequence, commit.principal_id, commit.principal_key_fingerprint,
                     digest, self.SCHEMA_VERSION),
                )
                if owns_transaction:
                    self._db.execute("COMMIT")
            except BaseException:
                if owns_transaction and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def get(self, execution_id: str) -> StateCommit | None:
        with self._lock:
            self._ensure_open()
            # A point lookup must not bless one intact row while another row
            # makes the append-only journal globally inconsistent. Keep the
            # full-chain check and selected read in one SQLite read snapshot.
            owns_transaction = not self._db.in_transaction
            if owns_transaction:
                self._db.execute("BEGIN")
            try:
                self.recover()
                row = self._db.execute(
                    "SELECT execution_id,task_id,state_json,verification_stage,sequence,principal_id,principal_key_fingerprint,record_digest,schema_version "
                    "FROM state_commits WHERE execution_id=?", (execution_id,)
                ).fetchone()
                commit = None if row is None else self._from_row(row)
                if owns_transaction:
                    self._db.execute("COMMIT")
                return commit
            except BaseException:
                if owns_transaction and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def recover(self) -> dict[str, StateCommit]:
        with self._lock:
            self._ensure_open()
            # Standalone recovery must validate one consistent database snapshot.
            # append() and get() already own a transaction and reuse that snapshot.
            owns_transaction = not self._db.in_transaction
            if owns_transaction:
                self._db.execute("BEGIN")
            try:
                rows = self._db.execute(
                    "SELECT execution_id,task_id,state_json,verification_stage,sequence,principal_id,principal_key_fingerprint,record_digest,schema_version "
                    "FROM state_commits ORDER BY sequence"
                ).fetchall()
                commits = [self._from_row(row) for row in rows]
                expected = 1
                for commit in commits:
                    if commit.sequence != expected:
                        raise RuntimeError("state_journal_sequence_gap")
                    expected += 1
                result = {commit.execution_id: commit for commit in commits}
                if owns_transaction:
                    self._db.execute("COMMIT")
                return result
            except BaseException:
                if owns_transaction and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._db.close()
                self._closed = True

    def __enter__(self) -> "StateJournal":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
