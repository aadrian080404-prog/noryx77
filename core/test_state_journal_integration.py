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
