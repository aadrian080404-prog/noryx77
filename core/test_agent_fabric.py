import pytest

from .agent_core import AgentCore, AgentInput, AgentPhase, AgentPlan, AgentResponse, InteractionMode
from .agent_fabric import AgentBinding, AgentFabric
from .agent_skills import AgentSkill, AgentSkillRegistry
from .identity import AgentIdentityAuthority, IdentityRegistry


class Brain:
    def understand(self, request):
        return type("C", (), {"objective": request.content, "input": request, "facts": {}})()

    def plan(self, context):
        return AgentPlan(("answer",))

    def act(self, step, context):
        return "ok"

    def verify(self, step, result, context):
        return True

    def reflect(self, context, results):
        return "done"

    def respond(self, context, reflection, results):
        return AgentResponse("ok", context.input.mode, verified=True)


def make_fabric(agent_ids=("agent-1",)):
    skills = AgentSkillRegistry()
    skills.register(AgentSkill("general", "general capability"))
    identities = IdentityRegistry()
    agents = []
    for agent_id in agent_ids:
        identity, _ = AgentIdentityAuthority.generate(agent_id)
        identities.register(identity)
        agent = AgentCore(agent_id, Brain())
        agents.append((agent, identity))
    fabric = AgentFabric(skills, identities, lambda principal, binding, request: principal == "owner")
    for agent, identity in agents:
        fabric.register(AgentBinding(agent, identity, ("general",)))
    return fabric, agents


def test_principal_authorization_is_required():
    fabric, _ = make_fabric()
    fabric._authorize_principal = lambda *args: False
    with pytest.raises(PermissionError, match="no_authorized_agent"):
        fabric.dispatch("owner", AgentInput("hello"), "general")


def test_verified_agent_dispatches_with_bound_principal():
    fabric, agents = make_fabric()
    response = fabric.dispatch("owner", AgentInput("hello"), "general")
    assert response.verified and agents[0][0].phase is AgentPhase.IDLE


def test_principal_is_bound_into_request_context():
    class ContextBrain(Brain):
        def understand(self, request):
            assert request.context["noryx7_principal_id"] == "owner"
            return super().understand(request)

    skills = AgentSkillRegistry()
    skills.register(AgentSkill("general", "general capability"))
    identities = IdentityRegistry()
    identity, _ = AgentIdentityAuthority.generate("agent-1")
    identities.register(identity)
    agent = AgentCore("agent-1", ContextBrain())
    fabric = AgentFabric(skills, identities, lambda *args: True)
    fabric.register(AgentBinding(agent, identity, ("general",)))
    fabric.dispatch("owner", AgentInput("hello"), "general")


def test_principal_spoofing_is_rejected():
    fabric, _ = make_fabric()
    with pytest.raises(PermissionError, match="spoofing"):
        fabric.dispatch("owner", AgentInput("hello", context={"noryx7_principal_id": "attacker"}), "general")


def test_revoked_identity_is_rejected():
    fabric, agents = make_fabric()
    fabric._identities.revoke("agent-1")
    with pytest.raises(PermissionError, match="no_authorized_agent"):
        fabric.dispatch("owner", AgentInput("hello"), "general")


def test_failed_agent_is_skipped_and_healthy_agent_handles_request():
    fabric, agents = make_fabric(("agent-1", "agent-2"))
    failed = agents[0][0]
    healthy = agents[1][0]
    failed._phase = AgentPhase.FAILED
    response = fabric.dispatch("owner", AgentInput("hello"), "general")
    assert response.verified and healthy.phase is AgentPhase.IDLE


def test_round_robin_distributes_eligible_requests(monkeypatch):
    fabric, agents = make_fabric(("agent-1", "agent-2"))
    selected = []
    for agent, _identity in agents:
        monkeypatch.setattr(
            agent,
            "run",
            lambda request, agent_id=agent.agent_id: selected.append(agent_id)
            or AgentResponse(agent_id, request.mode, verified=True),
        )

    fabric.dispatch("owner", AgentInput("first"), "general")
    fabric.dispatch("owner", AgentInput("second"), "general")
    assert selected == ["agent-1", "agent-2"]


def test_failed_agent_requires_explicit_reset():
    fabric, agents = make_fabric()
    agent = agents[0][0]
    agent._phase = AgentPhase.FAILED
    agent._last_failure = "RuntimeError"
    with pytest.raises(RuntimeError, match="reset"):
        agent.run(AgentInput("hello"))
    agent.reset()
    assert agent.phase is AgentPhase.IDLE and agent.last_failure is None


def test_qualification_registry_blocks_unqualified_specialist_dispatch():
    from core.skill_qualification import SkillQualificationRegistry

    skills = AgentSkillRegistry()
    skills.register(AgentSkill("general", "general capability"))
    identities = IdentityRegistry()
    identity, _ = AgentIdentityAuthority.generate("agent-qualified")
    identities.register(identity)
    agent = AgentCore("agent-qualified", Brain())
    qualification = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent_id, skill, digest: actor == "reviewer"
    )
    fabric = AgentFabric(skills, identities, lambda *args: True, qualification_registry=qualification)
    fabric.register(AgentBinding(agent, identity, ("general",)))

    with pytest.raises(PermissionError, match="no_authorized_agent"):
        fabric.dispatch("owner", AgentInput("hello"), "general")
    # A qualified skill must be explicitly named; an unspecified capability
    # cannot inherit qualification from some other skill.
    with pytest.raises(PermissionError, match="no_authorized_agent"):
        fabric.dispatch("owner", AgentInput("hello"))

    qualification.propose("agent-qualified", "general", "1", proposer_id="owner")
    qualification.transition("agent-qualified", "general", "1", expected_status="proposed",
                             new_status="sandboxed", actor_id="sandbox", evidence_digest="a" * 64)
    qualification.transition("agent-qualified", "general", "1", expected_status="sandboxed",
                             new_status="tested", actor_id="runner", evidence_digest="b" * 64,
                             tests_passed=True)
    qualification.transition("agent-qualified", "general", "1", expected_status="tested",
                             new_status="approved", actor_id="reviewer", evidence_digest="a" * 64)
    assert fabric.dispatch("owner", AgentInput("hello"), "general").verified


def test_suspended_specialist_is_removed_from_dispatch():
    from core.skill_qualification import SkillQualificationRegistry

    skills = AgentSkillRegistry()
    skills.register(AgentSkill("general", "general capability"))
    identities = IdentityRegistry()
    identity, _ = AgentIdentityAuthority.generate("agent-suspended")
    identities.register(identity)
    agent = AgentCore("agent-suspended", Brain())
    qualification = SkillQualificationRegistry(authorize_approver=lambda *args: True)
    qualification.propose("agent-suspended", "general", "1", proposer_id="owner")
    qualification.transition("agent-suspended", "general", "1", expected_status="proposed",
                             new_status="sandboxed", actor_id="sandbox", evidence_digest="a" * 64)
    qualification.transition("agent-suspended", "general", "1", expected_status="sandboxed",
                             new_status="tested", actor_id="runner", evidence_digest="b" * 64,
                             tests_passed=True)
    qualification.transition("agent-suspended", "general", "1", expected_status="tested",
                             new_status="approved", actor_id="reviewer", evidence_digest="a" * 64)
    qualification.transition("agent-suspended", "general", "1", expected_status="approved",
                             new_status="suspended", actor_id="security", evidence_digest="b" * 64)
    fabric = AgentFabric(skills, identities, lambda *args: True, qualification_registry=qualification)
    fabric.register(AgentBinding(agent, identity, ("general",)))
    with pytest.raises(PermissionError, match="no_authorized_agent"):
        fabric.dispatch("owner", AgentInput("hello"), "general")


def test_truthy_non_boolean_principal_authorization_is_rejected():
    fabric, _ = make_fabric()
    fabric._authorize_principal = lambda *args: 1
    with pytest.raises(PermissionError, match="no_authorized_agent"):
        fabric.dispatch("owner", AgentInput("hello"), "general")


def test_protected_agent_fabric_denies_dispatch_and_direct_agent_core_execution():
    fabric, agents = make_fabric()
    agent, identity = agents[0]
    calls = []
    original_act = agent.brain.act
    agent.brain.act = lambda *args: calls.append(True) or original_act(*args)
    protected = AgentFabric(
        fabric._skills, fabric._identities,
        lambda *args: True, protected_dispatch=True,
    )
    protected.register(AgentBinding(agent, identity, ("general",)))

    with pytest.raises(
        PermissionError,
        match="agent_fabric_requires_canonical_worker_dispatch",
    ):
        protected.dispatch("owner", AgentInput("hello"), "general")
    with pytest.raises(
        PermissionError,
        match="agent_core_requires_canonical_worker_dispatch",
    ):
        agent.run(AgentInput("direct-call"))
    assert calls == []


def test_identity_revoked_during_principal_authorization_is_not_dispatched(monkeypatch):
    fabric, agents = make_fabric()
    agent = agents[0][0]
    invoked = []
    monkeypatch.setattr(
        agent, "run",
        lambda request: invoked.append(request) or AgentResponse(
            "unexpected", request.mode, verified=True,
        ),
    )

    def revoke_during_authorization(principal, binding, request):
        fabric._identities.revoke(binding.identity.agent_id)
        return True

    fabric._authorize_principal = revoke_during_authorization
    with pytest.raises(PermissionError, match="no_authorized_agent"):
        fabric.dispatch("owner", AgentInput("must not dispatch"), "general")
    assert invoked == []
    assert not fabric._identities.is_trusted(agents[0][1])


def test_skill_revoked_during_principal_authorization_is_not_dispatched(monkeypatch):
    from core.skill_qualification import SkillQualificationRegistry

    skills = AgentSkillRegistry()
    skills.register(AgentSkill("general", "general capability"))
    identities = IdentityRegistry()
    identity, _ = AgentIdentityAuthority.generate("agent-skill-revocation-race")
    identities.register(identity)
    agent = AgentCore("agent-skill-revocation-race", Brain())
    qualification = SkillQualificationRegistry(
        authorize_approver=lambda *args: True,
    )
    qualification.propose(
        "agent-skill-revocation-race", "general", "1", proposer_id="owner",
    )
    qualification.transition(
        "agent-skill-revocation-race", "general", "1",
        expected_status="proposed", new_status="sandboxed",
        actor_id="sandbox", evidence_digest="a" * 64,
    )
    qualification.transition(
        "agent-skill-revocation-race", "general", "1",
        expected_status="sandboxed", new_status="tested",
        actor_id="runner", evidence_digest="b" * 64, tests_passed=True,
    )
    qualification.transition(
        "agent-skill-revocation-race", "general", "1",
        expected_status="tested", new_status="approved",
        actor_id="reviewer", evidence_digest="c" * 64,
    )
    fabric = AgentFabric(
        skills, identities, lambda *args: True,
        qualification_registry=qualification,
    )
    fabric.register(AgentBinding(agent, identity, ("general",)))
    invoked = []
    monkeypatch.setattr(
        agent, "run",
        lambda request: invoked.append(request) or AgentResponse(
            "unexpected", request.mode, verified=True,
        ),
    )

    def revoke_skill_during_authorization(principal, binding, request):
        qualification.transition(
            binding.agent.agent_id, "general", "1",
            expected_status="approved", new_status="revoked",
            actor_id="security", evidence_digest="d" * 64,
        )
        return True

    fabric._authorize_principal = revoke_skill_during_authorization
    with pytest.raises(PermissionError, match="no_authorized_agent"):
        fabric.dispatch("owner", AgentInput("must not dispatch"), "general")
    assert invoked == []
    assert not qualification.is_eligible(agent.agent_id, "general")
