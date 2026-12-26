"""Pinned-key Ed25519 attestations for independent verifier results.

This module authenticates the issuer and binds a verdict to exact task,
assessment and execution digests. It does not establish that the verdict is
semantically correct; verifier governance and calibration remain separate.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
import time
from typing import Callable
from types import MappingProxyType

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .canonical_digest import canonical_json_bytes


_DOMAIN = "noryx7/independent-verifier-attestation/v1"
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_PUBLIC_KEY_BYTES = 32
_SIGNATURE_BYTES = 64


def _text(value: object, field: str, *, max_bytes: int = 256) -> bool:
    if type(value) is not str or not value.strip():
        return False
    try:
        return len(value.encode("utf-8")) <= max_bytes
    except UnicodeEncodeError:
        return False


@dataclass(frozen=True, slots=True)
class VerifierKey:
    verifier_id: str
    key_id: str
    key_version: int
    public_key: bytes

    def is_well_formed(self) -> bool:
        return (
            _text(self.verifier_id, "verifier_id")
            and _text(self.key_id, "key_id")
            and type(self.key_version) is int
            and self.key_version > 0
            and type(self.public_key) is bytes
            and len(self.public_key) == _PUBLIC_KEY_BYTES
        )


@dataclass(frozen=True, slots=True)
class VerifierAttestation:
    verifier_id: str
    key_id: str
    key_version: int
    task_sha256: str
    assessments_sha256: str
    execution_id: str
    recovery_epoch: int
    issued_at: int
    expires_at: int
    verdict: bool
    signature: bytes

    def is_well_formed(self) -> bool:
        return (
            _text(self.verifier_id, "verifier_id")
            and _text(self.key_id, "key_id")
            and type(self.key_version) is int
            and self.key_version > 0
            and type(self.task_sha256) is str
            and _DIGEST_RE.fullmatch(self.task_sha256) is not None
            and type(self.assessments_sha256) is str
            and _DIGEST_RE.fullmatch(self.assessments_sha256) is not None
            and _text(self.execution_id, "execution_id")
            and type(self.recovery_epoch) is int
            and self.recovery_epoch >= 0
            and type(self.issued_at) is int
            and self.issued_at > 0
            and type(self.expires_at) is int
            and self.expires_at > self.issued_at
            and type(self.verdict) is bool
            and type(self.signature) is bytes
            and len(self.signature) == _SIGNATURE_BYTES
        )

    def statement(self) -> bytes:
        if not self.is_well_formed():
            raise ValueError("invalid_verifier_attestation")
        return canonical_json_bytes({
            "domain": _DOMAIN,
            "verifier_id": self.verifier_id,
            "key_id": self.key_id,
            "key_version": self.key_version,
            "task_sha256": self.task_sha256,
            "assessments_sha256": self.assessments_sha256,
            "execution_id": self.execution_id,
            "recovery_epoch": self.recovery_epoch,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "verdict": self.verdict,
        })


class VerifierTrustStore:
    """Immutable snapshot of out-of-band pinned verifier keys and revocations."""

    def __init__(
        self,
        keys: tuple[VerifierKey, ...],
        *,
        revoked: tuple[tuple[str, str, int], ...] = (),
        clock: Callable[[], int] = lambda: int(time.time()),
        max_ttl_seconds: int = 300,
        clock_skew_seconds: int = 30,
    ) -> None:
        if type(keys) is not tuple or not keys:
            raise ValueError("verifier_trust_keys_required")
        if type(revoked) is not tuple:
            raise ValueError("invalid_verifier_revocations")
        if not callable(clock):
            raise TypeError("invalid_verifier_clock")
        if type(max_ttl_seconds) is not int or max_ttl_seconds <= 0:
            raise ValueError("invalid_verifier_attestation_ttl")
        if type(clock_skew_seconds) is not int or clock_skew_seconds < 0:
            raise ValueError("invalid_verifier_clock_skew")
        index = {}
        for key in keys:
            if type(key) is not VerifierKey or not key.is_well_formed():
                raise ValueError("invalid_pinned_verifier_key")
            identity = (key.verifier_id, key.key_id, key.key_version)
            if identity in index:
                raise ValueError("duplicate_pinned_verifier_key")
            index[identity] = Ed25519PublicKey.from_public_bytes(key.public_key)
        checked_revocations = set()
        for item in revoked:
            if (
                type(item) is not tuple or len(item) != 3
                or not _text(item[0], "verifier_id")
                or not _text(item[1], "key_id")
                or type(item[2]) is not int or item[2] <= 0
            ):
                raise ValueError("invalid_verifier_revocation")
            checked_revocations.add(item)
        self._keys = MappingProxyType(index)
        self._key_fingerprints = MappingProxyType({
            (item.verifier_id, item.key_id, item.key_version): hashlib.sha256(item.public_key).hexdigest()
            for item in keys
        })
        self._revoked = frozenset(checked_revocations)
        self._clock = clock
        self._max_ttl = max_ttl_seconds
        self._clock_skew = clock_skew_seconds

    def key_fingerprint(self, verifier_id: str, key_id: str, key_version: int) -> str | None:
        """Return a non-secret fingerprint for one pinned verifier key."""
        if (
            type(verifier_id) is not str or not verifier_id.strip()
            or type(key_id) is not str or not key_id.strip()
            or type(key_version) is not int or key_version < 1
        ):
            return None
        return self._key_fingerprints.get((verifier_id, key_id, key_version))

    def verify(
        self,
        attestation: VerifierAttestation,
        *,
        task_sha256: str,
        assessments_sha256: str,
        execution_id: str,
        recovery_epoch: int,
    ) -> bool:
        if type(attestation) is not VerifierAttestation or not attestation.is_well_formed():
            return False
        if (
            type(task_sha256) is not str or _DIGEST_RE.fullmatch(task_sha256) is None
            or type(assessments_sha256) is not str
            or _DIGEST_RE.fullmatch(assessments_sha256) is None
            or not _text(execution_id, "execution_id")
            or type(recovery_epoch) is not int or recovery_epoch < 0
        ):
            return False
        if (
            attestation.verdict is not True
            or attestation.task_sha256 != task_sha256
            or attestation.assessments_sha256 != assessments_sha256
            or attestation.execution_id != execution_id
            or attestation.recovery_epoch != recovery_epoch
        ):
            return False
        identity = (attestation.verifier_id, attestation.key_id, attestation.key_version)
        if identity in self._revoked:
            return False
        public_key = self._keys.get(identity)
        if public_key is None:
            return False
        try:
            now = self._clock()
        except Exception:
            return False
        if type(now) is not int or now <= 0:
            return False
        if (
            attestation.expires_at - attestation.issued_at > self._max_ttl
            or attestation.issued_at > now + self._clock_skew
            or now >= attestation.expires_at
        ):
            return False
        try:
            public_key.verify(attestation.signature, attestation.statement())
        except (InvalidSignature, ValueError, TypeError):
            return False
        return True
