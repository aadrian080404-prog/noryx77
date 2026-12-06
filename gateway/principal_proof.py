"""Ed25519 principal proof primitives (in-memory prototype; not a production authority).

Enrollment is an authority-controlled operation. This module deliberately does
not enroll caller-supplied keys through a login endpoint and is not wired into
the gateway/session issuance path yet.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import secrets
import threading
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


_DOMAIN = "noryx7/browser-session-proof/v1"
_PUBLIC_KEY_SIZE = 32
_SIGNATURE_SIZE = 64
_MAX_FIELD_BYTES = 1024


def _text(value: object, field: str) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError(f"{field}_required")
    if len(value.encode("utf-8")) > _MAX_FIELD_BYTES:
        raise ValueError(f"{field}_too_long")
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
    principal_id: str
    key_id: str
    key_version: int
    challenge_id: str
    audience: str
    authenticated_at: int


class PrincipalKeyRegistry:
    """Explicit trust-anchor store; in-memory and non-durable by design."""

    def __init__(self) -> None:
        self._records: dict[tuple[str, int], PrincipalKeyRecord] = {}
        self._revoked: set[tuple[str, int]] = set()
        self._lock = threading.RLock()

    def register(self, record: PrincipalKeyRecord) -> None:
        if type(record) is not PrincipalKeyRecord or not record.is_well_formed():
            raise ValueError("invalid_principal_key_record")
        identity = (record.key_id, record.key_version)
        with self._lock:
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
            self._records[identity] = record

    def revoke(self, key_id: str, key_version: int) -> None:
        _text(key_id, "key_id")
        if type(key_version) is not int or key_version <= 0:
            raise ValueError("invalid_key_version")
        with self._lock:
            identity = (key_id, key_version)
            if identity not in self._records:
                raise PermissionError("principal_key_unknown")
            self._revoked.add(identity)

    def get_active(self, key_id: str, key_version: int) -> PrincipalKeyRecord:
        _text(key_id, "key_id")
        if type(key_version) is not int or key_version <= 0:
            raise ValueError("invalid_key_version")
        with self._lock:
            identity = (key_id, key_version)
            record = self._records.get(identity)
            if record is None or identity in self._revoked:
                raise PermissionError("principal_key_not_active")
            return record

    def with_active_key(self, key_id: str, key_version: int, callback):
        """Hold revocation stable during bounded signature verification."""
        _text(key_id, "key_id")
        if type(key_version) is not int or key_version <= 0:
            raise ValueError("invalid_key_version")
        if not callable(callback):
            raise TypeError("callback_must_be_callable")
        with self._lock:
            identity = (key_id, key_version)
            record = self._records.get(identity)
            if record is None or identity in self._revoked:
                raise PermissionError("principal_key_not_active")
            return callback(record)


class PrincipalProofAuthority:
    """Single-use Ed25519 challenge verifier with bounded in-memory replay state.

    The registry and challenge store are process-local. Deployments with more
    than one process, restart tolerance, or durable revocation MUST replace
    these stores with a shared transactional authority before enabling login.
    """

    def __init__(
        self,
        registry: PrincipalKeyRegistry,
        *,
        audience: str,
        challenge_ttl_seconds: int = 120,
        max_pending_challenges: int = 10000,
    ) -> None:
        if type(registry) is not PrincipalKeyRegistry:
            raise ValueError("principal_registry_required")
        self._registry = registry
        self._audience = _text(audience, "audience")
        if type(challenge_ttl_seconds) is not int or not 1 <= challenge_ttl_seconds <= 600:
            raise ValueError("invalid_challenge_ttl")
        if type(max_pending_challenges) is not int or max_pending_challenges < 1:
            raise ValueError("invalid_challenge_capacity")
        self._ttl = challenge_ttl_seconds
        self._capacity = max_pending_challenges
        self._pending: dict[str, PrincipalChallenge] = {}
        self._lock = threading.RLock()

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
        issued_at = int(time.time())
        record = self._registry.get_active(key_id, key_version)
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
        with self._lock:
            self._prune(issued_at)
            if len(self._pending) >= self._capacity:
                raise PermissionError("principal_challenge_capacity_exceeded")
            self._pending[challenge_id] = challenge
        return challenge

    def _prune(self, now: int) -> None:
        expired = [
            challenge_id for challenge_id, challenge in self._pending.items()
            if challenge.expires_at <= now
        ]
        for challenge_id in expired:
            self._pending.pop(challenge_id, None)

    def verify_and_consume(
        self, *, challenge_id: str, signature: bytes,
    ) -> AuthenticatedPrincipal:
        _text(challenge_id, "challenge_id")
        verified_at = int(time.time())
        # Consume before validating or verifying the proof: every attempt for
        # a known challenge is single-use, including malformed signatures.
        with self._lock:
            challenge = self._pending.pop(challenge_id, None)
        if challenge is None:
            raise PermissionError("principal_challenge_unknown_or_replayed")
        if type(signature) is not bytes or len(signature) != _SIGNATURE_SIZE:
            raise PermissionError("principal_proof_invalid")
        if verified_at < challenge.issued_at or verified_at >= challenge.expires_at:
            raise PermissionError("principal_challenge_expired")
        def verify(record: PrincipalKeyRecord) -> AuthenticatedPrincipal:
            if record.principal_id != challenge.principal_id:
                raise PermissionError("principal_key_binding_mismatch")
            try:
                Ed25519PublicKey.from_public_bytes(record.public_key).verify(
                    signature, challenge.statement,
                )
            except (InvalidSignature, ValueError, TypeError) as exc:
                raise PermissionError("principal_proof_invalid") from exc
            return AuthenticatedPrincipal(
                record.principal_id, record.key_id, record.key_version,
                challenge.challenge_id, challenge.audience, verified_at,
            )

        return self._registry.with_active_key(
            challenge.key_id, challenge.key_version, verify,
        )
