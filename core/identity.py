"""Cryptographic agent identity, trust anchors, and signed attestation primitives."""

from __future__ import annotations

from dataclasses import dataclass
import threading
from typing import Callable, Final, TypeVar

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


IDENTITY_VERSION: Final[int] = 1
PUBLIC_KEY_SIZE: Final[int] = 32
SIGNATURE_SIZE: Final[int] = 64
MAX_ID_SIZE: Final[int] = 1024
MAX_STATEMENT_SIZE: Final[int] = 16 * 1024 * 1024
_DOMAIN: Final[bytes] = b"noryx7/agent-identity/v1/"
T = TypeVar("T")


def _identity_field(value: str) -> bytes:
    if type(value) is not str:
        raise TypeError("identity_field_must_be_exact_text")
    encoded = value.encode("utf-8")
    if not encoded or len(encoded) > MAX_ID_SIZE:
        raise ValueError("identity_field_size_exceeded")
    return len(encoded).to_bytes(4, "big") + encoded


@dataclass(frozen=True)
class AgentIdentity:
    agent_id: str
    public_key: bytes
    version: int = IDENTITY_VERSION

    def is_well_formed(self) -> bool:
        if type(self.agent_id) is not str:
            return False
        try:
            encoded_agent_id = self.agent_id.encode("utf-8")
        except UnicodeEncodeError:
            return False
        return (
            bool(self.agent_id.strip())
            and len(encoded_agent_id) <= MAX_ID_SIZE
            and type(self.public_key) is bytes
            and len(self.public_key) == PUBLIC_KEY_SIZE
            and type(self.version) is int
            and self.version == IDENTITY_VERSION
        )


@dataclass(frozen=True)
class AgentAttestation:
    identity: AgentIdentity
    statement: bytes
    signature: bytes

    def is_well_formed(self) -> bool:
        return (
            type(self.identity) is AgentIdentity
            and self.identity.is_well_formed()
            and type(self.statement) is bytes
            and len(self.statement) <= MAX_STATEMENT_SIZE
            and type(self.signature) is bytes
            and len(self.signature) == SIGNATURE_SIZE
        )


def _identity_bytes(identity: AgentIdentity) -> bytes:
    if not identity.is_well_formed():
        raise ValueError("invalid_agent_identity")
    return _DOMAIN + identity.version.to_bytes(2, "big") + _identity_field(identity.agent_id) + identity.public_key


def _attestation_message(identity: AgentIdentity, statement: bytes) -> bytes:
    if type(statement) is not bytes:
        raise TypeError("statement_must_be_exact_bytes")
    if len(statement) > MAX_STATEMENT_SIZE:
        raise ValueError("statement_size_exceeded")
    return _identity_bytes(identity) + len(statement).to_bytes(8, "big") + statement


class IdentityRegistry:
    """Explicit trust-anchor registry mapping agent IDs to approved public keys."""

    def __init__(self):
        self._keys: dict[str, bytes] = {}
        self._lock = threading.RLock()

    def register(self, identity: AgentIdentity) -> None:
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            raise ValueError("invalid_agent_identity")
        with self._lock:
            if identity.agent_id in self._keys:
                raise ValueError("agent_identity_already_registered")
            self._keys[identity.agent_id] = bytes(identity.public_key)

    def revoke(self, agent_id: str) -> None:
        if type(agent_id) is not str or not agent_id.strip():
            raise ValueError("invalid_agent_id")
        with self._lock:
            self._keys.pop(agent_id, None)

    def is_trusted(self, identity: AgentIdentity) -> bool:
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            return False
        with self._lock:
            return self._keys.get(identity.agent_id) == identity.public_key

    def with_trusted_identity(self, agent_id: str, callback: Callable[[AgentIdentity], T]) -> T:
        """Run a short verification/commit critical section against one live key.

        Revocation and key replacement cannot interleave with the callback. The
        callback is intended for bounded cryptographic verification and state
        commit only; it must not perform external I/O or invoke agent code.
        """
        if type(agent_id) is not str or not agent_id.strip():
            raise ValueError("invalid_agent_id")
        if not callable(callback):
            raise TypeError("callback must be callable")
        with self._lock:
            public_key = self._keys.get(agent_id)
            if public_key is None:
                raise PermissionError("agent_identity_not_trusted")
            return callback(AgentIdentity(agent_id, bytes(public_key)))


class AgentIdentityAuthority:
    """Creates and verifies Ed25519-backed agent identities and attestations."""

    @staticmethod
    def generate(agent_id: str) -> tuple[AgentIdentity, Ed25519PrivateKey]:
        if type(agent_id) is not str or not agent_id.strip():
            raise ValueError("invalid_agent_id")
        try:
            encoded_agent_id = agent_id.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("invalid_agent_id") from None
        if len(encoded_agent_id) > MAX_ID_SIZE:
            raise ValueError("agent_id_size_exceeded")
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        return AgentIdentity(agent_id, public_key), private_key

    @staticmethod
    def sign(identity: AgentIdentity, private_key: Ed25519PrivateKey, statement: bytes) -> AgentAttestation:
        if type(identity) is not AgentIdentity or not identity.is_well_formed() or not isinstance(private_key, Ed25519PrivateKey):
            raise ValueError("invalid_identity_signing_context")
        raw_public = private_key.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        if raw_public != identity.public_key:
            raise ValueError("identity_private_key_mismatch")
        signature = private_key.sign(_attestation_message(identity, statement))
        return AgentAttestation(identity, bytes(statement), signature)

    @staticmethod
    def verify(attestation: AgentAttestation, registry: IdentityRegistry | None = None) -> bool:
        if type(attestation) is not AgentAttestation or not attestation.is_well_formed():
            return False
        if registry is not None:
            if type(registry) is not IdentityRegistry or not registry.is_trusted(attestation.identity):
                return False
        try:
            Ed25519PublicKey.from_public_bytes(attestation.identity.public_key).verify(
                attestation.signature,
                _attestation_message(attestation.identity, attestation.statement),
            )
            return True
        except (InvalidSignature, ValueError, TypeError):
            return False

    @staticmethod
    def verify_identity(identity: AgentIdentity, registry: IdentityRegistry | None = None) -> bool:
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            return False
        if registry is None:
            return True
        return type(registry) is IdentityRegistry and registry.is_trusted(identity)
