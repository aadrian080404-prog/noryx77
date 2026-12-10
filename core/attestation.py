"""Runtime identity and external attestation boundary.

NORYX7 consumes a verified claim; it does not manufacture trust locally.
Production attestation is supplied by an external trusted verifier and can be
revoked independently of cognition or agent code.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
import sqlite3
import time
from threading import RLock


def _wall_clock_seconds() -> int:
    """Return epoch seconds in the integer format required by attestation claims."""
    return int(time.time())

def _enable_wal_with_retry(db: sqlite3.Connection) -> None:
    """Enable WAL safely when independent processes open the same new database."""
    deadline = time.monotonic() + 30.0
    delay = 0.005
    while True:
        try:
            row = db.execute("PRAGMA journal_mode=WAL").fetchone()
            if type(row) is not tuple or len(row) != 1 or row[0] != "wal":
                raise RuntimeError("attestation_nonce_store_wal_unavailable")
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


@dataclass(frozen=True)
class Attestation:
    runtime_id: str
    measurement: str
    issued_at: int
    expires_at: int
    nonce: str


class AttestationVerifier:
    """External trust adapter; implementations must validate a real attestation."""

    def verify(self, attestation: Attestation) -> bool:
        raise NotImplementedError


class RuntimeIdentity:
    """Fail-closed runtime identity binding with expiry and nonce freshness."""

    def __init__(self, *, verifier: AttestationVerifier, clock=_wall_clock_seconds, sqlite_path: str | None = None, max_used_nonces: int = 8192) -> None:
        if not isinstance(verifier, AttestationVerifier) or not callable(clock):
            raise TypeError("attestation_verifier_and_clock_required")
        if type(max_used_nonces) is not int or max_used_nonces < 1:
            raise ValueError("invalid_attestation_nonce_capacity")
        if sqlite_path is not None and (type(sqlite_path) is not str or not sqlite_path.strip() or sqlite_path == ":memory:"):
            raise ValueError("invalid_attestation_nonce_store_path")
        self._verifier = verifier
        self._clock = clock
        self._runtime_id: str | None = None
        self._measurement: str | None = None
        self._nonce: str | None = None
        self._lock = RLock()
        self._used_nonces: set[str] = set()
        self._max_used_nonces = max_used_nonces
        self._db = None if sqlite_path is None else sqlite3.connect(
            sqlite_path, timeout=30, isolation_level=None, check_same_thread=False
        )
        if self._db is not None:
            try:
                # journal_mode is a database-wide transition. Two fresh
                # processes can race while both open the same SQLite file;
                # retry only transient BUSY/LOCKED outcomes and fail closed
                # if WAL cannot be established within the bounded window.
                _enable_wal_with_retry(self._db)
                self._db.execute("PRAGMA synchronous=FULL")
                self._db.execute(
                    "CREATE TABLE IF NOT EXISTS runtime_attestation_nonces ("
                    "nonce TEXT PRIMARY KEY, runtime_id TEXT NOT NULL, consumed_at INTEGER NOT NULL)"
                )
            except BaseException:
                self._db.close()
                self._db = None
                raise
        self._closed = False

    def bind(self, attestation: Attestation) -> None:
        if type(attestation) is not Attestation:
            raise TypeError("attestation_required")
        if not all(type(v) is str and v.strip() for v in (attestation.runtime_id, attestation.measurement, attestation.nonce)):
            raise ValueError("invalid_attestation_identity")
        try:
            runtime_id_bytes = attestation.runtime_id.encode("utf-8", errors="strict")
            nonce_bytes = attestation.nonce.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            raise ValueError("invalid_attestation_identity") from None
        if len(runtime_id_bytes) > 256:
            raise ValueError("invalid_attestation_runtime_id")
        if len(nonce_bytes) > 256:
            raise ValueError("invalid_attestation_nonce")
        if len(attestation.measurement) != 64 or any(c not in "0123456789abcdef" for c in attestation.measurement):
            raise ValueError("invalid_measurement")
        if (
            type(attestation.issued_at) is not int
            or type(attestation.expires_at) is not int
            or attestation.issued_at < 0
            or attestation.expires_at <= attestation.issued_at
        ):
            raise ValueError("invalid_attestation_window")
        with self._lock:
            if self._closed:
                raise RuntimeError("runtime_identity_closed")
            if self._db is not None:
                self._db.execute("BEGIN IMMEDIATE")
            try:
                if self._db is not None:
                    if self._db.execute(
                        "SELECT 1 FROM runtime_attestation_nonces WHERE nonce=?",
                        (attestation.nonce,),
                    ).fetchone():
                        raise PermissionError("attestation_nonce_replayed")
                    count = self._db.execute(
                        "SELECT COUNT(*) FROM runtime_attestation_nonces"
                    ).fetchone()[0]
                else:
                    if attestation.nonce in self._used_nonces:
                        raise PermissionError("attestation_nonce_replayed")
                    count = len(self._used_nonces)
                if count >= self._max_used_nonces:
                    raise PermissionError("attestation_nonce_capacity_exhausted")
                try:
                    now = self._clock()
                except Exception as exc:
                    raise PermissionError("attestation_clock_invalid") from exc
                if type(now) is not int or now < 0:
                    raise PermissionError("attestation_clock_invalid")
                if not attestation.issued_at <= now < attestation.expires_at:
                    raise PermissionError("attestation_expired_or_not_yet_valid")
                try:
                    verified = self._verifier.verify(attestation)
                except Exception as exc:
                    raise PermissionError("attestation_verification_failed") from exc
                if verified is not True:
                    raise PermissionError("attestation_verification_failed")
                if self._db is not None:
                    self._db.execute(
                        "INSERT INTO runtime_attestation_nonces VALUES (?,?,?)",
                        (attestation.nonce, attestation.runtime_id, now),
                    )
                    self._db.execute("COMMIT")
                else:
                    self._used_nonces.add(attestation.nonce)
                self._runtime_id = attestation.runtime_id
                self._measurement = attestation.measurement
                self._nonce = attestation.nonce
            except Exception:
                if self._db is not None and self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("runtime_identity_closed")

    @property
    def runtime_id(self) -> str:
        with self._lock:
            self._ensure_open()
            if self._runtime_id is None:
                raise PermissionError("runtime_not_attested")
            return self._runtime_id

    def is_bound(self) -> bool:
        with self._lock:
            self._ensure_open()
            return self._runtime_id is not None and self._measurement is not None and self._nonce is not None

    def binding_digest(self) -> str:
        with self._lock:
            self._ensure_open()
            if self._runtime_id is None or self._measurement is None or self._nonce is None:
                raise PermissionError("runtime_not_attested")
            return hashlib.sha256(
                f"noryx7/identity/v1|{self._runtime_id}|{self._measurement}|{self._nonce}".encode()
            ).hexdigest()

    def run_if_bound(self, expected_digest: str, callback):
        """Run a bounded operation while the attested binding cannot be closed or replaced."""
        if not callable(callback):
            raise TypeError("runtime_identity_callback_required")
        if type(expected_digest) is not str or len(expected_digest) != 64:
            raise ValueError("invalid_runtime_identity_digest")
        with self._lock:
            self._ensure_open()
            current = self.binding_digest()
            if not hmac.compare_digest(current, expected_digest):
                raise PermissionError("runtime_identity_binding_changed")
            return callback()

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                if self._db is not None:
                    self._db.close()
                self._runtime_id = None
                self._measurement = None
                self._nonce = None
                self._closed = True

    def __enter__(self) -> "RuntimeIdentity":
        with self._lock:
            if self._closed:
                raise RuntimeError("runtime_identity_closed")
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
