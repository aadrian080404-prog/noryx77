"""Pinned-key Ed25519 receipts for external provider effects.

Provider receipts are distinct from independent-verifier attestations. They
authenticate a provider's statement about one operation result; they do not
prove settlement, semantic correctness, or external financial finality.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
import time
from types import MappingProxyType
from typing import Callable

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .canonical_digest import canonical_json_bytes


_DOMAIN = "noryx7/provider-effect-receipt/v1"
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_PUBLIC_KEY_BYTES = 32
_SIGNATURE_BYTES = 64
_OUTCOMES = frozenset({"applied", "not_applied"})


def _text(value: object, *, max_bytes: int = 256) -> bool:
    if type(value) is not str or not value.strip():
        return False
    try:
        return len(value.encode("utf-8")) <= max_bytes
    except UnicodeEncodeError:
        return False


@dataclass(frozen=True, slots=True)
class ProviderReceiptKey:
    provider_id: str
    key_id: str
    key_version: int
    public_key: bytes

    def is_well_formed(self) -> bool:
        return (
            _text(self.provider_id)
            and _text(self.key_id)
            and type(self.key_version) is int
            and self.key_version > 0
            and type(self.public_key) is bytes
            and len(self.public_key) == _PUBLIC_KEY_BYTES
        )


@dataclass(frozen=True, slots=True)
class ProviderEffectReceipt:
    provider_id: str
    key_id: str
    key_version: int
    operation_id: str
    request_sha256: str
    result_sha256: str
    execution_id: str
    recovery_epoch: int
    outcome: str
    issued_at: int
    expires_at: int
    signature: bytes

    def is_well_formed(self) -> bool:
        return (
            _text(self.provider_id)
            and _text(self.key_id)
            and type(self.key_version) is int
            and self.key_version > 0
            and _text(self.operation_id, max_bytes=128)
            and type(self.request_sha256) is str
            and _DIGEST_RE.fullmatch(self.request_sha256) is not None
            and type(self.result_sha256) is str
            and _DIGEST_RE.fullmatch(self.result_sha256) is not None
            and _text(self.execution_id)
            and type(self.recovery_epoch) is int
            and self.recovery_epoch >= 0
            and type(self.outcome) is str
            and self.outcome in _OUTCOMES
            and type(self.issued_at) is int
            and self.issued_at > 0
            and type(self.expires_at) is int
            and self.expires_at > self.issued_at
            and type(self.signature) is bytes
            and len(self.signature) == _SIGNATURE_BYTES
        )

    def statement(self) -> bytes:
        if not self.is_well_formed():
            raise ValueError("invalid_provider_effect_receipt")
        return canonical_json_bytes({
            "domain": _DOMAIN,
            "provider_id": self.provider_id,
            "key_id": self.key_id,
            "key_version": self.key_version,
            "operation_id": self.operation_id,
            "request_sha256": self.request_sha256,
            "result_sha256": self.result_sha256,
            "execution_id": self.execution_id,
            "recovery_epoch": self.recovery_epoch,
            "outcome": self.outcome,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
        })


class ProviderReceiptTrustStore:
    """Immutable snapshot of out-of-band provider keys and key revocations."""

    def __init__(
        self,
        keys: tuple[ProviderReceiptKey, ...],
        *,
        revoked: tuple[tuple[str, str, int], ...] = (),
        clock: Callable[[], int] = lambda: int(time.time()),
        max_ttl_seconds: int = 300,
        clock_skew_seconds: int = 30,
    ) -> None:
        if type(keys) is not tuple or not keys:
            raise ValueError("provider_receipt_trust_keys_required")
        if type(revoked) is not tuple:
            raise ValueError("invalid_provider_receipt_revocations")
        if not callable(clock):
            raise TypeError("invalid_provider_receipt_clock")
        if type(max_ttl_seconds) is not int or max_ttl_seconds <= 0:
            raise ValueError("invalid_provider_receipt_ttl")
        if type(clock_skew_seconds) is not int or clock_skew_seconds < 0:
            raise ValueError("invalid_provider_receipt_clock_skew")

        index = {}
        for key in keys:
            if type(key) is not ProviderReceiptKey or not key.is_well_formed():
                raise ValueError("invalid_pinned_provider_receipt_key")
            identity = (key.provider_id, key.key_id, key.key_version)
            if identity in index:
                raise ValueError("duplicate_pinned_provider_receipt_key")
            index[identity] = Ed25519PublicKey.from_public_bytes(key.public_key)

        checked_revocations = set()
        for item in revoked:
            if (
                type(item) is not tuple or len(item) != 3
                or not _text(item[0]) or not _text(item[1])
                or type(item[2]) is not int or item[2] <= 0
            ):
                raise ValueError("invalid_provider_receipt_revocation")
            checked_revocations.add(item)

        self._keys = MappingProxyType(index)
        self._key_fingerprints = MappingProxyType({
            (item.provider_id, item.key_id, item.key_version): hashlib.sha256(item.public_key).hexdigest()
            for item in keys
        })
        self._revoked = frozenset(checked_revocations)
        self._clock = clock
        self._max_ttl = max_ttl_seconds
        self._clock_skew = clock_skew_seconds

    def key_fingerprint(self, provider_id: str, key_id: str, key_version: int) -> str | None:
        """Return a non-secret fingerprint for one pinned provider key."""
        if (
            type(provider_id) is not str or not provider_id.strip()
            or type(key_id) is not str or not key_id.strip()
            or type(key_version) is not int or key_version < 1
        ):
            return None
        return self._key_fingerprints.get((provider_id, key_id, key_version))

    def verify(
        self,
        receipt: ProviderEffectReceipt,
        *,
        provider_id: str,
        operation_id: str,
        request_sha256: str,
        result_sha256: str,
        execution_id: str,
        recovery_epoch: int,
        outcome: str,
    ) -> bool:
        if type(receipt) is not ProviderEffectReceipt or not receipt.is_well_formed():
            return False
        if (
            not _text(provider_id)
            or not _text(operation_id, max_bytes=128)
            or type(request_sha256) is not str
            or _DIGEST_RE.fullmatch(request_sha256) is None
            or type(result_sha256) is not str
            or _DIGEST_RE.fullmatch(result_sha256) is None
            or not _text(execution_id)
            or type(recovery_epoch) is not int or recovery_epoch < 0
            or type(outcome) is not str or outcome not in _OUTCOMES
        ):
            return False
        if (
            receipt.provider_id != provider_id
            or receipt.operation_id != operation_id
            or receipt.request_sha256 != request_sha256
            or receipt.result_sha256 != result_sha256
            or receipt.execution_id != execution_id
            or receipt.recovery_epoch != recovery_epoch
            or receipt.outcome != outcome
        ):
            return False

        identity = (receipt.provider_id, receipt.key_id, receipt.key_version)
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
            receipt.expires_at - receipt.issued_at > self._max_ttl
            or receipt.issued_at > now + self._clock_skew
            or now >= receipt.expires_at
        ):
            return False
        try:
            public_key.verify(receipt.signature, receipt.statement())
        except (InvalidSignature, ValueError, TypeError):
            return False
        return True
