import hashlib

from core.agents import Agent
from core.contracts import AgentResult, TaskSpec
from core.federation_quorum import NodeVote
from core.identity import AgentIdentityAuthority, IdentityRegistry
from core.operational_fabric import OperationalAgentFabric
from core.router import ResourceRouter
from core.skill_qualification import SkillQualificationRegistry
from core.verification import VerificationEngine


SANDBOX = hashlib.sha256(b"sandbox-report").hexdigest()
TESTS = hashlib.sha256(b"passing-test-report").hexdigest()
REVIEW = hashlib.sha256(b"review-attestation").hexdigest()


def qualify(registry, agent_id, skill="research", version="1"):
    registry.propose(agent_id, skill, version, proposer_id="owner")
    registry.transition(
        agent_id, skill, version, expected_status="proposed",
        new_status="sandboxed", actor_id="sandbox", evidence_digest=SANDBOX,
    )
    registry.transition(
        agent_id, skill, version, expected_status="sandboxed",
        new_status="tested", actor_id="test-runner",
        evidence_digest=TESTS, tests_passed=True,
    )
    registry.transition(
        agent_id, skill, version, expected_status="tested",
        new_status="approved", actor_id="reviewer", evidence_digest=REVIEW,
    )


class QualifiedAgent(Agent):
    def __init__(self, agent_id, identity, verifier, on_run=None):
        self.agent_id = agent_id
        self.identity = identity
        self.verifier = verifier
        self.on_run = on_run

    def run(self, task, *, interaction_context=None):
        if self.on_run is not None:
            self.on_run()
        output = "verified research result"
        check = self.verifier.verify_output(output, stage="agent_result")
        return AgentResult(
            self.agent_id, task.task_id, "completed", output, check, task.execution_id,
        )


def build_fabric(agent_ids, qualifications, *, on_run=None):
    verifier = VerificationEngine()
    identities = IdentityRegistry()
    router = ResourceRouter(identities)
    for agent_id in agent_ids:
        identity, _ = AgentIdentityAuthority.generate(agent_id)
        identities.register(identity)
        router.register(QualifiedAgent(agent_id, identity, verifier, on_run=on_run))
    return verifier, OperationalAgentFabric(
        router, verifier, qualification_registry=qualifications,
    )


def test_operational_fabric_blocks_dispatch_without_skill_qualification():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    _, fabric = build_fabric(("agent-a",), qualifications)
    task = TaskSpec("task-1", "research", "analyze evidence", "data", execution_id="exec-1")

    result, check = fabric.dispatch(task)

    assert result is None
    assert not check.valid
    assert check.reason == "agent_skill_not_qualified"


def test_operational_fabric_dispatches_only_approved_agents_and_rotates():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(qualifications, "agent-a")
    qualify(qualifications, "agent-b")
    _, fabric = build_fabric(("agent-a", "agent-b"), qualifications)
    task = TaskSpec("task-2", "research", "analyze evidence", "data", execution_id="exec-2")

    first, first_decision = fabric.select(task)
    second, second_decision = fabric.select(task)

    assert first_decision.accepted and second_decision.accepted
    assert {first.agent_id, second.agent_id} == {"agent-a", "agent-b"}


def test_operational_fabric_falls_back_from_unqualified_preferred_agent():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(qualifications, "agent-qualified")
    _, fabric = build_fabric(("agent-unqualified", "agent-qualified"), qualifications)
    task = TaskSpec("task-3", "research", "analyze evidence", "data", execution_id="exec-3")

    selected, decision = fabric.select(task, preferred="agent-unqualified")

    assert decision.accepted
    assert selected.agent_id == "agent-qualified"


def test_qualification_revocation_during_execution_blocks_result_admission():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(qualifications, "agent-a")

    def suspend_during_execution():
        qualifications.transition(
            "agent-a", "research", "1", expected_status="approved",
            new_status="suspended", actor_id="security", evidence_digest=TESTS,
        )

    _, fabric = build_fabric(("agent-a",), qualifications, on_run=suspend_during_execution)
    task = TaskSpec("task-4", "research", "analyze evidence", "data", execution_id="exec-4")

    result, check = fabric.dispatch(task)

    assert result is not None
    assert not check.valid
    assert check.reason == "agent_skill_qualification_revoked"



def test_dispatch_requires_the_exact_requested_skill_version():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(qualifications, "agent-a", version="2")
    _, fabric = build_fabric(("agent-a",), qualifications)

    version_two = TaskSpec(
        "task-version-two", "research", "analyze evidence", "data",
        constraints={"_noryx7_skill_version": "2"}, execution_id="exec-version-two",
    )
    selected, decision = fabric.select(version_two)
    assert decision.accepted
    assert selected.agent_id == "agent-a"

    version_one = TaskSpec(
        "task-version-one", "research", "analyze evidence", "data",
        constraints={"_noryx7_skill_version": "1"}, execution_id="exec-version-one",
    )
    selected, decision = fabric.select(version_one)
    assert selected is None
    assert not decision.accepted
    assert decision.reason == "agent_skill_not_qualified"


def test_dispatch_rejects_malformed_required_skill_version():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(qualifications, "agent-a")
    _, fabric = build_fabric(("agent-a",), qualifications)
    task = TaskSpec(
        "task-invalid-version", "research", "analyze evidence", "data",
        constraints={"_noryx7_skill_version": ["1"]}, execution_id="exec-invalid-version",
    )

    selected, decision = fabric.select(task)

    assert selected is None
    assert not decision.accepted
    assert decision.reason == "invalid_required_skill_version"

def test_qualification_revision_change_during_execution_blocks_result_admission():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(qualifications, "agent-a")

    def advance_qualification_revision():
        qualifications.transition(
            "agent-a", "research", "1", expected_status="approved",
            new_status="monitored", actor_id="monitor", evidence_digest=TESTS,
        )

    _, fabric = build_fabric(
        ("agent-a",), qualifications, on_run=advance_qualification_revision,
    )
    task = TaskSpec(
        "task-revision-change", "research", "analyze evidence", "data",
        execution_id="exec-revision-change",
    )

    result, check = fabric.dispatch(task)

    assert result is not None
    assert not check.valid
    assert check.reason == "agent_skill_qualification_changed"


def test_qualification_snapshot_is_required_when_qualification_is_enabled():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(qualifications, "agent-a")
    verifier, fabric = build_fabric(("agent-a",), qualifications)
    task = TaskSpec(
        "task-no-snapshot", "research", "analyze evidence", "data",
        execution_id="exec-no-snapshot",
    )
    selected, decision = fabric.select(task)
    assert decision.accepted
    result = selected.run(task)

    check = fabric.admit(task, result, selected_agent_id=selected.agent_id)

    assert not check.valid
    assert check.reason == "qualification_snapshot_required"



def test_protected_dispatch_without_worker_callback_fails_before_agent_run():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(qualifications, "agent-a")
    verifier, fabric = build_fabric(("agent-a",), qualifications)
    selected = fabric.router.get("agent-a")
    direct_calls = []
    selected.run = lambda *args, **kwargs: direct_calls.append(True)
    protected = OperationalAgentFabric(
        fabric.router, verifier, qualification_registry=qualifications,
        protected_dispatch=True,
    )
    task = TaskSpec(
        "task-no-worker", "research", "analyze evidence", "data",
        execution_id="exec-no-worker",
    )
    result, check = protected.dispatch(task)
    assert result is None and not check.valid
    assert check.reason == "canonical_worker_adapter_unavailable"
    assert direct_calls == []


def test_protected_dispatch_uses_worker_callback_not_direct_agent_run():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(qualifications, "agent-a")
    verifier, fabric = build_fabric(("agent-a",), qualifications)
    selected = fabric.router.get("agent-a")
    direct_calls = []
    selected.run = lambda *args, **kwargs: direct_calls.append(True)
    worker_calls = []

    def canonical_worker(agent, task, qualification_snapshot):
        worker_calls.append((agent.agent_id, task.task_id, qualification_snapshot.revision))
        output = "verified research result"
        check = verifier.verify_output(output, stage="agent_result")
        return AgentResult(
            agent.agent_id, task.task_id, "completed", output, check, task.execution_id,
        )

    protected = OperationalAgentFabric(
        fabric.router, verifier, qualification_registry=qualifications,
        protected_dispatch=True, worker_dispatch=canonical_worker,
    )
    task = TaskSpec(
        "task-protected", "research", "analyze evidence", "data",
        execution_id="exec-protected",
    )
    result, check = protected.dispatch(task)

    assert result is not None and check.valid
    assert worker_calls == [("agent-a", "task-protected", 4)]
    assert direct_calls == []


def test_protected_dispatch_does_not_fallback_when_worker_callback_fails():
    qualifications = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer",
    )
    qualify(qualifications, "agent-a")
    verifier, fabric = build_fabric(("agent-a",), qualifications)
    selected = fabric.router.get("agent-a")
    direct_calls = []
    selected.run = lambda *args, **kwargs: direct_calls.append(True)
    protected = OperationalAgentFabric(
        fabric.router, verifier, qualification_registry=qualifications,
        protected_dispatch=True,
        worker_dispatch=lambda *args: (_ for _ in ()).throw(RuntimeError("worker unavailable")),
    )
    task = TaskSpec(
        "task-worker-failure", "research", "analyze evidence", "data",
        execution_id="exec-worker-failure",
    )
    result, check = protected.dispatch(task)
    assert result is None and not check.valid
    assert check.stage == "execution"
    assert direct_calls == []
