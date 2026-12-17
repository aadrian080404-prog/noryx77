"""Authenticated encryption and key lifecycle primitives for NORYX7."""

from __future__ import annotations

from dataclasses import dataclass
import secrets
from typing import Final

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .key_lifecycle import ExternalKeyBoundary, KeyLifecycle


KEY_SIZE: Final[int] = 32
NONCE_SIZE: Final[int] = 12
TAG_SIZE: Final[int] = 16
MAX_PLAINTEXT_SIZE: Final[int] = 64 * 1024 * 1024
MAX_KEY_ID_BYTES: Final[int] = 256
MAX_AAD_SIZE: Final[int] = 64 * 1024
CRYPTO_VERSION: Final[int] = 1
KEY_VERSIONED_CRYPTO_VERSION: Final[int] = 2
MAX_KEY_VERSION: Final[int] = (1 << 64) - 1
ALGORITHM: Final[str] = "AES-256-GCM"


def _validate_key_id(key_id: object) -> bool:
    if type(key_id) is not str or not key_id.strip():
        return False
    try:
        return len(key_id.encode("utf-8")) <= MAX_KEY_ID_BYTES
    except UnicodeEncodeError:
        return False


def derive_subkey(root_key: bytes, *, salt: bytes, context: bytes) -> bytes:
    """Derive a domain-separated AES-256 key using the vetted HKDF primitive."""
    if not isinstance(root_key, bytes) or len(root_key) != KEY_SIZE:
        raise ValueError("root_key_required")
    if not isinstance(salt, bytes) or not salt:
        raise ValueError("hkdf_salt_required")
    if not isinstance(context, bytes) or not context:
        raise ValueError("hkdf_context_required")
    return HKDF(
        algorithm=hashes.SHA256(),
        length=KEY_SIZE,
        salt=salt,
        info=b"noryx7/v1/" + context,
    ).derive(root_key)


@dataclass(frozen=True)
class EncryptedEnvelope:
    """AES-256-GCM ciphertext with authenticated version and key identity."""

    key_id: str
    nonce: bytes
    ciphertext: bytes
    aad: bytes = b""
    version: int = CRYPTO_VERSION
    algorithm: str = ALGORITHM
    key_version: int | None = None

    def is_well_formed(self) -> bool:
        versioned_key_metadata_valid = (
            self.key_version is None if self.version == CRYPTO_VERSION else
            type(self.key_version) is int and 1 <= self.key_version <= MAX_KEY_VERSION
        )
        return (
            _validate_key_id(self.key_id)
            and type(self.nonce) is bytes and len(self.nonce) == NONCE_SIZE
            and type(self.ciphertext) is bytes
            and TAG_SIZE <= len(self.ciphertext) <= MAX_PLAINTEXT_SIZE + TAG_SIZE
            and type(self.aad) is bytes and len(self.aad) <= MAX_AAD_SIZE
            and type(self.version) is int
            and self.version in (CRYPTO_VERSION, KEY_VERSIONED_CRYPTO_VERSION)
            and versioned_key_metadata_valid
            and type(self.algorithm) is str and self.algorithm == ALGORITHM
        )


class KeyProvider:
    """External key boundary; implementations must not expose key material."""

    def get_key(self, key_id: str) -> bytes:
        raise NotImplementedError


class VersionedKeyProvider(KeyProvider):
    """Provider contract for envelopes bound to one exact lifecycle key version."""

    def encrypt_with_active_key(self, key_id: str, operation):
        raise NotImplementedError

    def get_versioned_key(self, key_id: str, key_version: int) -> bytes:
        raise NotImplementedError

    def decrypt_with_versioned_key(self, key_id: str, key_version: int, operation):
        raise NotImplementedError

    def decrypt_with_legacy_key(self, key_id: str, operation):
        raise NotImplementedError


class KeyLifecycleKeyProvider(VersionedKeyProvider):
    """Bridge lifecycle policy to an external versioned key-custody boundary.

    New encryption runs while the active-key guard remains held. Historical
    decryption resolves only the exact key version authenticated by the envelope.
    Legacy v1 envelopes are accepted only while their key version is unambiguous.
    """

    def __init__(self, lifecycle: KeyLifecycle, boundary: ExternalKeyBoundary):
        if type(lifecycle) is not KeyLifecycle:
            raise ValueError("key_lifecycle_required")
        if not isinstance(boundary, ExternalKeyBoundary):
            raise ValueError("external_key_boundary_required")
        self.lifecycle = lifecycle
        self.boundary = boundary

    @staticmethod
    def _validate_material(material: object) -> bytes:
        if type(material) is not bytes or len(material) != KEY_SIZE:
            raise PermissionError("external_key_material_invalid")
        return material

    def encrypt_with_active_key(self, key_id: str, operation):
        if not callable(operation):
            raise TypeError("key_operation_required")
        with self.lifecycle.active_key_guard(key_id) as record:
            try:
                material = self.boundary.get_key(record.key_id, record.version)
            except Exception:
                raise PermissionError("external_key_resolution_failed") from None
            material = self._validate_material(material)
            return record.version, operation(material, record.version)

    def get_versioned_key(self, key_id: str, key_version: int) -> bytes:
        _record, material = self.lifecycle.resolve_decryption_key(
            key_id, key_version, self.boundary,
            min_bytes=KEY_SIZE, max_bytes=KEY_SIZE,
        )
        return self._validate_material(material)

    def decrypt_with_versioned_key(self, key_id: str, key_version: int, operation):
        if not callable(operation):
            raise TypeError("key_operation_required")
        with self.lifecycle.decryption_key_guard(key_id, key_version) as record:
            try:
                material = self.boundary.get_key(record.key_id, record.version)
            except Exception:
                raise PermissionError("external_key_resolution_failed") from None
            return operation(self._validate_material(material))

    def decrypt_with_legacy_key(self, key_id: str, operation):
        if not callable(operation):
            raise TypeError("key_operation_required")
        versions = tuple(
            record.version for record in self.lifecycle.history()
            if record.key_id == key_id
        )
        if not versions:
            raise KeyError("unknown_key_id")
        if len(versions) != 1:
            raise PermissionError("legacy_ciphertext_key_version_ambiguous")
        return self.decrypt_with_versioned_key(key_id, versions[0], operation)

    def get_key(self, key_id: str) -> bytes:
        versions = tuple(
            record.version for record in self.lifecycle.history()
            if record.key_id == key_id
        )
        if not versions:
            raise KeyError("unknown_key_id")
        if len(versions) != 1:
            raise PermissionError("legacy_ciphertext_key_version_ambiguous")
        return self.get_versioned_key(key_id, versions[0])


class InMemoryKeyProvider(KeyProvider):
    """Test-only provider; production keys belong in a KMS/secret boundary."""

    def __init__(self, keys: dict[str, bytes] | None = None):
        self._keys: dict[str, bytes] = {}
        for key_id, key in (keys or {}).items():
            self.add(key_id, key)

    def add(self, key_id: str, key: bytes) -> None:
        if not _validate_key_id(key_id):
            raise ValueError("invalid_key_id")
        if not isinstance(key, bytes) or len(key) != KEY_SIZE:
            raise ValueError("aes256_key_required")
        if key_id in self._keys:
            raise ValueError("key_id_already_registered")
        self._keys[key_id] = bytes(key)

    def get_key(self, key_id: str) -> bytes:
        if not _validate_key_id(key_id):
            raise ValueError("invalid_key_id")
        key = self._keys.get(key_id)
        if key is None:
            raise KeyError("unknown_key_id")
        return bytes(key)


class AuthenticatedCipher:
    """AES-256-GCM with authenticated envelope and exact key-version binding."""

    _AAD_PREFIX_V1: Final[bytes] = b"noryx7/aes-256-gcm/v1/"
    _AAD_PREFIX_V2: Final[bytes] = b"noryx7/aes-256-gcm/v2/"

    def __init__(self, provider: KeyProvider):
        if not isinstance(provider, KeyProvider):
            raise ValueError("key_provider_required")
        self.provider = provider

    @classmethod
    def _effective_aad(
        cls, key_id: str, aad: bytes, *,
        version: int = CRYPTO_VERSION, key_version: int | None = None,
    ) -> bytes:
        identity = key_id.encode("utf-8") + b"\x00"
        if version == CRYPTO_VERSION and key_version is None:
            return cls._AAD_PREFIX_V1 + identity + aad
        if (
            version == KEY_VERSIONED_CRYPTO_VERSION
            and type(key_version) is int
            and 1 <= key_version <= MAX_KEY_VERSION
        ):
            return (
                cls._AAD_PREFIX_V2 + identity
                + key_version.to_bytes(8, "big") + b"\x00" + aad
            )
        raise ValueError("invalid_cipher_key_version_metadata")

    def encrypt(self, plaintext: bytes, *, key_id: str, aad: bytes = b"") -> EncryptedEnvelope:
        if not isinstance(plaintext, bytes):
            raise TypeError("plaintext_must_be_bytes")
        if len(plaintext) > MAX_PLAINTEXT_SIZE:
            raise ValueError("plaintext_size_exceeded")
        if type(aad) is not bytes:
            raise TypeError("aad_must_be_bytes")
        if len(aad) > MAX_AAD_SIZE:
            raise ValueError("aad_size_exceeded")
        if not _validate_key_id(key_id):
            raise ValueError("invalid_key_id")

        def seal(key: bytes, key_version: int | None, version: int) -> EncryptedEnvelope:
            if type(key) is not bytes or len(key) != KEY_SIZE:
                raise ValueError("aes256_key_required")
            nonce = secrets.token_bytes(NONCE_SIZE)
            effective_aad = self._effective_aad(
                key_id, aad, version=version, key_version=key_version,
            )
            ciphertext = AESGCM(key).encrypt(nonce, plaintext, effective_aad)
            return EncryptedEnvelope(
                key_id, nonce, ciphertext, aad, version, ALGORITHM, key_version,
            )

        if isinstance(self.provider, VersionedKeyProvider):
            key_version, envelope = self.provider.encrypt_with_active_key(
                key_id,
                lambda key, version: seal(
                    key, version, KEY_VERSIONED_CRYPTO_VERSION,
                ),
            )
            if (
                type(key_version) is not int
                or envelope.key_version != key_version
                or not envelope.is_well_formed()
            ):
                raise PermissionError("versioned_key_provider_contract_invalid")
            return envelope

        return seal(self.provider.get_key(key_id), None, CRYPTO_VERSION)

    def decrypt(self, envelope: EncryptedEnvelope) -> bytes:
        if type(envelope) is not EncryptedEnvelope or not envelope.is_well_formed():
            raise ValueError("invalid_encrypted_envelope")

        effective_aad = self._effective_aad(
            envelope.key_id, envelope.aad,
            version=envelope.version, key_version=envelope.key_version,
        )

        def open_with_key(key: bytes) -> bytes:
            if type(key) is not bytes or len(key) != KEY_SIZE:
                raise ValueError("aes256_key_required")
            try:
                return AESGCM(key).decrypt(
                    envelope.nonce, envelope.ciphertext, effective_aad,
                )
            except InvalidTag as exc:
                raise ValueError("ciphertext_authentication_failed") from exc

        if envelope.version == KEY_VERSIONED_CRYPTO_VERSION:
            if not isinstance(self.provider, VersionedKeyProvider):
                raise PermissionError("versioned_key_provider_required")
            return self.provider.decrypt_with_versioned_key(
                envelope.key_id, envelope.key_version, open_with_key,
            )
        if isinstance(self.provider, VersionedKeyProvider):
            return self.provider.decrypt_with_legacy_key(
                envelope.key_id, open_with_key,
            )
        return open_with_key(self.provider.get_key(envelope.key_id))
