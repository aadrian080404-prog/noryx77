from core.contracts import AgentResult, VerificationResult
from core.verification import VerificationEngine


def _result(task_id, execution_id="exec-1", agent_id="deterministic", valid=True):
    return AgentResult(
        agent_id=agent_id,
        task_id=task_id,
        status="completed",
        output=f"output-{task_id}",
        verification=VerificationResult(valid, "agent_result", "ok" if valid else "bad"),
        execution_id=execution_id,
    )


def test_aggregate_verification_accepts_complete_ordered_result_set():
    engine = VerificationEngine()
    checks = engine.verify_agent_results(
        [_result("a"), _result("b")],
        expected_agent_id="deterministic",
        expected_execution_id="exec-1",
        expected_task_ids=("a", "b"),
    )
    assert checks and all(check.valid for check in checks)


def test_aggregate_verification_rejects_identity_mismatch():
    engine = VerificationEngine()
    checks = engine.verify_agent_results(
        [_result("a"), _result("b", execution_id="other")],
        expected_agent_id="deterministic",
        expected_execution_id="exec-1",
        expected_task_ids=("a", "b"),
    )
    assert any(check.reason == "execution_identity_mismatch" for check in checks)
    assert not all(check.valid for check in checks)


def test_aggregate_verification_rejects_missing_or_extra_results():
    engine = VerificationEngine()
    checks = engine.verify_agent_results(
        [_result("a")],
        expected_agent_id="deterministic",
        expected_execution_id="exec-1",
        expected_task_ids=("a", "b"),
    )
    assert checks[0].reason == "result_count_mismatch"


def test_aggregate_verification_rejects_unverified_child_result():
    engine = VerificationEngine()
    checks = engine.verify_agent_results(
        [_result("a", valid=False)],
        expected_agent_id="deterministic",
        expected_execution_id="exec-1",
        expected_task_ids=("a",),
    )
    assert any(check.reason == "unverified_agent_result" for check in checks)
    assert not all(check.valid for check in checks)


def test_aggregate_verification_rejects_derived_result_and_result_collection():
    class ExtendedResult(AgentResult):
        pass

    class ExtendedList(list):
        pass

    engine = VerificationEngine()
    result = _result("a")
    derived = ExtendedResult(
        result.agent_id, result.task_id, result.status, result.output,
        result.verification, result.execution_id,
    )
    checks = engine.verify_agent_results(
        [derived], expected_agent_id="deterministic",
        expected_execution_id="exec-1", expected_task_ids=("a",),
    )
    assert checks[0].reason == "malformed_agent_result"

    checks = engine.verify_agent_results(
        ExtendedList([result]), expected_agent_id="deterministic",
        expected_execution_id="exec-1", expected_task_ids=("a",),
    )
    assert checks[0].reason == "empty_result_set"


def test_aggregate_verification_rejects_noncanonical_expected_identifiers():
    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("hostile_strip_called")

    engine = VerificationEngine()
    checks = engine.verify_agent_results(
        [_result("a")], expected_agent_id=HostileString("deterministic"),
        expected_execution_id="exec-1", expected_task_ids=("a",),
    )
    assert checks[0].reason == "invalid_expected_agent"

    checks = engine.verify_agent_results(
        [_result("a")], expected_agent_id="deterministic",
        expected_execution_id="exec-1", expected_task_ids=("a", HostileString("b")),
    )
    assert checks[0].reason == "invalid_expected_task_ids"


def test_output_verification_requires_explicit_independent_verifier_when_policy_demands_it():
    engine = VerificationEngine()
    result = engine.verify_output("non-empty", require_independent=True)
    assert not result.valid
    assert result.reason == "independent_verifier_required"


def test_output_verification_uses_independent_verifier_and_fails_closed():
    engine = VerificationEngine()
    assert engine.verify_output(
        {"answer": 42}, independent_verifier=lambda output: output["answer"] == 42,
        require_independent=True,
    ).reason == "independent_verification_passed"
    assert engine.verify_output(
        {"answer": 41}, independent_verifier=lambda output: output["answer"] == 42,
        require_independent=True,
    ).reason == "independent_verification_failed"
    assert engine.verify_output(
        "output", independent_verifier=lambda output: 1,
        require_independent=True,
    ).reason == "invalid_independent_verdict"
    assert engine.verify_output(
        "output", independent_verifier=lambda output: (_ for _ in ()).throw(RuntimeError()),
        require_independent=True,
    ).reason == "independent_verifier_error"


def test_output_verification_rejects_malformed_verification_policy():
    engine = VerificationEngine()
    assert engine.verify_output("ok", require_independent=1).reason == "invalid_verification_policy"
    assert engine.verify_output("ok", stage="").reason == "invalid_stage"
    assert engine.verify_output("ok", independent_verifier=object()).reason == "invalid_independent_verifier"
