import pytest

from core.crypto import (
    AuthenticatedCipher,
    EncryptedEnvelope,
    InMemoryKeyProvider,
    KeyLifecycleKeyProvider,
    KEY_SIZE,
    KEY_VERSIONED_CRYPTO_VERSION,
)
from core.key_lifecycle import ExternalKeyBoundary, KeyLifecycle
from core.secure_storage import EncryptedRecordStore


class _TestExternalBoundary(ExternalKeyBoundary):
    def __init__(self):
        self.keys = {}

    def add(self, key_id, version, material):
        self.keys[(key_id, version)] = material

    def get_key(self, key_id, version):
        try:
            return self.keys[(key_id, version)]
        except KeyError:
            raise KeyError("unknown_external_key_version") from None


def _versioned_cipher(lifecycle, boundary):
    return AuthenticatedCipher(KeyLifecycleKeyProvider(lifecycle, boundary))


def test_new_envelopes_authenticate_the_exact_key_version():
    lifecycle = KeyLifecycle()
    lifecycle.register("memory-root")
    boundary = _TestExternalBoundary()
    boundary.add("memory-root", 1, b"A" * KEY_SIZE)
    cipher = _versioned_cipher(lifecycle, boundary)

    first = cipher.encrypt(b"before rotation", key_id="memory-root")
    assert first.version == KEY_VERSIONED_CRYPTO_VERSION
    assert first.key_version == 1
    assert cipher.decrypt(first) == b"before rotation"

    lifecycle.rotate("memory-root")
    boundary.add("memory-root", 2, b"B" * KEY_SIZE)
    second = cipher.encrypt(b"after rotation", key_id="memory-root")
    assert second.key_version == 2

    assert cipher.decrypt(first) == b"before rotation"
    assert cipher.decrypt(second) == b"after rotation"

    lifecycle.revoke_version("memory-root", 1)
    with pytest.raises(PermissionError, match="key_version_revoked"):
        cipher.decrypt(first)
    assert cipher.decrypt(second) == b"after rotation"
    lifecycle.close()


def test_versioned_envelope_refuses_unversioned_key_provider():
    envelope = EncryptedEnvelope(
        key_id="k1", nonce=b"N" * 12, ciphertext=b"C" * 16,
        version=KEY_VERSIONED_CRYPTO_VERSION, key_version=1,
    )
    cipher = AuthenticatedCipher(InMemoryKeyProvider({"k1": b"K" * KEY_SIZE}))
    with pytest.raises(PermissionError, match="versioned_key_provider_required"):
        cipher.decrypt(envelope)


def test_legacy_v1_ciphertext_is_denied_when_rotation_makes_version_ambiguous():
    legacy = AuthenticatedCipher(
        InMemoryKeyProvider({"legacy-root": b"L" * KEY_SIZE})
    ).encrypt(b"legacy payload", key_id="legacy-root")

    lifecycle = KeyLifecycle()
    lifecycle.register("legacy-root")
    boundary = _TestExternalBoundary()
    boundary.add("legacy-root", 1, b"L" * KEY_SIZE)
    cipher = _versioned_cipher(lifecycle, boundary)
    assert cipher.decrypt(legacy) == b"legacy payload"

    lifecycle.rotate("legacy-root")
    boundary.add("legacy-root", 2, b"M" * KEY_SIZE)
    with pytest.raises(PermissionError, match="legacy_ciphertext_key_version_ambiguous"):
        cipher.decrypt(legacy)
    lifecycle.close()


def test_encrypted_record_store_persists_key_version_and_reads_after_restart(tmp_path):
    lifecycle = KeyLifecycle()
    lifecycle.register("record-root")
    boundary = _TestExternalBoundary()
    boundary.add("record-root", 1, b"R" * KEY_SIZE)
    cipher = _versioned_cipher(lifecycle, boundary)
    database = str(tmp_path / "versioned-records.sqlite")

    store = EncryptedRecordStore(cipher, namespace="test", sqlite_path=database)
    store.put("record-1", b"confidential", key_id="record-root")
    envelope = store.snapshot_ciphertext()[0].envelope
    assert envelope.version == KEY_VERSIONED_CRYPTO_VERSION
    assert envelope.key_version == 1
    store.close()

    reopened = EncryptedRecordStore(cipher, namespace="test", sqlite_path=database)
    assert reopened.get("record-1") == b"confidential"
    assert reopened.snapshot_ciphertext()[0].envelope.key_version == 1
    reopened.close()
    lifecycle.close()


def test_nested_active_key_guards_reuse_sqlite_transaction(tmp_path):
    lifecycle = KeyLifecycle(sqlite_path=str(tmp_path / "nested-guard.sqlite"))
    lifecycle.register("nested-root")
    with lifecycle.active_key_guard("nested-root") as outer:
        with lifecycle.active_key_guard("nested-root") as inner:
            assert outer == inner
            assert lifecycle._db.in_transaction
    assert not lifecycle._db.in_transaction
    lifecycle.close()
