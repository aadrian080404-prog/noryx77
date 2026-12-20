import hashlib

from .state import NORYXState, StateStore
from .state_journal import StateJournal


def test_state_store_rehydrates_from_durable_journal(tmp_path):
    path = str(tmp_path / "state.db")
    digest = hashlib.sha256(b"input").hexdigest()
    state = NORYXState(input_digest=digest, goal="goal", confidence=1.0)

    journal = StateJournal(path)
    store = StateStore(journal=journal)
    committed = store.commit(
        state,
        execution_id="exec-1",
        task_id="task-1",
        verification_valid=True,
        verification_stage="runtime_result",
        principal_id="deterministic",
        principal_key_fingerprint="a" * 64,
    )
    journal.close()

    reopened_journal = StateJournal(path)
    reopened = StateStore(journal=reopened_journal)
    recovered = reopened.get("exec-1")
    assert recovered is not None
    assert recovered.sequence == committed.sequence == 1
    assert recovered.state.goal == "goal"
    reopened_journal.close()



def test_state_journal_rejects_noncanonical_state_before_commit(tmp_path):
    import pytest

    path = str(tmp_path / "noncanonical-state.db")
    journal = StateJournal(path)
    store = StateStore(journal=journal)
    digest = hashlib.sha256(b"input").hexdigest()

    for value in (float("nan"), float("inf"), object()):
        state = NORYXState(
            input_digest=digest,
            goal="goal",
            memory=[{"evidence": value}],
        )
        with pytest.raises((TypeError, ValueError)):
            store.commit(
                state,
                execution_id=f"exec-{len(store)}",
                task_id="task-1",
                verification_valid=True,
                verification_stage="runtime_result",
                principal_id="deterministic",
                principal_key_fingerprint="a" * 64,
            )
        assert len(store) == 0

    journal.close()


def test_state_store_does_not_publish_commit_when_journal_append_fails(tmp_path, monkeypatch):
    import pytest
    import sqlite3

    path = str(tmp_path / "state-append-rollback.db")
    journal = StateJournal(path)
    store = StateStore(journal=journal)
    digest = hashlib.sha256(b"input").hexdigest()
    state = NORYXState(input_digest=digest, goal="atomic publication", confidence=1.0)

    def reject_append(_commit):
        raise sqlite3.IntegrityError("injected_journal_append_failure")

    monkeypatch.setattr(journal, "append", reject_append)
    with pytest.raises(sqlite3.IntegrityError, match="injected_journal_append_failure"):
        store.commit(
            state,
            execution_id="exec-atomic",
            task_id="task-atomic",
            verification_valid=True,
            verification_stage="runtime_result",
            principal_id="deterministic",
            principal_key_fingerprint="b" * 64,
        )

    assert len(store) == 0
    assert store.version == 0
    assert journal.recover() == {}

    monkeypatch.undo()
    committed = store.commit(
        state,
        execution_id="exec-atomic",
        task_id="task-atomic",
        verification_valid=True,
        verification_stage="runtime_result",
        principal_id="deterministic",
        principal_key_fingerprint="b" * 64,
    )
    assert committed.sequence == 1
    assert store.version == 1
    assert journal.get("exec-atomic") == committed
    journal.close()


def test_journal_commit_holds_key_lifecycle_fence_until_publication(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor, TimeoutError
    from threading import Event
    import pytest
    from .crypto import AuthenticatedCipher, InMemoryKeyProvider
    from .key_lifecycle import KeyLifecycle

    lifecycle_path = str(tmp_path / "journal-key-lifecycle.sqlite")
    writer_lifecycle = KeyLifecycle(sqlite_path=lifecycle_path)
    writer_lifecycle.register("journal-key")
    revoker_lifecycle = KeyLifecycle(sqlite_path=lifecycle_path)
    journal = StateJournal(
        str(tmp_path / "encrypted-state.db"),
        cipher=AuthenticatedCipher(InMemoryKeyProvider({"journal-key": b"j" * 32})),
        key_id="journal-key",
        key_lifecycle=writer_lifecycle,
    )
    store = StateStore(journal=journal)
    entered_serialize = Event()
    continue_write = Event()
    original_serialize = journal._serialize_state

    def blocking_serialize(commit):
        entered_serialize.set()
        if not continue_write.wait(timeout=3):
            raise TimeoutError("test_write_gate_timeout")
        return original_serialize(commit)

    monkeypatch.setattr(journal, "_serialize_state", blocking_serialize)
    digest = hashlib.sha256(b"fenced-input").hexdigest()
    state = NORYXState(input_digest=digest, goal="fenced commit", confidence=1.0)

    def commit():
        return store.commit(
            state,
            execution_id="exec-fenced",
            task_id="task-fenced",
            verification_valid=True,
            verification_stage="runtime_result",
            principal_id="deterministic",
            principal_key_fingerprint="c" * 64,
        )

    def retire():
        return revoker_lifecycle.retire("journal-key")

    with ThreadPoolExecutor(max_workers=2) as pool:
        commit_future = pool.submit(commit)
        assert entered_serialize.wait(timeout=2)
        retire_future = pool.submit(retire)
        with pytest.raises(TimeoutError):
            retire_future.result(timeout=0.1)
        continue_write.set()
        committed = commit_future.result(timeout=3)
        retired = retire_future.result(timeout=3)

    assert committed.sequence == 1
    assert retired.state.value == "retiring"
    assert store.get("exec-fenced") == committed
    journal.close()
    writer_lifecycle.close()
    revoker_lifecycle.close()



def test_state_journal_rejects_cipher_envelope_with_unbound_aad(tmp_path):
    import pytest
    from core.crypto import AuthenticatedCipher, EncryptedEnvelope, InMemoryKeyProvider

    class MisboundCipher(AuthenticatedCipher):
        def encrypt(self, plaintext, *, key_id, aad=b""):
            return EncryptedEnvelope(
                key_id=key_id,
                nonce=b"n" * 12,
                ciphertext=b"c" * 16,
                aad=b"attacker-controlled-aad",
            )

    journal = StateJournal(
        str(tmp_path / "misbound-cipher.db"),
        cipher=MisboundCipher(InMemoryKeyProvider({"journal-key": b"k" * 32})),
        key_id="journal-key",
        require_encryption=True,
    )
    store = StateStore(journal=journal)
    digest = hashlib.sha256(b"misbound").hexdigest()
    state = NORYXState(input_digest=digest, goal="reject unbound envelope", confidence=1.0)

    with pytest.raises(RuntimeError, match="state_journal_encryption_envelope_invalid"):
        store.commit(
            state,
            execution_id="exec-misbound",
            task_id="task-misbound",
            verification_valid=True,
            verification_stage="runtime_result",
            principal_id="principal",
            principal_key_fingerprint="d" * 64,
        )

    assert len(store) == 0
    assert journal.recover() == {}
    journal.close()
