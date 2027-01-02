import pytest

from core.interaction_context import InteractionContext
from core.recovery import RecoveryState
from core.runtime import NORYXRuntime
from core.user_understanding import SignalKind, UserSignal
from core.orchestration import OrchestrationStage


def _context():
    signal = UserSignal(SignalKind.FORMAT, "detailed", 0.8, ("runtime-test",))
    return InteractionContext("profile-runtime", (signal,), "ctx-runtime")


def test_runtime_and_hypersynth_share_the_same_recovery_controller():
    runtime = NORYXRuntime()
    assert runtime.hypersynth.recovery is runtime.recovery
    assert runtime.security.recovery is runtime.recovery
    assert runtime.hypersynth.security.recovery is runtime.recovery


def test_runtime_rejection_helper_is_terminal_and_fail_closed():
    runtime = NORYXRuntime()
    task = pytest.importorskip("core.contracts").TaskSpec(
        "runtime-reject-test", "compute", "test objective", "test input"
    )
    envelope = runtime._context_envelope(task, _context(), "exec-runtime")
    rejected = runtime._rejection(envelope, task.task_id, "test_failure", runtime.audit)
    assert rejected["status"] == "rejected"
    assert rejected["orchestration_stage"] == OrchestrationStage.REJECTED.value


def test_recovery_state_blocks_hypersynth_execution_before_cognition():
    runtime = NORYXRuntime()
    runtime.recovery.incident()
    assert runtime.recovery.state is RecoveryState.INCIDENT
    task = pytest.importorskip("core.contracts").TaskSpec(
        "runtime-recovery-test", "compute", "test objective", "test input"
    )
    result = runtime.run_hypersynth(task, _context())
    assert result["status"] == "rejected"
    assert result["reason"] == "recovery_state_denies_execution"


def test_recovery_transition_after_aggregate_verification_blocks_final_state_commit(monkeypatch):
    from core.contracts import TaskSpec

    runtime = NORYXRuntime()
    task = TaskSpec(
        "recovery-commit-fence-task",
        "compute",
        "produce a deterministic verified result",
        "bounded input",
        verification_requirements=("agent_result",),
        execution_id="recovery-commit-fence-execution",
    )
    committed = []
    original_commit = runtime.state.commit

    def observe_commit(*args, **kwargs):
        committed.append((args, kwargs))
        return original_commit(*args, **kwargs)

    monkeypatch.setattr(runtime.state, "commit", observe_commit)
    original_aggregate = runtime.verifier.verify_agent_results

    def incident_after_aggregate(*args, **kwargs):
        result = original_aggregate(*args, **kwargs)
        runtime.recovery.incident()
        return result

    monkeypatch.setattr(runtime.verifier, "verify_agent_results", incident_after_aggregate)

    result = runtime.run(task)

    assert result["status"] == "rejected"
    assert result["reason"] == "state_commit_failed"
    assert committed == []
    assert len(runtime.state) == 0

def test_identity_revocation_after_aggregate_verification_blocks_final_state_commit(monkeypatch):
    from core.contracts import TaskSpec

    runtime = NORYXRuntime()
    task = TaskSpec(
        "identity-commit-fence-task",
        "compute",
        "produce a deterministic verified result",
        "bounded input",
        verification_requirements=("agent_result",),
        execution_id="identity-commit-fence-execution",
    )
    committed = []
    original_commit = runtime.state.commit

    def observe_commit(*args, **kwargs):
        committed.append((args, kwargs))
        return original_commit(*args, **kwargs)

    monkeypatch.setattr(runtime.state, "commit", observe_commit)
    original_aggregate = runtime.verifier.verify_agent_results

    def revoke_after_aggregate(*args, **kwargs):
        result = original_aggregate(*args, **kwargs)
        runtime.identity_registry.revoke("deterministic")
        return result

    monkeypatch.setattr(runtime.verifier, "verify_agent_results", revoke_after_aggregate)

    result = runtime.run(task)

    assert result["status"] == "rejected"
    assert result["reason"] == "state_commit_failed"
    assert committed == []
    assert len(runtime.state) == 0



def test_runtime_rejects_valid_verification_with_wrong_stage_before_commit(monkeypatch):
    from core.contracts import TaskSpec, VerificationResult

    runtime = NORYXRuntime()
    task = TaskSpec(
        "wrong-runtime-stage-task",
        "compute",
        "produce a deterministic verified result",
        "bounded input",
        verification_requirements=("agent_result",),
        execution_id="wrong-runtime-stage-execution",
    )
    original = runtime.verifier.verify_output

    def wrong_stage(output, *, stage="result", **kwargs):
        if stage == "runtime_result":
            return VerificationResult(True, "tool_result", "stage_substitution")
        return original(output, stage=stage, **kwargs)

    monkeypatch.setattr(runtime.verifier, "verify_output", wrong_stage)
    result = runtime.run(task)

    assert result["status"] == "rejected"
    assert result["reason"] == "runtime_output_verification_failed"
    assert len(runtime.state) == 0
    runtime.close()


def test_runtime_rejects_malformed_aggregate_verification_before_commit(monkeypatch):
    from core.contracts import TaskSpec, VerificationResult

    runtime = NORYXRuntime()
    task = TaskSpec(
        "malformed-aggregate-task",
        "compute",
        "produce a deterministic verified result",
        "bounded input",
        verification_requirements=("agent_result",),
        execution_id="malformed-aggregate-execution",
    )
    monkeypatch.setattr(
        runtime.verifier,
        "verify_agent_results",
        lambda *args, **kwargs: [VerificationResult(True, "runtime_result", "wrong_aggregate_stage")],
    )
    result = runtime.run(task)

    assert result["status"] == "rejected"
    assert result["reason"] == "wrong_aggregate_stage"
    assert len(runtime.state) == 0
    runtime.close()



def test_runtime_contains_non_collection_aggregate_verification(monkeypatch):
    from core.contracts import TaskSpec

    runtime = NORYXRuntime()
    task = TaskSpec(
        "missing-aggregate-task",
        "compute",
        "produce a deterministic verified result",
        "bounded input",
        verification_requirements=("agent_result",),
        execution_id="missing-aggregate-execution",
    )
    monkeypatch.setattr(runtime.verifier, "verify_agent_results", lambda *args, **kwargs: None)
    result = runtime.run(task)

    assert result["status"] == "rejected"
    assert result["reason"] == "aggregate_verification_malformed"
    assert len(runtime.state) == 0
    runtime.close()



@pytest.mark.parametrize(
    "reflection_override",
    [
        lambda _reflection: None,
        lambda reflection: __import__("dataclasses").replace(reflection, confidence=float("nan")),
        lambda reflection: __import__("dataclasses").replace(reflection, confidence=True),
        lambda _reflection: type("OversizedConfidence", (), {"confidence": 10 ** 10000})(),
    ],
    ids=("missing-reflection", "nan-confidence", "boolean-confidence", "oversized-integer-confidence"),
)
def test_runtime_persists_zero_confidence_when_reflection_evidence_is_invalid(
    monkeypatch, reflection_override,
):
    from core.contracts import TaskSpec

    runtime = NORYXRuntime()
    task = TaskSpec(
        "invalid-reflection-confidence-task",
        "compute",
        "produce a deterministic verified result",
        "bounded input",
        verification_requirements=("agent_result",),
        execution_id="invalid-reflection-confidence-execution",
    )
    original_run = runtime.hypersynth.run

    def altered_reflection(*args, **kwargs):
        result = original_run(*args, **kwargs)
        if isinstance(result, dict) and result.get("status") == "completed":
            return {**result, "reflection": reflection_override(result.get("reflection"))}
        return result

    monkeypatch.setattr(runtime.hypersynth, "run", altered_reflection)
    result = runtime.run_hypersynth(task)

    # Invalid metacognitive evidence makes the universal-intelligence result
    # non-commit-eligible. It must not be forced through the commit path.
    assert result["status"] == "completed_uncommitted"
    assert result["state_commit"] is None
    assert result["memory_persisted"] is False
    runtime.close()


def test_legacy_runtime_path_does_not_claim_confidence_without_calibration():
    from core.contracts import TaskSpec

    runtime = NORYXRuntime()
    task = TaskSpec(
        "legacy-uncalibrated-confidence-task",
        "compute",
        "produce a deterministic verified result",
        "bounded input",
        verification_requirements=("agent_result",),
        execution_id="legacy-uncalibrated-confidence-execution",
    )

    result = runtime.run(task)

    assert result["status"] == "completed"
    assert result["state_commit"].state.confidence == 0.0
    runtime.close()
