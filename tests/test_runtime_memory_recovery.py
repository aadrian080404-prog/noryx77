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
