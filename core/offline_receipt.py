"""Pinned-key Ed25519 acknowledgements for offline outbox synchronization.

An acknowledgement authenticates a remote sync authority's acceptance of one
exact encrypted queue envelope. It does not prove remote durability beyond the
authority's signed statement or resolve application-level state conflicts.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import time
from types import MappingProxyType
from typing import Callable

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .canonical_digest import canonical_json_bytes

_DOMAIN = "noryx7/offline-sync-acknowledgement/v1"
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_SIGNATURE_BYTES = 64
_PUBLIC_KEY_BYTES = 32


def _text(value: object, *, max_bytes: int = 256) -> bool:
    if type(value) is not str or not value.strip():
        return False
    try:
        return len(value.encode("utf-8", errors="strict")) <= max_bytes
    except UnicodeEncodeError:
        return False


@dataclass(frozen=True, slots=True)
class OfflineSyncAcknowledgementKey:
    authority_id: str
    key_id: str
    key_version: int
    public_key: bytes

    def is_well_formed(self) -> bool:
        return (
            _text(self.authority_id)
            and _text(self.key_id)
            and type(self.key_version) is int
            and self.key_version > 0
            and type(self.public_key) is bytes
            and len(self.public_key) == _PUBLIC_KEY_BYTES
        )


@dataclass(frozen=True, slots=True)
class OfflineSyncAcknowledgement:
    authority_id: str
    key_id: str
    key_version: int
    execution_id: str
    envelope_digest: str
    sequence: int
    remote_state_version: str
    issued_at: int
    expires_at: int
    signature: bytes

    def is_well_formed(self) -> bool:
        return (
            _text(self.authority_id)
            and _text(self.key_id)
            and type(self.key_version) is int and self.key_version > 0
            and _text(self.execution_id)
            and type(self.envelope_digest) is str
            and _DIGEST_RE.fullmatch(self.envelope_digest) is not None
            and type(self.sequence) is int and self.sequence > 0
            and _text(self.remote_state_version)
            and type(self.issued_at) is int and self.issued_at > 0
            and type(self.expires_at) is int and self.expires_at > self.issued_at
            and type(self.signature) is bytes and len(self.signature) == _SIGNATURE_BYTES
        )

    def statement(self) -> bytes:
        if not self.is_well_formed():
            raise ValueError("invalid_offline_sync_acknowledgement")
        return canonical_json_bytes({
            "domain": _DOMAIN,
            "authority_id": self.authority_id,
            "key_id": self.key_id,
            "key_version": self.key_version,
            "execution_id": self.execution_id,
            "envelope_digest": self.envelope_digest,
            "sequence": self.sequence,
            "remote_state_version": self.remote_state_version,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
        })


class OfflineSyncAcknowledgementTrustStore:
    """Immutable snapshot of out-of-band sync-authority keys and revocations."""

    def __init__(
        self,
        keys: tuple[OfflineSyncAcknowledgementKey, ...],
        *,
        revoked: tuple[tuple[str, str, int], ...] = (),
        clock: Callable[[], int] = lambda: int(time.time()),
        max_ttl_seconds: int = 300,
        clock_skew_seconds: int = 30,
    ) -> None:
        if type(keys) is not tuple or not keys:
            raise ValueError("offline_sync_acknowledgement_keys_required")
        if type(revoked) is not tuple or not callable(clock):
            raise ValueError("invalid_offline_sync_acknowledgement_trust_config")
        if type(max_ttl_seconds) is not int or max_ttl_seconds <= 0:
            raise ValueError("invalid_offline_sync_acknowledgement_ttl")
        if type(clock_skew_seconds) is not int or clock_skew_seconds < 0:
            raise ValueError("invalid_offline_sync_acknowledgement_clock_skew")

        index = {}
        for key in keys:
            if type(key) is not OfflineSyncAcknowledgementKey or not key.is_well_formed():
                raise ValueError("invalid_offline_sync_acknowledgement_key")
            identity = (key.authority_id, key.key_id, key.key_version)
            if identity in index:
                raise ValueError("duplicate_offline_sync_acknowledgement_key")
            index[identity] = Ed25519PublicKey.from_public_bytes(key.public_key)

        checked_revocations = set()
        for item in revoked:
            if (
                type(item) is not tuple or len(item) != 3
                or not _text(item[0]) or not _text(item[1])
                or type(item[2]) is not int or item[2] <= 0
            ):
                raise ValueError("invalid_offline_sync_acknowledgement_revocation")
            checked_revocations.add(item)

        self._keys = MappingProxyType(index)
        self._revoked = frozenset(checked_revocations)
        self._clock = clock
        self._max_ttl = max_ttl_seconds
        self._clock_skew = clock_skew_seconds

    def verify(
        self,
        acknowledgement: OfflineSyncAcknowledgement,
        *,
        execution_id: str,
        envelope_digest: str,
        sequence: int,
        remote_state_version: str,
    ) -> bool:
        if type(acknowledgement) is not OfflineSyncAcknowledgement or not acknowledgement.is_well_formed():
            return False
        if (
            not _text(execution_id)
            or type(envelope_digest) is not str
            or _DIGEST_RE.fullmatch(envelope_digest) is None
            or type(sequence) is not int or sequence <= 0
            or not _text(remote_state_version)
            or acknowledgement.execution_id != execution_id
            or acknowledgement.envelope_digest != envelope_digest
            or acknowledgement.sequence != sequence
            or acknowledgement.remote_state_version != remote_state_version
        ):
            return False

        identity = (
            acknowledgement.authority_id,
            acknowledgement.key_id,
            acknowledgement.key_version,
        )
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
            acknowledgement.expires_at - acknowledgement.issued_at > self._max_ttl
            or acknowledgement.issued_at > now + self._clock_skew
            or now >= acknowledgement.expires_at
        ):
            return False
        try:
            public_key.verify(acknowledgement.signature, acknowledgement.statement())
        except (InvalidSignature, ValueError, TypeError):
            return False
        return True
