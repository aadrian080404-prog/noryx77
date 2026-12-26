"""Ed25519 principal proof primitives with optional durable SQLite state.

Enrollment remains authority-controlled; the HTTP gateway accepts only
pre-enrolled keys and requires durable key and one-time challenge state when
the authenticated session profile is enabled.
"""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
import base64
import hashlib
import json
import secrets
import sqlite3
import threading
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from core.sqlite_utils import enable_wal


_DOMAIN = "noryx7/browser-session-proof/v1"
_PUBLIC_KEY_SIZE = 32
_SIGNATURE_SIZE = 64
_MAX_FIELD_BYTES = 1024


def _text(value: object, field: str) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError(f"{field}_required")
    try:
        encoded_length = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError(f"{field}_invalid_unicode") from None
    if encoded_length > _MAX_FIELD_BYTES:
        raise ValueError(f"{field}_too_long")
    return value


def _durable_sqlite_path(value: object, field: str) -> str:
    if type(value) is not str or not value.strip() or value == ":memory:":
        raise ValueError(f"{field}_required")
    try:
        encoded_length = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError(f"{field}_invalid_unicode") from None
    if encoded_length > 4096:
        raise ValueError(f"{field}_invalid")
    return value


@dataclass(frozen=True, slots=True)
class PrincipalKeyRecord:
    principal_id: str
    key_id: str
    key_version: int
    public_key: bytes
    authority_ref: str

    def is_well_formed(self) -> bool:
        try:
            _text(self.principal_id, "principal_id")
            _text(self.key_id, "key_id")
            _text(self.authority_ref, "authority_ref")
        except (TypeError, ValueError):
            return False
        return (
            type(self.key_version) is int
            and self.key_version > 0
            and type(self.public_key) is bytes
            and len(self.public_key) == _PUBLIC_KEY_SIZE
        )


@dataclass(frozen=True, slots=True)
class PrincipalChallenge:
    challenge_id: str
    nonce: str
    principal_id: str
    key_id: str
    key_version: int
    session_client_id: str | None
    audience: str
    method: str
    target: str
    body_sha256: str
    issued_at: int
    expires_at: int
    statement: bytes


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    """Authority-derived user identity plus the exact request proof it completed.

    This is deliberately distinct from worker AgentIdentity. The request
    bindings let a session issuer validate what was signed instead of treating
    a successful signature as an unscoped login assertion.
    """

    principal_id: str
    key_id: str
    key_version: int
    challenge_id: str
    audience: str
    authenticated_at: int
    session_client_id: str | None = None
    method: str | None = None
    target: str | None = None
    body_sha256: str | None = None
    issued_at: int | None = None
    expires_at: int | None = None

    def is_well_formed(self) -> bool:
        try:
            _text(self.principal_id, "principal_id")
            _text(self.key_id, "key_id")
            _text(self.challenge_id, "challenge_id")
            _text(self.audience, "audience")
            if self.session_client_id is not None:
                _text(self.session_client_id, "session_client_id")
            _text(self.method, "method")
            _text(self.target, "target")
        except (TypeError, ValueError):
            return False
        return (
            type(self.key_version) is int and self.key_version > 0
            and type(self.authenticated_at) is int and self.authenticated_at > 0
            and type(self.issued_at) is int and self.issued_at > 0
            and type(self.expires_at) is int and self.expires_at > self.issued_at
            and type(self.method) is str and self.method.isascii()
            and self.method.isalpha() and self.method.upper() == self.method
            and type(self.target) is str and self.target.startswith("/")
            and not self.target.startswith("//") and "#" not in self.target
            and not any(ord(char) <= 32 or ord(char) == 127 for char in self.target)
            and type(self.body_sha256) is str
            and len(self.body_sha256) == 64
            and all(char in "0123456789abcdef" for char in self.body_sha256)
        )


class PrincipalKeyRegistry:
    """Explicit trust-anchor store; SQLite mode persists public-key enrollment and revocation."""

    def __init__(
        self, *, sqlite_path: str | None = None,
        enrollment_authority_public_key: bytes | None = None,
    ) -> None:
        if enrollment_authority_public_key is not None and (
            type(enrollment_authority_public_key) is not bytes
            or len(enrollment_authority_public_key) != _PUBLIC_KEY_SIZE
        ):
            raise ValueError("invalid_enrollment_authority_public_key")
        self._enrollment_authority_public_key = enrollment_authority_public_key
        if sqlite_path is not None:
            _durable_sqlite_path(sqlite_path, "durable_principal_registry_path")
        self._records: dict[tuple[str, int], PrincipalKeyRecord] = {}
        self._revoked: set[tuple[str, int]] = set()
        self._lock = threading.RLock()
        self._closed = False
        self._db = None
        if sqlite_path is not None:
            self._db = sqlite3.connect(
                sqlite_path, timeout=30, isolation_level=None, check_same_thread=False,
            )
            enable_wal(self._db)
            self._db.execute("PRAGMA synchronous=FULL")
            # Persist the registry mode so a restart cannot silently change
            # between authority-pinned and bootstrap enrollment.
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS principal_registry_config ("
                "config_key TEXT PRIMARY KEY, config_value BLOB NOT NULL)"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS principal_keys ("
                "key_id TEXT NOT NULL, key_version INTEGER NOT NULL, principal_id TEXT NOT NULL, "
                "public_key BLOB NOT NULL, authority_ref TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0, "
                "PRIMARY KEY(key_id, key_version))"
            )
            self._db.execute("BEGIN IMMEDIATE")
            try:
                mode_row = self._db.execute(
                    "SELECT config_value FROM principal_registry_config "
                    "WHERE config_key='registry_mode'"
                ).fetchone()
                legacy_pin = self._db.execute(
                    "SELECT config_value FROM principal_registry_config "
                    "WHERE config_key='enrollment_authority_sha256'"
                ).fetchone()
                configured_fingerprint = (
                    hashlib.sha256(enrollment_authority_public_key).digest()
                    if enrollment_authority_public_key is not None else None
                )
                if mode_row is not None:
                    if type(mode_row) is not tuple or len(mode_row) != 1 or type(mode_row[0]) is not bytes:
                        raise RuntimeError("persisted_principal_registry_mode_malformed")
                    mode = mode_row[0]
                    if mode == b"bootstrap":
                        if configured_fingerprint is not None:
                            raise PermissionError("principal_enrollment_authority_mode_mismatch")
                    elif mode.startswith(b"pinned:") and len(mode) == 39:
                        stored_fingerprint = mode[7:]
                        if configured_fingerprint is None:
                            raise PermissionError("principal_enrollment_authority_required")
                        if stored_fingerprint != configured_fingerprint:
                            raise PermissionError("principal_enrollment_authority_mismatch")
                    else:
                        raise RuntimeError("persisted_principal_registry_mode_malformed")
                elif legacy_pin is not None:
                    if (
                        type(legacy_pin) is not tuple or len(legacy_pin) != 1
                        or type(legacy_pin[0]) is not bytes or len(legacy_pin[0]) != 32
                    ):
                        raise RuntimeError("persisted_enrollment_authority_pin_malformed")
                    if configured_fingerprint is None:
                        raise PermissionError("principal_enrollment_authority_required")
                    if legacy_pin[0] != configured_fingerprint:
                        raise PermissionError("principal_enrollment_authority_mismatch")
                    self._db.execute(
                        "INSERT INTO principal_registry_config(config_key,config_value) VALUES (?,?)",
                        ("registry_mode", b"pinned:" + configured_fingerprint),
                    )
                else:
                    existing_keys = self._db.execute(
                        "SELECT COUNT(*) FROM principal_keys"
                    ).fetchone()[0]
                    if type(existing_keys) is not int or existing_keys != 0:
                        raise PermissionError("principal_enrollment_authority_pin_missing")
                    mode = (
                        b"pinned:" + configured_fingerprint
                        if configured_fingerprint is not None else b"bootstrap"
                    )
                    self._db.execute(
                        "INSERT INTO principal_registry_config(config_key,config_value) VALUES (?,?)",
                        ("registry_mode", mode),
                    )
                    if configured_fingerprint is not None:
                        self._db.execute(
                            "INSERT INTO principal_registry_config(config_key,config_value) VALUES (?,?)",
                            ("enrollment_authority_sha256", configured_fingerprint),
                        )
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                self._db.close()
                self._closed = True
                raise
            for row in self._db.execute(
                "SELECT principal_id, key_id, key_version, public_key, authority_ref, revoked "
                "FROM principal_keys"
            ):
                record, revoked = self._record_from_row(row)
                identity = (record.key_id, record.key_version)
                if identity in self._records:
                    raise RuntimeError("persisted_principal_key_malformed")
                self._records[identity] = record
                if revoked:
                    self._revoked.add(identity)

    @staticmethod
    def _record_from_row(row) -> tuple[PrincipalKeyRecord, bool]:
        """Hydrate a persisted trust anchor without coercion or truthiness."""
        try:
            if type(row) is not tuple or len(row) != 6:
                raise ValueError
            principal_id, key_id, key_version, public_key, authority_ref, revoked = row
            if (
                type(principal_id) is not str
                or type(key_id) is not str
                or type(key_version) is not int
                or type(public_key) is not bytes
                or type(authority_ref) is not str
                or type(revoked) is not int
                or revoked not in (0, 1)
            ):
                raise ValueError
            record = PrincipalKeyRecord(
                principal_id, key_id, key_version, public_key, authority_ref,
            )
            if not record.is_well_formed():
                raise ValueError
            return record, revoked == 1
        except (TypeError, ValueError, UnicodeError):
            raise RuntimeError("persisted_principal_key_malformed") from None

    @property
    def durable(self) -> bool:
        return self._db is not None and not self._closed

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("principal_key_registry_closed")

    def close(self) -> None:
        with self._lock:
            if self._db is not None and not self._closed:
                self._db.close()
            self._closed = True

    def register(self, record: PrincipalKeyRecord) -> None:
        """Register directly only in an explicitly unpinned development registry."""
        if self._enrollment_authority_public_key is not None:
            raise PermissionError("principal_enrollment_signature_required")
        self._register_record(record)

    def _register_record(self, record: PrincipalKeyRecord) -> None:
        if type(record) is not PrincipalKeyRecord or not record.is_well_formed():
            raise ValueError("invalid_principal_key_record")
        identity = (record.key_id, record.key_version)
        with self._lock:
            self._ensure_open()
            if self._db is None:
                if identity in self._records:
                    raise ValueError("principal_key_version_already_registered")
                prior = [
                    (version, existing)
                    for (key_id, version), existing in self._records.items()
                    if key_id == record.key_id
                ]
                if prior:
                    previous_version, previous_record = max(prior, key=lambda item: item[0])
                    if previous_record.principal_id != record.principal_id:
                        raise ValueError("principal_key_binding_conflict")
                    if record.key_version <= previous_version:
                        raise ValueError("principal_key_version_not_monotonic")
            else:
                self._db.execute("BEGIN IMMEDIATE")
                try:
                    rows = self._db.execute(
                        "SELECT key_version, principal_id FROM principal_keys WHERE key_id=? "
                        "ORDER BY key_version DESC", (record.key_id,),
                    ).fetchall()
                    if any(row[0] == record.key_version for row in rows):
                        raise ValueError("principal_key_version_already_registered")
                    if rows:
                        if rows[0][1] != record.principal_id:
                            raise ValueError("principal_key_binding_conflict")
                        if record.key_version <= rows[0][0]:
                            raise ValueError("principal_key_version_not_monotonic")
                    self._db.execute(
                        "INSERT INTO principal_keys "
                        "(key_id,key_version,principal_id,public_key,authority_ref,revoked) "
                        "VALUES (?,?,?,?,?,0)",
                        (record.key_id, record.key_version, record.principal_id,
                         record.public_key, record.authority_ref),
                    )
                    self._db.execute("COMMIT")
                except BaseException:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise
            self._records[identity] = record

    @staticmethod
    def enrollment_statement(record: PrincipalKeyRecord) -> bytes:
        """Canonical bytes signed by the separately provisioned enrollment authority."""
        if type(record) is not PrincipalKeyRecord or not record.is_well_formed():
            raise ValueError("invalid_principal_key_record")
        payload = {
            "authority_ref": record.authority_ref,
            "domain": "noryx7/principal-key-enrollment/v1",
            "key_id": record.key_id,
            "key_version": record.key_version,
            "principal_id": record.principal_id,
            "public_key_b64": base64.b64encode(record.public_key).decode("ascii"),
        }
        return json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")

    def register_from_authority(
        self, record: PrincipalKeyRecord, *, signature: bytes,
    ) -> None:
        """Enroll only when a signature verifies under the registry's pinned authority key.

        The authority public key is provisioned out-of-band at registry construction;
        it is never accepted from the enrollment request itself.
        """
        if self._enrollment_authority_public_key is None:
            raise PermissionError("principal_enrollment_authority_not_configured")
        if type(signature) is not bytes or len(signature) != _SIGNATURE_SIZE:
            raise PermissionError("principal_enrollment_signature_invalid")
        statement = self.enrollment_statement(record)
        try:
            Ed25519PublicKey.from_public_bytes(
                self._enrollment_authority_public_key,
            ).verify(signature, statement)
        except (InvalidSignature, ValueError, TypeError):
            raise PermissionError("principal_enrollment_signature_invalid") from None
        self._register_record(record)

    @staticmethod
    def revocation_statement(
        key_id: str, key_version: int, authority_ref: str,
    ) -> bytes:
        """Canonical statement for authority-approved revocation."""
        _text(key_id, "key_id")
        _text(authority_ref, "authority_ref")
        if type(key_version) is not int or key_version <= 0:
            raise ValueError("invalid_key_version")
        payload = {
            "authority_ref": authority_ref,
            "domain": "noryx7/principal-key-revocation/v1",
            "key_id": key_id,
            "key_version": key_version,
        }
        return json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")

    def revoke_from_authority(
        self, key_id: str, key_version: int, *, authority_ref: str,
        signature: bytes,
    ) -> None:
        """Revoke a key only with a signature from the pinned enrollment authority."""
        if self._enrollment_authority_public_key is None:
            raise PermissionError("principal_enrollment_authority_not_configured")
        if type(signature) is not bytes or len(signature) != _SIGNATURE_SIZE:
            raise PermissionError("principal_revocation_signature_invalid")
        statement = self.revocation_statement(key_id, key_version, authority_ref)
        try:
            Ed25519PublicKey.from_public_bytes(
                self._enrollment_authority_public_key,
            ).verify(signature, statement)
        except (InvalidSignature, ValueError, TypeError):
            raise PermissionError("principal_revocation_signature_invalid") from None
        record = self.get_active(key_id, key_version)
        if record.authority_ref != authority_ref:
            raise PermissionError("principal_revocation_authority_binding_mismatch")
        self._revoke_record(key_id, key_version)

    def revoke(self, key_id: str, key_version: int) -> None:
        """Revoke directly only in an explicitly unpinned development registry."""
        if self._enrollment_authority_public_key is not None:
            raise PermissionError("principal_revocation_signature_required")
        self._revoke_record(key_id, key_version)

    def _revoke_record(self, key_id: str, key_version: int) -> None:
        _text(key_id, "key_id")
        if type(key_version) is not int or key_version <= 0:
            raise ValueError("invalid_key_version")
        with self._lock:
            self._ensure_open()
            identity = (key_id, key_version)
            if self._db is None:
                if identity not in self._records:
                    raise PermissionError("principal_key_unknown")
                self._revoked.add(identity)
                return
            self._db.execute("BEGIN IMMEDIATE")
            try:
                cursor = self._db.execute(
                    "UPDATE principal_keys SET revoked=1 WHERE key_id=? AND key_version=?",
                    identity,
                )
                if cursor.rowcount != 1:
                    raise PermissionError("principal_key_unknown")
                self._db.execute("COMMIT")
                self._revoked.add(identity)
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def get_active(self, key_id: str, key_version: int) -> PrincipalKeyRecord:
        _text(key_id, "key_id")
        if type(key_version) is not int or key_version <= 0:
            raise ValueError("invalid_key_version")
        with self._lock:
            self._ensure_open()
            identity = (key_id, key_version)
            if self._db is None:
                record = self._records.get(identity)
                if record is None or identity in self._revoked:
                    raise PermissionError("principal_key_not_active")
                return record
            row = self._db.execute(
                "SELECT principal_id,key_id,key_version,public_key,authority_ref,revoked "
                "FROM principal_keys WHERE key_id=? AND key_version=?", identity,
            ).fetchone()
            if row is None:
                raise PermissionError("principal_key_not_active")
            record, revoked = self._record_from_row(row)
            if revoked:
                raise PermissionError("principal_key_not_active")
            self._records[identity] = record
            self._revoked.discard(identity)
            return record

    def with_active_key(self, key_id: str, key_version: int, callback):
        """Hold revocation stable across instances during bounded signature verification."""
        _text(key_id, "key_id")
        if type(key_version) is not int or key_version <= 0:
            raise ValueError("invalid_key_version")
        if not callable(callback):
            raise TypeError("callback_must_be_callable")
        with self._lock:
            self._ensure_open()
            identity = (key_id, key_version)
            if self._db is None:
                record = self._records.get(identity)
                if record is None or identity in self._revoked:
                    raise PermissionError("principal_key_not_active")
                return callback(record)
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT principal_id,key_id,key_version,public_key,authority_ref,revoked "
                    "FROM principal_keys WHERE key_id=? AND key_version=?", identity,
                ).fetchone()
                if row is None:
                    raise PermissionError("principal_key_not_active")
                record, revoked = self._record_from_row(row)
                if revoked:
                    raise PermissionError("principal_key_not_active")
                result = callback(record)
                self._db.execute("COMMIT")
                self._records[identity] = record
                self._revoked.discard(identity)
                return result
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise


class PrincipalProofAuthority:
    """Single-use Ed25519 verifier with bounded in-memory or SQLite replay state.

    SQLite mode persists local key records, revocations and one-time challenges
    with transactional cross-instance consumption. It is not a distributed
    authority, authenticated enrollment workflow, or production login path.
    """

    def __init__(
        self,
        registry: PrincipalKeyRegistry,
        *,
        audience: str,
        challenge_ttl_seconds: int = 120,
        max_pending_challenges: int = 10000,
        max_pending_challenges_per_principal: int = 32,
        max_challenges_per_key_window: int = 8,
        challenge_rate_window_seconds: int = 60,
        sqlite_path: str | None = None,
    ) -> None:
        if type(registry) is not PrincipalKeyRegistry:
            raise ValueError("principal_registry_required")
        if sqlite_path is not None and not registry.durable:
            raise ValueError("durable_principal_registry_required")
        self._registry = registry
        self._audience = _text(audience, "audience")
        if type(challenge_ttl_seconds) is not int or not 1 <= challenge_ttl_seconds <= 600:
            raise ValueError("invalid_challenge_ttl")
        if type(max_pending_challenges) is not int or max_pending_challenges < 1:
            raise ValueError("invalid_challenge_capacity")
        if (type(max_pending_challenges_per_principal) is not int
                or max_pending_challenges_per_principal < 1):
            raise ValueError("invalid_principal_challenge_capacity")
        if type(max_challenges_per_key_window) is not int or not 1 <= max_challenges_per_key_window <= 1000:
            raise ValueError("invalid_key_challenge_rate_limit")
        if type(challenge_rate_window_seconds) is not int or not 1 <= challenge_rate_window_seconds <= 3600:
            raise ValueError("invalid_challenge_rate_window")
        self._ttl = challenge_ttl_seconds
        self._capacity = max_pending_challenges
        self._principal_capacity = max_pending_challenges_per_principal
        self._key_rate_limit = max_challenges_per_key_window
        self._key_rate_window = challenge_rate_window_seconds
        self._key_issue_windows: dict[str, tuple[int, int]] = {}
        if sqlite_path is not None:
            _durable_sqlite_path(sqlite_path, "durable_principal_challenge_path")
        self._pending: dict[str, PrincipalChallenge] = {}
        self._lock = threading.RLock()
        self._closed = False
        self._db = None
        if sqlite_path is not None:
            self._db = sqlite3.connect(
                sqlite_path, timeout=30, isolation_level=None, check_same_thread=False,
            )
            enable_wal(self._db)
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS principal_challenges ("
                "challenge_id TEXT PRIMARY KEY, nonce TEXT NOT NULL, principal_id TEXT NOT NULL, "
                "key_id TEXT NOT NULL, key_version INTEGER NOT NULL, session_client_id TEXT, "
                "audience TEXT NOT NULL, method TEXT NOT NULL, target TEXT NOT NULL, "
                "body_sha256 TEXT NOT NULL, issued_at INTEGER NOT NULL, expires_at INTEGER NOT NULL, "
                "statement BLOB NOT NULL)"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS principal_challenge_rate ("
                "key_id TEXT PRIMARY KEY, window_start INTEGER NOT NULL, issue_count INTEGER NOT NULL)"
            )

    @property
    def durable(self) -> bool:
        """True only when both challenge replay state and trust anchors persist."""
        return self._db is not None and not self._closed and self._registry.durable

    def require_active_principal(self, *, principal_id: str, key_id: str, key_version: int) -> None:
        """Revalidate the session's user key against the live revocation authority."""
        _text(principal_id, "principal_id")
        record = self._registry.get_active(key_id, key_version)
        if record.principal_id != principal_id:
            raise PermissionError("principal_session_key_binding_mismatch")

    @contextmanager
    def active_principal_lease(self, *, principal_id: str, key_id: str, key_version: int):
        """Hold revocation authority stable for the complete protected dispatch.

        SQLite BEGIN IMMEDIATE serializes cross-process revocation with this
        lease. In-memory mode is process-local and is not accepted by the
        authenticated HTTP profile.
        """
        _text(principal_id, "principal_id")
        with self._registry._lock:
            self._registry._ensure_open()
            database = self._registry._db
            if database is not None:
                database.execute("BEGIN IMMEDIATE")
            try:
                record = self._registry.get_active(key_id, key_version)
                if record.principal_id != principal_id:
                    raise PermissionError("principal_session_key_binding_mismatch")
                yield record
                if database is not None:
                    database.execute("COMMIT")
            except BaseException:
                if database is not None and database.in_transaction:
                    database.execute("ROLLBACK")
                raise

    def close(self) -> None:
        with self._lock:
            if self._db is not None and not self._closed:
                self._db.close()
            self._closed = True

    @staticmethod
    def _statement(
        *, challenge_id: str, nonce: str, principal_id: str, key_id: str,
        key_version: int, session_client_id: str | None, audience: str,
        method: str, target: str, body_sha256: str, issued_at: int, expires_at: int,
    ) -> bytes:
        payload = {
            "audience": audience,
            "body_sha256": body_sha256,
            "challenge_id": challenge_id,
            "domain": _DOMAIN,
            "expires_at": expires_at,
            "issued_at": issued_at,
            "key_id": key_id,
            "key_version": key_version,
            "method": method,
            "nonce": nonce,
            "principal_id": principal_id,
            "session_client_id": session_client_id,
            "target": target,
        }
        return json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")

    def _consume_key_issue_quota(self, key_id: str, now: int) -> None:
        """Atomically bound challenge issuance for one enrolled key.

        SQLite mode serializes quota updates across authority instances.
        A wall-clock rollback fails closed rather than reopening the window.
        """
        if self._db is None:
            current = self._key_issue_windows.get(key_id)
            if current is None:
                self._key_issue_windows[key_id] = (now, 1)
                return
            window_start, issue_count = current
            if now < window_start:
                raise PermissionError("principal_challenge_rate_clock_rollback")
            if now >= window_start + self._key_rate_window:
                self._key_issue_windows[key_id] = (now, 1)
                return
            if issue_count >= self._key_rate_limit:
                raise PermissionError("principal_challenge_rate_limited")
            self._key_issue_windows[key_id] = (window_start, issue_count + 1)
            return

        row = self._db.execute(
            "SELECT window_start,issue_count FROM principal_challenge_rate WHERE key_id=?",
            (key_id,),
        ).fetchone()
        if row is None:
            self._db.execute(
                "INSERT INTO principal_challenge_rate VALUES (?,?,1)", (key_id, now),
            )
            return
        if (
            type(row) is not tuple or len(row) != 2
            or type(row[0]) is not int or type(row[1]) is not int
            or row[0] <= 0 or row[1] < 1
        ):
            raise RuntimeError("persisted_principal_challenge_rate_malformed")
        window_start, issue_count = row
        if now < window_start:
            raise PermissionError("principal_challenge_rate_clock_rollback")
        if now >= window_start + self._key_rate_window:
            self._db.execute(
                "UPDATE principal_challenge_rate SET window_start=?,issue_count=1 WHERE key_id=?",
                (now, key_id),
            )
            return
        if issue_count >= self._key_rate_limit:
            raise PermissionError("principal_challenge_rate_limited")
        self._db.execute(
            "UPDATE principal_challenge_rate SET issue_count=? WHERE key_id=?",
            (issue_count + 1, key_id),
        )

    def issue_challenge(
        self, *, key_id: str, key_version: int, method: str, target: str,
        body: bytes, session_client_id: str | None = None,
    ) -> PrincipalChallenge:
        _text(key_id, "key_id")
        if type(key_version) is not int or key_version <= 0:
            raise ValueError("invalid_key_version")
        method = _text(method, "method")
        if method.upper() != method or not method.isascii() or not method.isalpha():
            raise ValueError("invalid_http_method")
        target = _text(target, "target")
        if (
            not target.startswith("/")
            or target.startswith("//")
            or "#" in target
            or any(ord(char) <= 32 or ord(char) == 127 for char in target)
        ):
            raise ValueError("invalid_request_target")
        if type(body) is not bytes:
            raise ValueError("request_body_must_be_bytes")
        if session_client_id is not None:
            _text(session_client_id, "session_client_id")
        record = self._registry.get_active(key_id, key_version)
        with self._lock:
            if self._closed:
                raise RuntimeError("principal_proof_authority_closed")
            issued_at = int(time.time())
            expires_at = issued_at + self._ttl
            challenge_id = secrets.token_urlsafe(24)
            nonce = secrets.token_urlsafe(32)
            digest = hashlib.sha256(body).hexdigest()
            statement = self._statement(
                challenge_id=challenge_id, nonce=nonce,
                principal_id=record.principal_id, key_id=key_id,
                key_version=key_version, session_client_id=session_client_id,
                audience=self._audience, method=method, target=target,
                body_sha256=digest, issued_at=issued_at, expires_at=expires_at,
            )
            challenge = PrincipalChallenge(
                challenge_id, nonce, record.principal_id, key_id, key_version,
                session_client_id, self._audience, method, target, digest,
                issued_at, expires_at, statement,
            )
            if self._db is None:
                self._prune(issued_at)
                if len(self._pending) >= self._capacity:
                    raise PermissionError("principal_challenge_capacity_exceeded")
                principal_count = sum(
                    pending.principal_id == record.principal_id
                    for pending in self._pending.values()
                )
                if principal_count >= self._principal_capacity:
                    raise PermissionError("principal_challenge_principal_capacity_exceeded")
                self._consume_key_issue_quota(key_id, issued_at)
                self._pending[challenge_id] = challenge
            else:
                self._db.execute("BEGIN IMMEDIATE")
                try:
                    self._db.execute(
                        "DELETE FROM principal_challenges WHERE expires_at<=?", (issued_at,),
                    )
                    count = self._db.execute(
                        "SELECT COUNT(*) FROM principal_challenges",
                    ).fetchone()[0]
                    if count >= self._capacity:
                        raise PermissionError("principal_challenge_capacity_exceeded")
                    principal_count = self._db.execute(
                        "SELECT COUNT(*) FROM principal_challenges WHERE principal_id=?",
                        (record.principal_id,),
                    ).fetchone()[0]
                    if principal_count >= self._principal_capacity:
                        raise PermissionError("principal_challenge_principal_capacity_exceeded")
                    self._consume_key_issue_quota(key_id, issued_at)
                    self._db.execute(
                        "INSERT INTO principal_challenges VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (challenge.challenge_id, challenge.nonce, challenge.principal_id,
                         challenge.key_id, challenge.key_version, challenge.session_client_id,
                         challenge.audience, challenge.method, challenge.target,
                         challenge.body_sha256, challenge.issued_at, challenge.expires_at,
                         challenge.statement),
                    )
                    self._db.execute("COMMIT")
                except BaseException:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise
        return challenge

    def _prune(self, now: int) -> None:
        expired = [
            challenge_id for challenge_id, challenge in self._pending.items()
            if challenge.expires_at <= now
        ]
        for challenge_id in expired:
            self._pending.pop(challenge_id, None)

    @staticmethod
    def _challenge_from_row(row) -> PrincipalChallenge:
        """Validate a consumed SQLite challenge row before using its claims."""
        try:
            if type(row) is not tuple or len(row) != 13:
                raise ValueError
            (
                challenge_id, nonce, principal_id, key_id, key_version,
                session_client_id, audience, method, target, body_sha256,
                issued_at, expires_at, statement,
            ) = row
            for value, field in (
                (challenge_id, "challenge_id"), (nonce, "nonce"),
                (principal_id, "principal_id"), (key_id, "key_id"),
                (audience, "audience"), (method, "method"), (target, "target"),
            ):
                _text(value, field)
            if session_client_id is not None:
                _text(session_client_id, "session_client_id")
            if (
                type(key_version) is not int or key_version <= 0
                or type(body_sha256) is not str
                or len(body_sha256) != 64
                or any(char not in "0123456789abcdef" for char in body_sha256)
                or type(issued_at) is not int
                or type(expires_at) is not int
                or expires_at <= issued_at
                or type(statement) is not bytes
                or not method.isascii() or method.upper() != method or not method.isalpha()
                or not target.startswith("/") or target.startswith("//")
                or "#" in target
                or any(ord(char) <= 32 or ord(char) == 127 for char in target)
            ):
                raise ValueError
            return PrincipalChallenge(*row)
        except (TypeError, ValueError, UnicodeError):
            raise RuntimeError("persisted_principal_challenge_malformed") from None

    def verify_and_consume(
        self, *, challenge_id: str, signature: bytes,
    ) -> AuthenticatedPrincipal:
        _text(challenge_id, "challenge_id")
        # Consume before validating or verifying the proof: every attempt for
        # a known challenge is single-use, including malformed signatures.
        with self._lock:
            if self._closed:
                raise RuntimeError("principal_proof_authority_closed")
            if self._db is None:
                challenge = self._pending.pop(challenge_id, None)
            else:
                self._db.execute("BEGIN IMMEDIATE")
                try:
                    row = self._db.execute(
                        "SELECT challenge_id,nonce,principal_id,key_id,key_version,session_client_id,"
                        "audience,method,target,body_sha256,issued_at,expires_at,statement "
                        "FROM principal_challenges WHERE challenge_id=?",
                        (challenge_id,),
                    ).fetchone()
                    if row is not None:
                        self._db.execute(
                            "DELETE FROM principal_challenges WHERE challenge_id=?",
                            (challenge_id,),
                        )
                    self._db.execute("COMMIT")
                except BaseException:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise
                # Parsing happens after the committed deletion: malformed
                # persisted rows remain consumed and cannot be replayed.
                challenge = self._challenge_from_row(row) if row is not None else None
        if challenge is None:
            raise PermissionError("principal_challenge_unknown_or_replayed")
        expected_statement = self._statement(
            challenge_id=challenge.challenge_id,
            nonce=challenge.nonce,
            principal_id=challenge.principal_id,
            key_id=challenge.key_id,
            key_version=challenge.key_version,
            session_client_id=challenge.session_client_id,
            audience=challenge.audience,
            method=challenge.method,
            target=challenge.target,
            body_sha256=challenge.body_sha256,
            issued_at=challenge.issued_at,
            expires_at=challenge.expires_at,
        )
        if type(challenge.statement) is not bytes or challenge.statement != expected_statement:
            raise PermissionError("principal_challenge_record_integrity_failure")
        if type(signature) is not bytes or len(signature) != _SIGNATURE_SIZE:
            raise PermissionError("principal_proof_invalid")
        def verify(record: PrincipalKeyRecord) -> AuthenticatedPrincipal:
            # Sample server time only after acquiring the key-registry authority
            # lock/transaction. Queueing behind SQLite or revocation must not
            # extend the lifetime of a single-use challenge.
            verified_at = int(time.time())
            if verified_at < challenge.issued_at or verified_at >= challenge.expires_at:
                raise PermissionError("principal_challenge_expired")
            if record.principal_id != challenge.principal_id:
                raise PermissionError("principal_key_binding_mismatch")
            try:
                Ed25519PublicKey.from_public_bytes(record.public_key).verify(
                    signature, challenge.statement,
                )
            except (InvalidSignature, ValueError, TypeError) as exc:
                raise PermissionError("principal_proof_invalid") from exc
            principal = AuthenticatedPrincipal(
                record.principal_id, record.key_id, record.key_version,
                challenge.challenge_id, challenge.audience, verified_at,
                challenge.session_client_id, challenge.method, challenge.target,
                challenge.body_sha256, challenge.issued_at, challenge.expires_at,
            )
            if not principal.is_well_formed():
                raise PermissionError("principal_proof_claims_malformed")
            return principal

        return self._registry.with_active_key(
            challenge.key_id, challenge.key_version, verify,
        )
