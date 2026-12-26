import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import Event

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
from core.state import NORYXState, StateCommit
from core.state_journal import StateJournal


class _TestExternalBoundary(ExternalKeyBoundary):
    def __init__(self):
        self.keys = {}
        self.entered = None
        self.release = None

    def add(self, key_id, version, material):
        self.keys[(key_id, version)] = material

    def get_key(self, key_id, version):
        if self.entered is not None:
            self.entered.set()
            if not self.release.wait(timeout=5):
                raise TimeoutError("test_external_key_boundary_timeout")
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



def test_state_journal_persists_exact_key_version_across_rotation_and_revocation(tmp_path):
    lifecycle = KeyLifecycle()
    lifecycle.register("state-root")
    boundary = _TestExternalBoundary()
    boundary.add("state-root", 1, b"S" * KEY_SIZE)
    cipher = _versioned_cipher(lifecycle, boundary)
    journal = StateJournal(
        str(tmp_path / "versioned-state.sqlite"),
        cipher=cipher,
        key_id="state-root",
        require_encryption=True,
        key_lifecycle=lifecycle,
    )
    state = NORYXState(
        input_digest=hashlib.sha256(b"verified-input").hexdigest(),
        goal="version-bound recovery",
        confidence=1.0,
    )
    commit = StateCommit(
        execution_id="versioned-execution",
        task_id="versioned-task",
        state=state,
        verification_stage="runtime_result",
        sequence=1,
        principal_id="principal-1",
        principal_key_fingerprint="a" * 64,
    )
    journal.append(commit)

    stored_json = journal._db.execute(
        "SELECT state_json FROM state_commits WHERE execution_id=?",
        ("versioned-execution",),
    ).fetchone()[0]
    envelope = json.loads(stored_json)
    assert envelope["version"] == KEY_VERSIONED_CRYPTO_VERSION
    assert envelope["key_version"] == 1

    lifecycle.rotate("state-root")
    boundary.add("state-root", 2, b"T" * KEY_SIZE)
    recovered = journal.recover()
    assert recovered["versioned-execution"] == commit

    lifecycle.revoke_version("state-root", 1)
    with pytest.raises(RuntimeError, match="state_journal_decryption_failed"):
        journal.recover()
    journal.close()
    lifecycle.close()


def test_versioned_decryption_holds_revocation_fence_until_key_use_finishes(tmp_path):
    lifecycle_path = str(tmp_path / "decrypt-revocation.sqlite")
    writer = KeyLifecycle(sqlite_path=lifecycle_path)
    writer.register("race-root")
    revoker = KeyLifecycle(sqlite_path=lifecycle_path)
    boundary = _TestExternalBoundary()
    boundary.add("race-root", 1, b"Q" * KEY_SIZE)
    cipher = _versioned_cipher(writer, boundary)
    envelope = cipher.encrypt(b"decrypt under fence", key_id="race-root")

    entered = Event()
    release = Event()
    boundary.entered = entered
    boundary.release = release
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            decrypt_future = pool.submit(cipher.decrypt, envelope)
            assert entered.wait(timeout=3)
            revoke_future = pool.submit(revoker.revoke_version, "race-root", 1)
            with pytest.raises(TimeoutError):
                revoke_future.result(timeout=0.1)
            release.set()
            assert decrypt_future.result(timeout=3) == b"decrypt under fence"
            assert revoke_future.result(timeout=3).state.value == "revoked"
    finally:
        release.set()
        writer.close()
        revoker.close()



def test_lifecycle_provider_never_exports_raw_key_material():
    lifecycle = KeyLifecycle()
    lifecycle.register("no-export-root")
    boundary = _TestExternalBoundary()
    boundary.add("no-export-root", 1, b"X" * KEY_SIZE)
    provider = KeyLifecycleKeyProvider(lifecycle, boundary)
    with pytest.raises(PermissionError, match="scoped_key_operation_required"):
        provider.get_versioned_key("no-export-root", 1)
    with pytest.raises(PermissionError, match="scoped_key_operation_required"):
        provider.get_key("no-export-root")
    cipher = AuthenticatedCipher(provider)
    envelope = cipher.encrypt(b"still works", key_id="no-export-root")
    assert cipher.decrypt(envelope) == b"still works"
    lifecycle.close()



def test_in_memory_active_key_guard_discards_result_after_reentrant_revocation():
    lifecycle = KeyLifecycle()
    lifecycle.register("reentrant-active")

    class RevokingBoundary(ExternalKeyBoundary):
        def get_key(self, key_id, version):
            lifecycle.revoke(key_id)
            return b"Z" * KEY_SIZE

    provider = KeyLifecycleKeyProvider(lifecycle, RevokingBoundary())
    cipher = AuthenticatedCipher(provider)
    with pytest.raises(PermissionError, match="key_lifecycle_changed_during_use"):
        cipher.encrypt(b"must-not-be-published", key_id="reentrant-active")
    lifecycle.close()


def test_in_memory_decryption_guard_discards_plaintext_after_reentrant_revocation():
    lifecycle = KeyLifecycle()
    lifecycle.register("reentrant-decrypt")
    boundary = _TestExternalBoundary()
    boundary.add("reentrant-decrypt", 1, b"Y" * KEY_SIZE)
    envelope = _versioned_cipher(lifecycle, boundary).encrypt(
        b"must-not-be-returned", key_id="reentrant-decrypt",
    )

    class RevokingBoundary(ExternalKeyBoundary):
        def get_key(self, key_id, version):
            lifecycle.revoke_version(key_id, version)
            return b"Y" * KEY_SIZE

    provider = KeyLifecycleKeyProvider(lifecycle, RevokingBoundary())
    with pytest.raises(PermissionError, match="key_lifecycle_changed_during_use"):
        AuthenticatedCipher(provider).decrypt(envelope)
    lifecycle.close()
