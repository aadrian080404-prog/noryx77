from core.contracts import TaskSpec
from core.operational_runtime import OperationalNORYXRuntime
from noryx7_runtime.model_fabric import ModelFabric


class FakeOperationalModel:
    name = "fake-operational"
    capabilities = frozenset({"text"})
    cost_per_call = 0.0
    expected_latency_ms = 1.0

    def generate(self, prompt, *, tools=()):
        if "Begin the response with exactly APPROVE or REJECT" in prompt:
            return "APPROVE: the proposal is internally consistent; no external execution is claimed."
        if "Reconcile the Primary proposal with the Secondary critique" in prompt:
            return "RECONCILED: proposal retained after secondary cross-check."
        return "PRIMARY PROPOSAL: bounded answer produced for the requested task."


def test_operational_runtime_starts_primary_and_secondary_online():
    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-test")
    runtime = OperationalNORYXRuntime(model_fabric=fabric)
    statuses = runtime.agent_runtime.status()
    assert {item.agent_id for item in statuses} >= {"noryx7-llm", "noryx7-secondary"}
    assert all(item.state == "ONLINE" for item in statuses)
    assert runtime.agent_runtime.online is True


def test_operational_runtime_executes_primary_secondary_primary_through_tool_mesh():
    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-e2e")
    runtime = OperationalNORYXRuntime(model_fabric=fabric)
    task = TaskSpec(
        task_id="operational-e2e-task",
        task_type="conversation",
        objective="Produce a bounded answer and cross-check it with the secondary agent.",
        input="test",
        constraints={},
        verification_requirements=("agent_result",),
        risk_class="normal",
        execution_id="execution-operational-e2e",
    )
    result = runtime.run_hypersynth(task)
    # The agents may complete their bounded collaboration, but their local
    # structural checks are not independent semantic proof or calibrated evidence.
    assert result["status"] == "completed_uncommitted"
    assert result["phase"] == "verification"
    assert result["state_commit"] is None
    assert result["memory_persisted"] is False
    assert result["execution_id"] == task.execution_id
    assert result["universal_intelligence"].commit_eligible is False
    assert result["universal_intelligence"].assessments[0].uncertainty == 1.0
    events = runtime.audit.snapshot()
    assert any(event.get("event") == "agent_collaboration_completed" for event in events)
    assessed = next(event for event in events if event.get("event") == "universal_intelligence_assessed")
    assert assessed["evidence_provenance"] == "structural_only_uncalibrated"
    assert runtime.agent_runtime.online is True


def test_operational_runtime_close_stops_agents_and_closes_encrypted_journal(tmp_path):
    import pytest
    from core.crypto import AuthenticatedCipher, InMemoryKeyProvider

    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-close")
    journal_path = str(tmp_path / "operational-state.db")
    runtime = OperationalNORYXRuntime(
        model_fabric=fabric,
        state_journal_path=journal_path,
        state_journal_cipher=AuthenticatedCipher(
            InMemoryKeyProvider({"journal-key": b"j" * 32})
        ),
        state_journal_key_id="journal-key",
    )
    runtime.close()
    assert runtime.agent_runtime.online is False
    with pytest.raises(RuntimeError, match="state_journal_closed"):
        runtime.state_journal.recover()


def test_operational_runtime_can_require_durable_skill_qualification_before_dispatch(tmp_path):
    from core.skill_qualification import SkillQualificationRegistry

    qualifications = SkillQualificationRegistry(
        sqlite_path=str(tmp_path / "agent-qualifications.sqlite"),
        authorize_approver=lambda actor, agent, skill, digest: actor == "independent-reviewer",
    )
    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-qualified")
    runtime = OperationalNORYXRuntime(
        model_fabric=fabric,
        qualification_registry=qualifications,
    )
    assert runtime.agent_fabric.qualification_registry is qualifications
    assert runtime.agent_fabric.status()["qualification_enforced"] is True

    task = TaskSpec(
        task_id="unqualified-operational-task",
        task_type="conversation",
        objective="Try dispatch before any agent skill has been qualified.",
        input="test",
        constraints={},
        verification_requirements=("agent_result",),
        risk_class="normal",
        execution_id="unqualified-operational-execution",
    )
    result = runtime.run_hypersynth(task)
    assert result["status"] == "rejected"
    assert result["reason"] == "agent_skill_not_qualified"
    runtime.close()
    qualifications.close()



def test_operational_runtime_requires_encrypted_state_journal_by_default(tmp_path):
    import pytest

    fabric = ModelFabric([FakeOperationalModel()], runtime_id="operational-strict-journal")
    with pytest.raises(ValueError, match="state_journal_encryption_required"):
        OperationalNORYXRuntime(
            model_fabric=fabric,
            state_journal_path=str(tmp_path / "plaintext-must-not-open.db"),
        )
