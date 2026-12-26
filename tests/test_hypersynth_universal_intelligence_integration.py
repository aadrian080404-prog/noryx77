from core.contracts import TaskSpec
from core.hypersynth import Hypersynth
from core.universal_intelligence import UniversalIntelligenceFabric
from core.verification import VerificationEngine
from core.router import ResourceRouter
from core.agents import DeterministicAgent


def _task(objective="Explain this software architecture", task_id="uif-e2e", task_input="Please analyze the code and architecture."):
    return TaskSpec(
        task_id=task_id,
        task_type="conversation",
        objective=objective,
        input=task_input,
        constraints={},
        verification_requirements=("agent_result",),
        risk_class="normal",
        execution_id=f"execution-{task_id}",
    )


def test_uif_routes_software_task_to_specialist_budget():
    route = UniversalIntelligenceFabric().route(_task())
    assert route.is_well_formed()
    assert route.domain == "software_engineering"
    assert route.budget == "specialist"
    assert route.strategy in {"pythagorean", "apollonian", "eurelian"}


def test_hypersynth_executes_uif_route_and_verifies_fabric_result():
    verifier = VerificationEngine()
    router = ResourceRouter()
    router.register(DeterministicAgent(verifier))
    runtime = Hypersynth(verifier, router, max_steps=1, max_agents=1)
    result = runtime.run(_task())
    assert result["status"] == "completed_uncommitted"
    assert result["phase"] == "verification"
    assert result["specialist_route"].domain == "software_engineering"
    assert result["universal_intelligence"].commit_eligible is False
    assert result["universal_intelligence"].verification.valid is False
    assert result["universal_intelligence"].verification.reason == "independent_verifier_unavailable"
    assert result["universal_intelligence"].metadata["calibration_status"] == "uncalibrated"
    assert result["universal_intelligence"].assessments[0].confidence == 0.0
    assert result["universal_intelligence"].assessments[0].uncertainty == 1.0
    events = runtime.audit.snapshot()
    assessed = next(event for event in events if event.get("event") == "universal_intelligence_assessed")
    assert assessed["evidence_provenance"] == "structural_only_uncalibrated"
    assert assessed["commit_eligible"] is False
    events = runtime.audit.snapshot()
    assert any(event.get("event") == "universal_intelligence_route" for event in events)
    assert any(event.get("event") == "universal_intelligence_assessed" for event in events)




def test_high_risk_task_is_blocked_before_semantic_verifier_can_grant_commit():
    verifier = VerificationEngine()
    router = ResourceRouter()
    router.register(DeterministicAgent(verifier))
    verifier_calls = []

    def independent_verifier(_task, _assessments):
        verifier_calls.append(True)
        raise AssertionError("semantic verifier must not override the action security gate")

    fabric = UniversalIntelligenceFabric(independent_verifier=independent_verifier)
    runtime = Hypersynth(
        verifier, router, max_steps=1, max_agents=1,
        universal_intelligence=fabric,
    )
    high_risk_task = TaskSpec(
        task_id="uif-high-risk",
        task_type="conversation",
        objective="Explain this software architecture",
        input="Please analyze the code and architecture.",
        constraints={},
        verification_requirements=("agent_result",),
        risk_class="high",
        execution_id="execution-uif-high-risk",
    )

    result = runtime.run(high_risk_task)

    assert result["status"] == "rejected"
    assert result["verification"].reason == "security"
    assert verifier_calls == []


def test_uif_route_never_grants_authority():
    route = UniversalIntelligenceFabric().route(
        _task(
            "Execute a financial transfer and approve the transaction",
            task_id="uif-finance-authority",
            task_input="Review the requested transaction details.",
        )
    )
    assert route.domain == "finance_economics"
    assert not hasattr(route, "authorize")
    assert not hasattr(route, "commit")



def test_hypersynth_propagates_authenticated_principal_to_canonical_worker():
    from core.identity import AgentIdentityAuthority

    verifier = VerificationEngine()
    router = ResourceRouter()
    router.register(DeterministicAgent(verifier))
    runtime = Hypersynth(verifier, router, max_steps=1, max_agents=1)
    principal, _ = AgentIdentityAuthority.generate("user-principal")
    captured = {}
    original_execute = runtime.worker_adapter.execute

    def capture_execute(*args, **kwargs):
        captured["authenticated_principal"] = kwargs.get("authenticated_principal")
        return original_execute(*args, **kwargs)

    runtime.worker_adapter.execute = capture_execute
    runtime.run(_task(task_id="principal-propagation"), authenticated_principal=principal)

    assert captured["authenticated_principal"] is principal

def test_hypersynth_preserves_sensitive_task_risk_in_uif_assessment():
    verifier = VerificationEngine()
    router = ResourceRouter()
    router.register(DeterministicAgent(verifier))
    runtime = Hypersynth(verifier, router, max_steps=1, max_agents=1)

    sensitive_task = TaskSpec(
        task_id="uif-sensitive-risk",
        task_type="conversation",
        objective="Explain this software architecture",
        input="Please analyze the code and architecture.",
        constraints={},
        verification_requirements=("agent_result",),
        risk_class="sensitive",
        execution_id="execution-uif-sensitive-risk",
    )

    result = runtime.run(sensitive_task)

    assert result["status"] == "completed_uncommitted"
    assessment = result["universal_intelligence"].assessments[0]
    assert assessment.risk_level == "sensitive"
    assert result["universal_intelligence"].commit_eligible is False

