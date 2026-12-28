import pytest

from core.memory import MemoryItem
from core.runtime import NORYXRuntime
from core.state import NORYXState, StateStore
from core.state_journal import StateJournal


def test_runtime_startup_rehydrates_memory_from_durable_state_journal(tmp_path):
    journal_path = str(tmp_path / "state.sqlite3")
    execution_id = "recovery-execution-001"
    task_id = "recovery-task-001"
    expected_answer = "committed answer recovered after restart"

    journal = StateJournal(journal_path)
    state_store = StateStore(journal=journal)
    state_store.commit(
        NORYXState(
            input_digest="a" * 64,
            goal="recover committed memory",
            final_answer=expected_answer,
            status="verified",
        ),
        execution_id=execution_id,
        task_id=task_id,
        verification_valid=True,
        verification_stage="runtime_result",
        principal_id="trusted-worker",
        principal_key_fingerprint="b" * 64,
    )
    journal.close()

    runtime = NORYXRuntime(state_journal_path=journal_path)
    try:
        task_memory = runtime.memory.get(
            f"task:{execution_id}:{task_id}",
            execution_id=execution_id,
        )
        final_memory = runtime.memory.get(
            f"execution:{execution_id}:final",
            execution_id=execution_id,
        )
        assert task_memory is not None
        assert final_memory is not None
        assert task_memory.content == expected_answer
        assert final_memory.content == expected_answer

        replay = runtime.reconcile_committed_memory()
        assert replay["commits_checked"] == 1
        assert replay["commits_complete"] == 1
        assert replay["records_repaired"] == 0
    finally:
        runtime.close()



def test_memory_recovery_rejects_conflict_without_partial_batch_repair(tmp_path):
    journal_path = str(tmp_path / "state-conflict.sqlite3")
    execution_id = "recovery-conflict-execution"
    task_id = "recovery-conflict-task"
    expected_answer = "authoritative committed answer"

    journal = StateJournal(journal_path)
    StateStore(journal=journal).commit(
        NORYXState(
            input_digest="c" * 64,
            goal="recover without overwriting conflicting memory",
            final_answer=expected_answer,
            status="verified",
        ),
        execution_id=execution_id,
        task_id=task_id,
        verification_valid=True,
        verification_stage="runtime_result",
        principal_id="trusted-worker",
        principal_key_fingerprint="d" * 64,
    )
    journal.close()

    runtime = NORYXRuntime(state_journal_path=journal_path)
    task_memory_id = f"task:{execution_id}:{task_id}"
    final_memory_id = f"execution:{execution_id}:final"
    try:
        # Corrupt one existing record and remove its batch companion. Recovery
        # must reject the conflict before inserting any missing companion.
        runtime.memory.put(MemoryItem(
            task_memory_id,
            "conflicting non-authoritative answer",
            kind="working", source=task_id, importance=0.5,
            execution_id=execution_id,
        ))
        assert runtime.memory.delete(final_memory_id) is True

        with pytest.raises(ValueError, match="committed_memory_record_conflict"):
            runtime.reconcile_committed_memory()

        conflicting = runtime.memory.get(task_memory_id, execution_id=execution_id)
        assert conflicting is not None
        assert conflicting.content == "conflicting non-authoritative answer"
        assert runtime.memory.get(final_memory_id, execution_id=execution_id) is None
    finally:
        runtime.close()
