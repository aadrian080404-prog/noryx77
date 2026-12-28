import dataclasses

import pytest

from core.contracts import ActionSpec, AgentResult, TaskSpec, VerificationResult
from core.worker_execution import WorkerExecutionEnvelope


def envelope(**overrides):
    from core.evidence_digest import action_spec_digest

    values = {
        "task_id": "root-task-1",
        "execution_id": "exec-1",
        "step_id": "step-1",
        "principal_id": "principal-1",
        "agent_id": "agent-1",
        "required_skill": "research",
        "skill_version": "2.1.0",
        "qualification_revision": "4",
        "qualification_evidence_digest": "a" * 64,
        "recovery_epoch": 3,
        "uif_route_id": "route-1",
        "interaction_context_digest": "b" * 64,
        "action_spec_digest": action_spec_digest(runtime_pair()[1]),
        "capability_id": "search",
        "capability_version": "1.0.0",
        "effect_class": "pure",
    }
    values.update(overrides)
    return WorkerExecutionEnvelope(**values)


def parent_task():
    return TaskSpec("root-task-1", "research", "find evidence", {"q": "x"},
                    risk_class="normal", execution_id="exec-1")


def runtime_pair():
    task = TaskSpec("step-1", "research", "find evidence", {"q": "x"},
                    risk_class="normal", execution_id="exec-1")
    action = ActionSpec(
        "act:step-1", "search", target="find evidence",
        parameters={
            "task_id": "step-1", "task_type": "research",
            "risk_class": "normal", "execution_id": "exec-1",
        },
        risk_class="normal", execution_id="exec-1",
    )
    return task, action


def test_envelope_is_frozen_and_slot_backed():
    item = envelope()
    with pytest.raises(dataclasses.FrozenInstanceError):
        item.agent_id = "agent-2"
    assert not hasattr(item, "__dict__")


@pytest.mark.parametrize(
    "field",
    [
        "task_id", "execution_id", "step_id", "principal_id", "agent_id",
        "required_skill", "skill_version", "qualification_revision",
        "qualification_evidence_digest", "uif_route_id",
        "interaction_context_digest", "action_spec_digest",
        "capability_id", "capability_version",
    ],
)
def test_required_bindings_reject_empty_values(field):
    with pytest.raises(ValueError, match=f"{field}_required"):
        envelope(**{field: "  "})


@pytest.mark.parametrize("epoch", [-1, True, 1.5, "3"])
def test_recovery_epoch_must_be_a_non_negative_integer(epoch):
    with pytest.raises(ValueError, match="invalid_recovery_epoch"):
        envelope(recovery_epoch=epoch)


@pytest.mark.parametrize("effect_class", ["", "parallel", "safe", None, [], {}])
def test_effect_class_must_be_explicit_and_typed(effect_class):
    with pytest.raises(ValueError, match="invalid_effect_class"):
        envelope(effect_class=effect_class)


@pytest.mark.parametrize("effect_class", ["idempotent", "non_idempotent", "unknown"])
def test_non_pure_effect_requires_stable_provider_operation_id(effect_class):
    with pytest.raises(ValueError, match="provider_operation_id_required_for_effect"):
        envelope(effect_class=effect_class)


def test_non_pure_effect_accepts_stable_operation_id():
    item = envelope(effect_class="idempotent", provider_operation_id="op-123")
    assert item.provider_operation_id == "op-123"


def test_pure_effect_does_not_need_provider_operation_id():
    assert envelope().provider_operation_id is None


def test_text_binding_length_is_bounded():
    with pytest.raises(ValueError, match="agent_id_too_long"):
        envelope(agent_id="x" * 257)


@pytest.mark.parametrize(
    "field",
    ["qualification_evidence_digest", "interaction_context_digest", "action_spec_digest"],
)
@pytest.mark.parametrize("digest", ["abc", "g" * 64, "A" * 64, "f" * 63])
def test_evidence_and_binding_digests_must_be_sha256_hex(field, digest):
    with pytest.raises(ValueError, match=f"{field}_invalid_digest"):
        envelope(**{field: digest})


@pytest.mark.parametrize("operation_id", ["", " ", 42, []])
def test_optional_pure_operation_id_must_be_valid_when_supplied(operation_id):
    with pytest.raises(ValueError, match="invalid_provider_operation_id"):
        envelope(provider_operation_id=operation_id)


def test_runtime_bindings_require_exact_principal_identity():
    task, action = runtime_pair()
    item = envelope(principal_id="principal-1", agent_id="agent-1")
    with pytest.raises(ValueError, match="worker_principal_identity_mismatch"):
        item.validate_runtime_bindings(
            task, action, principal_id="agent-1",
        )
    with pytest.raises(ValueError, match="worker_principal_binding_required"):
        item.validate_runtime_bindings(task, action, principal_id="")

def test_runtime_bindings_accept_exact_task_and_action_identity():
    task, action = runtime_pair()
    envelope().validate_runtime_bindings(task, action, principal_id="principal-1")


@pytest.mark.parametrize(
    "task,action,reason",
    [
        (TaskSpec("other", "research", "find evidence", {}, execution_id="exec-1"),
         ActionSpec("act:step-1", "search", execution_id="exec-1"), "worker_task_identity_mismatch"),
        (TaskSpec("step-1", "research", "find evidence", {}, execution_id="exec-2"),
         ActionSpec("act:step-1", "search", execution_id="exec-2"), "worker_execution_identity_mismatch"),
        (TaskSpec("step-1", "research", "find evidence", {}, risk_class="high", execution_id="exec-1"),
         ActionSpec("act:step-1", "search", risk_class="normal", execution_id="exec-1"), "worker_risk_class_mismatch"),
        (TaskSpec("step-1", "research", "find evidence", {}, execution_id="exec-1"),
         ActionSpec("act:other", "search", execution_id="exec-1"), "worker_action_identity_mismatch"),
        (TaskSpec("step-1", "research", "find evidence", {}, execution_id="exec-1"),
         ActionSpec("act:step-1", "write", execution_id="exec-1"), "worker_capability_mismatch"),
        (TaskSpec("step-1", "research", "find evidence", {}, execution_id="exec-1"),
         ActionSpec("act:step-1", "search", target="different", parameters={
             "task_id": "step-1", "task_type": "research",
             "risk_class": "normal", "execution_id": "exec-1",
         }, execution_id="exec-1"), "worker_action_target_mismatch"),
        (TaskSpec("step-1", "research", "find evidence", {}, execution_id="exec-1"),
         ActionSpec("act:step-1", "search", target="find evidence", parameters={
             "task_id": "other", "task_type": "research",
             "risk_class": "normal", "execution_id": "exec-1",
         }, execution_id="exec-1"), "worker_action_task_binding_mismatch"),
    ],
)
def test_runtime_bindings_reject_identity_and_capability_mismatches(task, action, reason):
    with pytest.raises(ValueError, match=reason):
        envelope().validate_runtime_bindings(task, action, principal_id="principal-1")



def test_canonical_worker_adapter_executes_direct_agent_through_action_gate():
    from core.worker_execution import CanonicalWorkerAdapter
    from core.contracts import VerificationResult

    class Gate:
        def authorize_and_execute(self, action, callback, *, calls_used, execution_id):
            result = callback()
            assert isinstance(result, AgentResult)
            assert result.is_well_formed()
            decision = type("Decision", (), {
                "allowed": True,
                "verification": VerificationResult(True, "action_gate", "authorized"),
            })()
            return decision, result

    class Agent:
        agent_id = "agent-1"
        def run(self, task):
            from core.contracts import AgentResult
            return AgentResult(self.agent_id, task.task_id, "completed", "ok",
                                VerificationResult(True, "agent_result", "verified"),
                                task.execution_id)

    task, action = runtime_pair()
    result = CanonicalWorkerAdapter(Gate()).execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
    )
    assert result.verification.valid
    assert result.result.agent_id == "agent-1"
    assert result.result.task_id == "step-1"


def test_canonical_worker_adapter_rejects_execution_identity_mismatch():
    from core.worker_execution import CanonicalWorkerAdapter
    class Gate:
        def authorize_and_execute(self, *args, **kwargs):
            raise AssertionError("gate_must_not_run")
    class Agent:
        agent_id = "agent-1"
    task, action = runtime_pair()
    result = CanonicalWorkerAdapter(Gate()).execute(
        Agent(), task, action, calls_used=0, execution_id="different",
    )
    assert not result.verification.valid
    assert result.verification.reason == "worker_execution_identity_mismatch"



def test_canonical_worker_adapter_preserves_interaction_context_and_recovery_epoch():
    from core.worker_execution import CanonicalWorkerAdapter
    from core.contracts import AgentResult, VerificationResult

    class Recovery:
        def __init__(self):
            self.epochs = []
        def run_if_normal(self, operation, *, expected_epoch):
            self.epochs.append(expected_epoch)
            return operation()

    class Gate:
        def authorize_and_execute(self, action, callback, *, calls_used, execution_id):
            return type("Decision", (), {
                "allowed": True,
                "verification": VerificationResult(True, "action_gate", "authorized"),
            })(), callback()

    class Agent:
        agent_id = "agent-1"
        def __init__(self):
            self.received = None
        def run(self, task, *, interaction_context=None):
            self.received = interaction_context
            return AgentResult(self.agent_id, task.task_id, "completed", "ok",
                               VerificationResult(True, "agent_result", "verified"),
                               task.execution_id)

    context = object()
    recovery = Recovery()
    agent = Agent()
    task, action = runtime_pair()
    result = CanonicalWorkerAdapter(Gate(), recovery=recovery).execute(
        agent, task, action, calls_used=2, execution_id="exec-1",
        recovery_epoch=7, interaction_context=context,
    )
    assert result.verification.valid
    assert agent.received is context
    assert recovery.epochs == [7]


def test_canonical_worker_adapter_uses_tool_executor_capability_path():
    from core.worker_execution import CanonicalWorkerAdapter
    from core.contracts import VerificationResult

    class Capabilities:
        def resolve(self, action_type):
            return object() if action_type == "search" else None

    class ToolExecutor:
        capabilities = Capabilities()
        def __init__(self):
            self.calls = []
        def execute(self, action, *, calls_used, execution_id, principal, grant=None):
            self.calls.append((action.action_id, calls_used, execution_id, principal, grant))
            return "capability-output", VerificationResult(True, "tool", "verified")

    class Gate:
        def authorize_and_execute(self, *args, **kwargs):
            raise AssertionError("capability_path_must_not_use_direct_gate")

    class Agent:
        agent_id = "agent-1"
        identity = "principal-object"

    task, action = runtime_pair()
    gate = Gate()
    tools = ToolExecutor()
    tools.action_gate = gate
    result = CanonicalWorkerAdapter(gate, tool_executor=tools).execute(
        Agent(), task, action, calls_used=3, execution_id="exec-1",
    )
    assert result.verification.valid
    assert result.result.output == "capability-output"
    assert tools.calls == [("act:step-1", 3, "exec-1", None, None)]


@pytest.mark.parametrize(
    "result,reason",
    [
        (None, "worker_result_malformed"),
        ("untyped-output", "worker_result_malformed"),
        (
            AgentResult(
                "other-agent", "step-1", "completed", "ok",
                VerificationResult(
                    True, "agent_result", "verified"
                ),
                "exec-1",
            ),
            "worker_result_agent_mismatch",
        ),
        (
            AgentResult(
                "agent-1", "other-step", "completed", "ok",
                VerificationResult(
                    True, "agent_result", "verified"
                ),
                "exec-1",
            ),
            "worker_result_task_mismatch",
        ),
        (
            AgentResult(
                "agent-1", "step-1", "completed", "ok",
                VerificationResult(
                    True, "agent_result", "verified"
                ),
                "other-exec",
            ),
            "worker_result_execution_mismatch",
        ),
        (
            AgentResult(
                "agent-1", "step-1", "failed", "ok",
                VerificationResult(
                    True, "agent_result", "verified"
                ),
                "exec-1",
            ),
            "worker_result_not_completed",
        ),
        (
            AgentResult(
                "agent-1", "step-1", "completed", "ok", None, "exec-1"
            ),
            "worker_result_verification_invalid",
        ),
        (
            AgentResult(
                "agent-1", "step-1", "completed", "ok",
                VerificationResult(
                    True, "tool", "verified"
                ),
                "exec-1",
            ),
            "worker_result_verification_invalid",
        ),
    ],
)
def test_canonical_worker_adapter_rejects_misattributed_or_unverified_results(result, reason):
    from core.worker_execution import CanonicalWorkerAdapter
    from core.contracts import VerificationResult

    class Gate:
        def authorize_and_execute(self, action, callback, *, calls_used, execution_id):
            return type("Decision", (), {
                "allowed": True,
                "verification": VerificationResult(True, "action_gate", "authorized"),
            })(), result

    class Agent:
        agent_id = "agent-1"
        def run(self, task):
            return result

    task, action = runtime_pair()
    outcome = CanonicalWorkerAdapter(Gate()).execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
    )
    assert outcome.result is None
    assert not outcome.verification.valid
    assert outcome.verification.reason == reason


def test_runtime_bindings_revalidate_action_and_context_digests():
    from core.context import ContextSnapshot
    from core.evidence_digest import action_spec_digest, context_snapshot_digest

    task, action = runtime_pair()
    context = ContextSnapshot("root-task-1", {"objective": "find evidence"}, ("root-task-1",), 1)
    item = envelope(
        action_spec_digest=action_spec_digest(action),
        interaction_context_digest=context_snapshot_digest(context),
    )
    item.validate_runtime_bindings(task, action, principal_id="principal-1", context_snapshot=context)

    changed_context = ContextSnapshot("root-task-1", {"objective": "different"}, ("root-task-1",), 1)
    with pytest.raises(ValueError, match="worker_context_digest_mismatch"):
        item.validate_runtime_bindings(task, action, principal_id="principal-1", context_snapshot=changed_context)


def test_runtime_bindings_reject_action_digest_mismatch():
    from core.evidence_digest import action_spec_digest

    task, action = runtime_pair()
    item = envelope(action_spec_digest="d" * 64)
    assert action_spec_digest(action) != item.action_spec_digest
    with pytest.raises(ValueError, match="worker_action_digest_mismatch"):
        item.validate_runtime_bindings(task, action, principal_id="principal-1")


def test_runtime_bindings_revalidate_capability_metadata_and_recovery_epoch():
    from core.tools import CapabilityMetadata

    task, action = runtime_pair()
    item = envelope()
    metadata = CapabilityMetadata("search", "1.0.0", "pure", "normal")
    item.validate_runtime_bindings(
        task, action, principal_id="principal-1", capability_metadata=metadata, recovery_epoch=3,
    )
    with pytest.raises(ValueError, match="worker_capability_metadata_mismatch"):
        item.validate_runtime_bindings(
            task, action, principal_id="principal-1",
            capability_metadata=CapabilityMetadata("search", "2.0.0", "pure", "normal"),
        )
    with pytest.raises(ValueError, match="worker_capability_metadata_mismatch"):
        item.validate_runtime_bindings(
            task, action, principal_id="principal-1",
            capability_metadata=object(),
        )
    with pytest.raises(ValueError, match="worker_recovery_epoch_mismatch"):
        item.validate_runtime_bindings(task, action, principal_id="principal-1", recovery_epoch=4)


def test_runtime_bindings_require_live_trusted_agent_identity_when_requested():
    from core.identity import AgentIdentity, IdentityRegistry

    task, action = runtime_pair()
    item = envelope(agent_id="agent-1", principal_id="principal-1")
    identity = AgentIdentity("agent-1", b"\x01" * 32)
    registry = IdentityRegistry()
    registry.register(identity)
    item.validate_runtime_bindings(
        task, action, principal_id="principal-1", identity=identity, identity_registry=registry,
    )

    registry.revoke("agent-1")
    with pytest.raises(ValueError, match="worker_identity_not_trusted"):
        item.validate_runtime_bindings(
            task, action, principal_id="principal-1", identity=identity, identity_registry=registry,
        )


def test_runtime_bindings_reject_identity_without_registry():
    from core.identity import AgentIdentity, AgentIdentityAuthority

    task, action = runtime_pair()
    item = envelope(agent_id="agent-1", principal_id="principal-1")
    identity = AgentIdentity("agent-1", b"\x02" * 32)
    with pytest.raises(ValueError, match="worker_identity_not_trusted"):
        item.validate_runtime_bindings(task, action, principal_id="principal-1", identity=identity)


def test_envelope_rejects_hostile_string_subclasses():
    class HostileString(str):
        def strip(self):
            raise AssertionError("custom string method must not be called")

    with pytest.raises(ValueError, match="task_id_required"):
        envelope(task_id=HostileString("root-task-1"))


def test_envelope_rejects_integer_subclasses_for_recovery_epoch():
    class ExtendedInt(int):
        pass

    with pytest.raises(ValueError, match="invalid_recovery_epoch"):
        envelope(recovery_epoch=ExtendedInt(3))


def test_identity_binding_keeps_principal_and_agent_namespaces_distinct():
    from core.identity import AgentIdentity, IdentityRegistry

    task, action = runtime_pair()
    identity = AgentIdentity("agent-1", b"\x03" * 32)
    registry = IdentityRegistry()
    registry.register(identity)
    item = envelope(agent_id="agent-1", principal_id="principal-1")
    item.validate_runtime_bindings(
        task, action, principal_id="principal-1", identity=identity, identity_registry=registry,
    )


def test_capability_path_rejects_null_output_even_if_verifier_claims_valid():
    from core.worker_execution import CanonicalWorkerAdapter

    class Capabilities:
        def resolve(self, action_type):
            return object() if action_type == "search" else None

    class ToolExecutor:
        capabilities = Capabilities()
        def execute(self, action, *, calls_used, execution_id, principal):
            return None, VerificationResult(True, "tool_result", "claimed_valid")

    class Gate:
        def authorize_and_execute(self, *args, **kwargs):
            raise AssertionError("capability_path_must_use_tool_executor")

    class Agent:
        agent_id = "agent-1"

    task, action = runtime_pair()
    gate = Gate()
    tool_executor = ToolExecutor()
    tool_executor.action_gate = gate
    outcome = CanonicalWorkerAdapter(
        gate, tool_executor=tool_executor,
    ).execute(Agent(), task, action, calls_used=0, execution_id="exec-1")
    assert outcome.result is None
    assert not outcome.verification.valid
    assert outcome.verification.reason == "worker_result_malformed"


def test_runtime_bindings_revalidate_exact_specialist_route():
    from core.universal_intelligence import SpecialistRoute

    task, action = runtime_pair()
    route = SpecialistRoute("software_engineering", "pythagorean", "specialist", "test route")
    item = envelope(uif_route_id=route.route_id)
    item.validate_runtime_bindings(
        task, action, principal_id="principal-1", specialist_route=route,
    )

    other_route = SpecialistRoute("finance_economics", "eurelian", "deep", "different route")
    with pytest.raises(ValueError, match="worker_uif_route_mismatch"):
        item.validate_runtime_bindings(
            task, action, principal_id="principal-1", specialist_route=other_route,
        )


def make_approved_qualification_registry():
    from core.skill_qualification import SkillQualificationRegistry

    registry = SkillQualificationRegistry(
        authorize_approver=lambda actor, agent, skill, digest: actor == "reviewer-1",
    )
    registry.propose("agent-1", "research", "2.1.0", proposer_id="agent-1")
    registry.transition(
        "agent-1", "research", "2.1.0",
        expected_status="proposed", new_status="sandboxed",
        actor_id="agent-1", evidence_digest="a" * 64,
    )
    registry.transition(
        "agent-1", "research", "2.1.0",
        expected_status="sandboxed", new_status="tested",
        actor_id="agent-1", evidence_digest="a" * 64, tests_passed=True,
    )
    snapshot = registry.transition(
        "agent-1", "research", "2.1.0",
        expected_status="tested", new_status="approved",
        actor_id="reviewer-1", evidence_digest="a" * 64,
    )
    return registry, snapshot


def test_runtime_bindings_revalidate_qualification_revision_and_evidence():
    task, action = runtime_pair()
    registry, snapshot = make_approved_qualification_registry()
    item = envelope()
    item.validate_runtime_bindings(
        task, action, principal_id="principal-1",
        qualification_snapshot=snapshot, qualification_registry=registry,
    )

    registry.transition(
        "agent-1", "research", "2.1.0",
        expected_status="approved", new_status="monitored",
        actor_id="reviewer-1", evidence_digest="b" * 64,
    )
    with pytest.raises(ValueError, match="worker_qualification_changed"):
        item.validate_runtime_bindings(
            task, action, principal_id="principal-1",
            qualification_snapshot=snapshot, qualification_registry=registry,
        )

def test_runtime_bindings_reject_unqualified_or_unbound_snapshot():
    from core.skill_qualification import SkillQualificationRegistry

    task, action = runtime_pair()
    registry = SkillQualificationRegistry()
    registry.propose("agent-1", "research", "2.1.0", proposer_id="agent-1")
    suspended = registry.transition(
        "agent-1", "research", "2.1.0",
        expected_status="proposed", new_status="suspended",
        actor_id="reviewer-1", evidence_digest="a" * 64,
    )
    with pytest.raises(ValueError, match="worker_qualification_snapshot_mismatch"):
        envelope(qualification_revision="2").validate_runtime_bindings(
            task, action, principal_id="principal-1",
            qualification_snapshot=suspended, qualification_registry=registry,
        )
    with pytest.raises(ValueError, match="worker_qualification_snapshot_mismatch"):
        envelope(qualification_revision="2").validate_runtime_bindings(
            task, action, principal_id="principal-1",
            qualification_snapshot=suspended,
        )

@pytest.mark.parametrize("revision", [True, 4.0, 0, -1])
def test_runtime_bindings_reject_noncanonical_qualification_revisions(revision):
    from core.skill_qualification import SkillQualification

    task, action = runtime_pair()
    snapshot = SkillQualification(
        "agent-1", "research", "2.1.0", "approved", "a" * 64,
        "reviewer-1", revision,
    )

    class Registry:
        def get(self, agent_id, skill_name, version):
            return snapshot

    with pytest.raises(ValueError, match="worker_qualification_snapshot_mismatch"):
        envelope().validate_runtime_bindings(
            task, action, principal_id="principal-1",
            qualification_snapshot=snapshot, qualification_registry=Registry(),
        )


def test_runtime_bindings_reject_closed_qualification_registry():
    task, action = runtime_pair()
    registry, snapshot = make_approved_qualification_registry()
    registry.close()
    with pytest.raises(ValueError, match="worker_qualification_registry_unavailable"):
        envelope().validate_runtime_bindings(
            task, action, principal_id="principal-1",
            qualification_snapshot=snapshot, qualification_registry=registry,
        )

def test_canonical_worker_adapter_rejects_noncanonical_dispatch_identity_inputs():
    from core.worker_execution import CanonicalWorkerAdapter
    from core.contracts import ActionSpec, TaskSpec

    class Gate:
        def authorize_and_execute(self, *args, **kwargs):
            raise AssertionError("gate_must_not_run")

    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("untrusted_string_method_called")

    class ExtendedTask(TaskSpec):
        pass

    class ExtendedAction(ActionSpec):
        pass

    class Agent:
        agent_id = "agent-1"

    task, action = runtime_pair()
    adapter = CanonicalWorkerAdapter(Gate())

    derived_task = ExtendedTask(
        task.task_id, task.task_type, task.objective, task.input,
        task.constraints, task.verification_requirements, task.risk_class, task.execution_id,
    )
    rejected_task = adapter.execute(
        Agent(), derived_task, action, calls_used=0, execution_id="exec-1",
    )
    assert rejected_task.verification.reason == "worker_task_invalid"

    derived_action = ExtendedAction(
        action.action_id, action.action_type, action.target, action.parameters,
        action.risk_class, action.requires_authorization, action.execution_id,
    )
    rejected_action = adapter.execute(
        Agent(), task, derived_action, calls_used=0, execution_id="exec-1",
    )
    assert rejected_action.verification.reason == "worker_action_invalid"

    rejected_execution = adapter.execute(
        Agent(), task, action, calls_used=0, execution_id=HostileString("exec-1"),
    )
    assert rejected_execution.verification.reason == "worker_execution_identity_required"

    class HostileAgent:
        agent_id = HostileString("agent-1")

    rejected_agent = adapter.execute(
        HostileAgent(), task, action, calls_used=0, execution_id="exec-1",
    )
    assert rejected_agent.verification.reason == "worker_agent_identity_required"


def test_runtime_bindings_reject_derived_contracts_and_substituted_identity_registry():
    from core.identity import AgentIdentityAuthority, IdentityRegistry

    task, action = runtime_pair()
    item = envelope()

    class ExtendedTask(TaskSpec):
        pass

    class ExtendedAction(ActionSpec):
        pass

    class ForgedRegistry:
        def is_trusted(self, identity):
            return True

    identity, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    registry.register(identity)

    derived_task = ExtendedTask(
        task.task_id, task.task_type, task.objective, task.input,
        task.constraints, task.verification_requirements, task.risk_class, task.execution_id,
    )
    with pytest.raises(ValueError, match="worker_task_invalid"):
        item.validate_runtime_bindings(derived_task, action, principal_id="principal-1")

    derived_action = ExtendedAction(
        action.action_id, action.action_type, action.target, action.parameters,
        action.risk_class, action.requires_authorization, action.execution_id,
    )
    with pytest.raises(ValueError, match="worker_action_invalid"):
        item.validate_runtime_bindings(task, derived_action, principal_id="principal-1")

    with pytest.raises(ValueError, match="worker_identity_not_trusted"):
        item.validate_runtime_bindings(
            task, action, principal_id="principal-1",
            identity=identity, identity_registry=ForgedRegistry(),
        )

    item.validate_runtime_bindings(
        task, action, principal_id="principal-1",
        identity=identity, identity_registry=registry,
    )

def test_runtime_bindings_require_exact_qualification_registry_authority():
    from core.skill_qualification import SkillQualification

    task, action = runtime_pair()
    snapshot = SkillQualification(
        "agent-1", "research", "2.1.0", "approved", "a" * 64, "reviewer-1", 4,
    )

    class SubstitutedRegistry:
        def get(self, agent_id, skill_name, version):
            return snapshot

    with pytest.raises(ValueError, match="worker_qualification_snapshot_mismatch"):
        envelope().validate_runtime_bindings(
            task, action, principal_id="principal-1",
            qualification_snapshot=snapshot, qualification_registry=SubstitutedRegistry(),
        )


def test_complete_runtime_bindings_require_every_authority_and_evidence_reference():
    from core.context import ContextSnapshot
    from core.evidence_digest import action_spec_digest, context_snapshot_digest
    from core.identity import AgentIdentityAuthority, IdentityRegistry
    from core.tools import CapabilityMetadata
    from core.universal_intelligence import SpecialistRoute

    task, action = runtime_pair()
    context = ContextSnapshot("root-task-1", {"objective": "find evidence"}, ("root-task-1",), 1)
    route = SpecialistRoute("scientific_research", "eurelian", "specialist", "test route")
    identity, _ = AgentIdentityAuthority.generate("agent-1")
    identity_registry = IdentityRegistry()
    identity_registry.register(identity)
    qualification_registry, qualification = make_approved_qualification_registry()
    item = envelope(
        uif_route_id=route.route_id,
        interaction_context_digest=context_snapshot_digest(context),
        action_spec_digest=action_spec_digest(action),
    )

    item.validate_complete_runtime_bindings(
        task, action, principal_id="principal-1", parent_task=parent_task(),
        context_snapshot=context,
        capability_metadata=CapabilityMetadata("search", "1.0.0", "pure", "normal"),
        identity=identity, identity_registry=identity_registry,
        recovery_epoch=3, specialist_route=route,
        qualification_snapshot=qualification,
        qualification_registry=qualification_registry,
    )


def test_complete_runtime_bindings_fail_closed_when_any_binding_is_missing():
    task, action = runtime_pair()
    with pytest.raises(ValueError, match="worker_context_binding_required"):
        envelope().validate_complete_runtime_bindings(
            task, action, principal_id="principal-1",
        )

def test_worker_adapter_rejects_browser_task_without_session_client_binding():
    from core.worker_execution import CanonicalWorkerAdapter

    calls = []

    class Agent:
        agent_id = "agent-1"

        def run(self, task):
            calls.append(task.task_id)
            return "must not execute"

    task = TaskSpec(
        "step-1", "research", "find evidence", {"q": "x"},
        constraints={
            "_noryx7_origin": "noryx-browser",
            "_noryx7_client_id": "client-42",
        },
        risk_class="normal", execution_id="exec-1",
    )
    action = ActionSpec(
        "act:step-1", "search", target="find evidence",
        parameters={
            "task_id": "step-1", "task_type": "research",
            "risk_class": "normal", "execution_id": "exec-1",
        },
        risk_class="normal", execution_id="exec-1",
    )
    adapter = CanonicalWorkerAdapter(action_gate=None)
    result = adapter.execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
    )

    assert result.result is None
    assert result.verification.reason == "session_client_binding_mismatch"
    assert calls == []


def test_worker_adapter_rejects_substituted_session_client_label_before_dispatch():
    from core.worker_execution import CanonicalWorkerAdapter

    calls = []

    class Agent:
        agent_id = "agent-1"

        def run(self, task):
            calls.append(task.task_id)
            return "must not execute"

    task = TaskSpec(
        "step-1", "research", "find evidence", {"q": "x"},
        constraints={
            "_noryx7_origin": "noryx-browser",
            "_noryx7_client_id": "client-42",
        },
        risk_class="normal", execution_id="exec-1",
    )
    action = ActionSpec(
        "act:step-1", "search", target="find evidence",
        parameters={
            "task_id": "step-1", "task_type": "research",
            "risk_class": "normal", "execution_id": "exec-1",
        },
        risk_class="normal", execution_id="exec-1",
    )
    adapter = CanonicalWorkerAdapter(action_gate=None)
    result = adapter.execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
        session_client_id="client-43",
    )

    assert result.result is None
    assert result.verification.reason == "session_client_binding_mismatch"
    assert calls == []


def test_worker_execution_envelope_rejects_unencodable_utf8_bindings():
    with pytest.raises(ValueError, match="principal_id_invalid_unicode"):
        envelope(principal_id="bad" + chr(0xD800))
    with pytest.raises(ValueError, match="provider_operation_id_invalid_unicode"):
        envelope(effect_class="idempotent", provider_operation_id="bad" + chr(0xD800))


def test_canonical_worker_envelope_mode_fails_closed_before_side_effects():
    from core.worker_execution import CanonicalWorkerAdapter
    calls = []

    class Gate:
        def authorize_and_execute(self, action, callback, **kwargs):
            calls.append("gate")
            return type("Decision", (), {"allowed": True, "verification": VerificationResult(True, "action_gate", "ok")})(), callback()

    class Agent:
        agent_id = "agent-1"
        def run(self, task):
            calls.append("agent")
            return AgentResult(self.agent_id, task.task_id, "completed", "ok", VerificationResult(True, "agent_result", "ok"), task.execution_id)

    task, action = runtime_pair()
    result = CanonicalWorkerAdapter(Gate()).execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
        execution_envelope=envelope(), envelope_bindings={},
    )
    assert result.result is None
    assert result.verification.reason == "worker_authenticated_principal_binding_mismatch"
    assert calls == []


def test_canonical_worker_envelope_mode_validates_all_authorities_before_and_after_dispatch(tmp_path):
    from core.context import ContextSnapshot
    from core.evidence_digest import action_spec_digest, context_snapshot_digest
    from core.identity import AgentIdentity, IdentityRegistry
    from core.skill_qualification import SkillQualificationRegistry
    from core.tools import CapabilityMetadata
    from core.universal_intelligence import SpecialistRoute
    from core.worker_execution import CanonicalWorkerAdapter
    from core.recovery import RecoveryController

    task, action = runtime_pair()
    context = ContextSnapshot("root-task-1", {"objective": "find evidence"}, ("root-task-1",), 1)
    route = SpecialistRoute("scientific_research", "eurelian", "specialist", "test route")
    worker_identity = AgentIdentity("agent-1", b"\x05" * 32)
    principal = AgentIdentity("principal-1", b"\x06" * 32)
    identity_registry = IdentityRegistry()
    identity_registry.register(worker_identity)
    principal_registry = IdentityRegistry()
    principal_registry.register(principal)
    qualification_registry, qualification = make_approved_qualification_registry()
    recovery = RecoveryController(sqlite_path=str(tmp_path / "worker-recovery.sqlite"))
    assert recovery.durable is True
    observed_recovery_epochs = []
    original_run_if_normal = recovery.run_if_normal

    def record_recovery_epoch(operation, *, expected_epoch=None):
        observed_recovery_epochs.append(expected_epoch)
        return original_run_if_normal(operation, expected_epoch=expected_epoch)

    recovery.run_if_normal = record_recovery_epoch
    item = envelope(
        uif_route_id=route.route_id,
        recovery_epoch=recovery.epoch,
        interaction_context_digest=context_snapshot_digest(context),
        action_spec_digest=action_spec_digest(action),
    )
    bindings = {
        "principal_id": principal.agent_id,
        "principal_registry": principal_registry,
        "parent_task": parent_task(),
        "context_snapshot": context,
        "capability_metadata": CapabilityMetadata("search", "1.0.0", "pure", "normal"),
        "specialist_route": route,
        "qualification_snapshot": qualification,
        "qualification_registry": qualification_registry,
        "recovery_epoch": recovery.epoch,
    }

    class Gate:
        def authorize_and_execute(self, action, callback, **kwargs):
            decision = type("Decision", (), {"allowed": True, "verification": VerificationResult(True, "action_gate", "ok")})()
            return decision, callback()

    class Agent:
        agent_id = "agent-1"
        identity = worker_identity
        def run(self, task):
            return AgentResult(self.agent_id, task.task_id, "completed", "ok", VerificationResult(True, "agent_result", "ok"), task.execution_id)

    result = CanonicalWorkerAdapter(Gate(), identity_registry=identity_registry, recovery=recovery).execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
        authenticated_principal=principal, execution_envelope=item,
        envelope_bindings=bindings,
    )
    assert result.verification.valid
    assert result.result.output == "ok"
    assert observed_recovery_epochs == [item.recovery_epoch]
    recovery.close()
    reopened = RecoveryController(sqlite_path=str(tmp_path / "worker-recovery.sqlite"))
    try:
        assert reopened.snapshot() == (reopened.state.NORMAL, item.recovery_epoch)
    finally:
        reopened.close()


def test_canonical_worker_envelope_mode_rejects_qualification_change_after_dispatch():
    from core.context import ContextSnapshot
    from core.evidence_digest import action_spec_digest, context_snapshot_digest
    from core.identity import AgentIdentity, IdentityRegistry
    from core.tools import CapabilityMetadata
    from core.universal_intelligence import SpecialistRoute
    from core.worker_execution import CanonicalWorkerAdapter
    from core.recovery import RecoveryController

    task, action = runtime_pair()
    context = ContextSnapshot("root-task-1", {"objective": "find evidence"}, ("root-task-1",), 1)
    route = SpecialistRoute("scientific_research", "eurelian", "specialist", "test route")
    worker_identity = AgentIdentity("agent-1", b"\x07" * 32)
    principal = AgentIdentity("principal-1", b"\x08" * 32)
    identity_registry = IdentityRegistry()
    identity_registry.register(worker_identity)
    principal_registry = IdentityRegistry()
    principal_registry.register(principal)
    qualification_registry, qualification = make_approved_qualification_registry()
    recovery = RecoveryController()
    item = envelope(
        uif_route_id=route.route_id,
        recovery_epoch=recovery.epoch,
        interaction_context_digest=context_snapshot_digest(context),
        action_spec_digest=action_spec_digest(action),
    )
    bindings = {
        "principal_id": principal.agent_id,
        "principal_registry": principal_registry,
        "parent_task": parent_task(),
        "context_snapshot": context,
        "capability_metadata": CapabilityMetadata("search", "1.0.0", "pure", "normal"),
        "specialist_route": route,
        "qualification_snapshot": qualification,
        "qualification_registry": qualification_registry,
        "recovery_epoch": recovery.epoch,
    }

    class Gate:
        def authorize_and_execute(self, action, callback, **kwargs):
            output = callback()
            qualification_registry.transition(
                "agent-1", "research", "2.1.0", expected_status="approved",
                new_status="monitored", actor_id="reviewer-1", evidence_digest="b" * 64,
            )
            return type("Decision", (), {"allowed": True, "verification": VerificationResult(True, "action_gate", "ok")})(), output

    class Agent:
        agent_id = "agent-1"
        identity = worker_identity
        def run(self, task):
            return AgentResult(self.agent_id, task.task_id, "completed", "ok", VerificationResult(True, "agent_result", "ok"), task.execution_id)

    result = CanonicalWorkerAdapter(Gate(), identity_registry=identity_registry, recovery=recovery).execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
        authenticated_principal=principal, execution_envelope=item,
        envelope_bindings=bindings,
    )
    assert result.result is None
    assert not result.verification.valid
    assert result.verification.reason == "worker_qualification_changed"

def test_strict_worker_envelope_requires_live_recovery_authority_before_dispatch():
    from core.identity import AgentIdentity
    from core.worker_execution import CanonicalWorkerAdapter

    calls = []

    class Gate:
        def authorize_and_execute(self, action, callback, **kwargs):
            calls.append("gate")
            return type("Decision", (), {"allowed": True, "verification": VerificationResult(True, "action_gate", "ok")})(), callback()

    class Agent:
        agent_id = "agent-1"
        def run(self, task):
            calls.append("agent")
            return AgentResult(self.agent_id, task.task_id, "completed", "ok", VerificationResult(True, "agent_result", "ok"), task.execution_id)

    task, action = runtime_pair()
    principal = AgentIdentity("principal-1", b"\x09" * 32)
    from core.identity import IdentityRegistry
    principal_registry = IdentityRegistry()
    principal_registry.register(principal)
    result = CanonicalWorkerAdapter(Gate()).execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
        authenticated_principal=principal, execution_envelope=envelope(),
        envelope_bindings={"principal_id": principal.agent_id, "principal_registry": principal_registry},
    )
    assert result.result is None
    assert result.verification.reason == "worker_recovery_authority_required"
    assert calls == []



def test_provider_operation_id_is_canonical_and_can_be_bound_to_effect_envelope():
    from core.tools import provider_operation_id

    operation_id = provider_operation_id("exec-1", "act:step-1")
    expected = __import__("hashlib").sha256(
        b"noryx7/provider-operation/v1" + bytes([0])
        + b"exec-1" + bytes([0]) + b"act:step-1"
    ).hexdigest()
    assert operation_id == expected
    item = envelope(effect_class="idempotent", provider_operation_id=operation_id)
    assert item.provider_operation_id == operation_id
    task, action = runtime_pair()
    item.validate_runtime_bindings(task, action, principal_id="principal-1")


@pytest.mark.parametrize(
    "execution_id,action_id,reason",
    [
        ("", "act:step-1", "provider_execution_identity_required"),
        ("exec-1", "", "stable_provider_operation_id_required"),
        ("bad" + chr(0xD800), "act:step-1", "provider_operation_identity_invalid_unicode"),
    ],
)
def test_provider_operation_id_rejects_invalid_identity(execution_id, action_id, reason):
    from core.tools import provider_operation_id

    with pytest.raises(ValueError, match=reason):
        provider_operation_id(execution_id, action_id)


def test_worker_envelope_rejects_provider_operation_identity_drift():
    task, action = runtime_pair()
    item = envelope(effect_class="idempotent", provider_operation_id="wrong-operation")
    with pytest.raises(ValueError, match="worker_provider_operation_identity_mismatch"):
        item.validate_runtime_bindings(task, action, principal_id="principal-1")


def test_pure_worker_envelope_rejects_unexpected_provider_operation_identity():
    task, action = runtime_pair()
    item = envelope(provider_operation_id="unexpected-operation")
    with pytest.raises(ValueError, match="worker_provider_operation_identity_unexpected"):
        item.validate_runtime_bindings(task, action, principal_id="principal-1")


def test_principal_proof_result_is_not_coerced_into_worker_agent_identity():
    from gateway.principal_proof import AuthenticatedPrincipal
    from core.worker_execution import CanonicalWorkerAdapter

    calls = []

    class Gate:
        def authorize_and_execute(self, *args, **kwargs):
            calls.append("dispatch")
            raise AssertionError("unverified principal proof must not reach dispatch")

    class Agent:
        agent_id = "agent-1"

    task, action = runtime_pair()
    proof = AuthenticatedPrincipal(
        "principal-1", "device-key-1", 1, "challenge-1",
        "noryx7-gateway", 100,
    )
    result = CanonicalWorkerAdapter(Gate()).execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
        authenticated_principal=proof,
    )
    assert result.result is None
    assert result.verification.reason == "worker_authenticated_principal_invalid"
    assert calls == []



def test_complete_runtime_bindings_reject_parent_task_identity_drift():
    task, action = runtime_pair()
    wrong_parent = TaskSpec(
        "different-root", "research", "find evidence", {"q": "x"},
        execution_id="exec-1",
    )
    from core.context import ContextSnapshot
    from core.evidence_digest import action_spec_digest, context_snapshot_digest
    from core.identity import AgentIdentityAuthority, IdentityRegistry
    from core.skill_qualification import SkillQualificationRegistry
    from core.tools import CapabilityMetadata
    from core.universal_intelligence import SpecialistRoute

    context = ContextSnapshot("root-task-1", {"objective": "find evidence"}, ("root-task-1",), 1)
    route = SpecialistRoute("scientific_research", "eurelian", "specialist", "test route")
    identity, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    registry.register(identity)
    qualifications, qualification = make_approved_qualification_registry()
    item = envelope(
        uif_route_id=route.route_id,
        interaction_context_digest=context_snapshot_digest(context),
        action_spec_digest=action_spec_digest(action),
    )
    with pytest.raises(ValueError, match="worker_parent_task_binding_mismatch"):
        item.validate_complete_runtime_bindings(
            task, action, principal_id="principal-1", parent_task=wrong_parent,
            context_snapshot=context,
            capability_metadata=CapabilityMetadata("search", "1.0.0", "pure", "normal"),
            identity=identity, identity_registry=registry,
            recovery_epoch=3, specialist_route=route,
            qualification_snapshot=qualification,
            qualification_registry=qualifications,
        )


def test_strict_worker_adapter_rejects_missing_parent_task_before_dispatch():
    from core.context import ContextSnapshot
    from core.evidence_digest import action_spec_digest, context_snapshot_digest
    from core.identity import AgentIdentity, IdentityRegistry
    from core.tools import CapabilityMetadata
    from core.universal_intelligence import SpecialistRoute
    from core.worker_execution import CanonicalWorkerAdapter
    from core.recovery import RecoveryController

    task, action = runtime_pair()
    principal = AgentIdentity("principal-1", b"\x0a" * 32)
    worker = AgentIdentity("agent-1", b"\x0b" * 32)
    principals, workers = IdentityRegistry(), IdentityRegistry()
    principals.register(principal)
    workers.register(worker)
    qualifications, qualification = make_approved_qualification_registry()
    route = SpecialistRoute("scientific_research", "eurelian", "specialist", "test route")
    context = ContextSnapshot("root-task-1", {"objective": "find evidence"}, ("root-task-1",), 1)
    item = envelope(
        uif_route_id=route.route_id,
        recovery_epoch=0,
        interaction_context_digest=context_snapshot_digest(context),
        action_spec_digest=action_spec_digest(action),
    )
    calls = []

    class Gate:
        def authorize_and_execute(self, action, callback, **kwargs):
            calls.append("dispatch")
            return type("Decision", (), {"allowed": True, "verification": VerificationResult(True, "action_gate", "ok")})(), callback()

    class Agent:
        agent_id = "agent-1"
        identity = worker
        def run(self, task):
            calls.append("agent")
            return AgentResult(self.agent_id, task.task_id, "completed", "ok", VerificationResult(True, "agent_result", "ok"), task.execution_id)

    bindings = {
        "principal_id": principal.agent_id,
        "principal_registry": principals,
        "context_snapshot": context,
        "capability_metadata": CapabilityMetadata("search", "1.0.0", "pure", "normal"),
        "identity": worker,
        "identity_registry": workers,
        "recovery_epoch": 0,
        "specialist_route": route,
        "qualification_snapshot": qualification,
        "qualification_registry": qualifications,
    }
    result = CanonicalWorkerAdapter(
        Gate(), identity_registry=workers, recovery=RecoveryController(),
    ).execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
        authenticated_principal=principal, execution_envelope=item,
        envelope_bindings=bindings,
    )
    assert result.result is None
    assert result.verification.reason == "worker_parent_task_binding_mismatch"
    assert calls == []



def test_task_spec_rejects_derived_text_and_mapping_contracts():
    class HostileText(str):
        def strip(self):
            raise AssertionError("derived string override must not execute")

    class HostileMapping(dict):
        def __iter__(self):
            raise AssertionError("derived mapping override must not execute")

    task = TaskSpec(
        HostileText("task-1"), "research", "objective", {},
        execution_id="exec-1",
    )
    assert not task.is_well_formed()
    task = TaskSpec(
        "task-1", "research", "objective", {},
        constraints=HostileMapping(), execution_id="exec-1",
    )
    assert not task.is_well_formed()
    task = TaskSpec(
        "task-1", "research", "objective", {},
        constraints={HostileText("key"): "value"}, execution_id="exec-1",
    )
    assert not task.is_well_formed()


def test_action_spec_rejects_derived_text_and_mapping_contracts():
    class HostileText(str):
        def strip(self):
            raise AssertionError("derived string override must not execute")

    class HostileMapping(dict):
        def __iter__(self):
            raise AssertionError("derived mapping override must not execute")

    action = ActionSpec(
        "action-1", "search", target=HostileText("target"),
        parameters={}, execution_id="exec-1",
    )
    assert not action.is_well_formed()
    action = ActionSpec(
        "action-1", "search", parameters=HostileMapping(),
        execution_id="exec-1",
    )
    assert not action.is_well_formed()
    action = ActionSpec(
        "action-1", "search", parameters={HostileText("key"): "value"},
        execution_id="exec-1",
    )
    assert not action.is_well_formed()


@pytest.mark.parametrize("field", ["task_id", "task_type", "objective", "risk_class", "execution_id"])
def test_task_spec_rejects_malformed_unicode_fields(field):
    values = {
        "task_id": "task-1", "task_type": "research",
        "objective": "objective", "input": {},
        "constraints": {}, "verification_requirements": (),
        "risk_class": "normal", "execution_id": "exec-1",
    }
    values[field] = "invalid-" + chr(0xD800)
    assert not TaskSpec(**values).is_well_formed()


@pytest.mark.parametrize("field", ["action_id", "action_type", "target", "risk_class", "execution_id"])
def test_action_spec_rejects_malformed_unicode_fields(field):
    values = {
        "action_id": "action-1", "action_type": "search",
        "target": "target", "parameters": {},
        "risk_class": "normal", "requires_authorization": False,
        "execution_id": "exec-1",
    }
    values[field] = "invalid-" + chr(0xD800)
    assert not ActionSpec(**values).is_well_formed()


def test_authenticated_user_principal_is_distinct_from_worker_agent_identity():
    from core.contracts import AuthenticatedUserPrincipal
    from core.identity import AgentIdentity, AgentIdentityAuthority

    user = AuthenticatedUserPrincipal(
        principal_id="user:alice",
        key_id="browser-key-1",
        key_version=1,
        challenge_id="challenge-1",
        audience="noryx7-gateway",
        session_client_id="browser-1",
        method="POST",
        target="/v1/session",
        body_sha256="a" * 64,
        issued_at=100,
        expires_at=200,
    )
    assert user.is_well_formed()
    identity, _ = AgentIdentityAuthority.generate("worker-1")
    assert type(user) is AuthenticatedUserPrincipal
    assert type(user) is not AgentIdentity
    assert user.principal_id != identity.agent_id


@pytest.mark.parametrize(
    "changes",
    [
        {"key_version": True},
        {"issued_at": False},
        {"expires_at": 100},
        {"method": "GET"},
        {"target": "//attacker.example"},
        {"body_sha256": "A" * 64},
        {"audience": "other-service"},
        {"session_client_id": " "},
        {"principal_id": "bad\ud800"},
    ],
)
def test_authenticated_user_principal_rejects_malformed_claims(changes):
    from core.contracts import AuthenticatedUserPrincipal

    values = {
        "principal_id": "user:alice",
        "key_id": "browser-key-1",
        "key_version": 1,
        "challenge_id": "challenge-1",
        "audience": "noryx7-gateway",
        "session_client_id": "browser-1",
        "method": "POST",
        "target": "/v1/session",
        "body_sha256": "a" * 64,
        "issued_at": 100,
        "expires_at": 200,
    }
    values.update(changes)
    assert not AuthenticatedUserPrincipal(**values).is_well_formed()


def test_worker_envelope_requires_complete_user_identity_and_revalidates_it():
    from core.contracts import AuthenticatedUserPrincipal
    from core.context import ContextSnapshot
    from core.evidence_digest import action_spec_digest, context_snapshot_digest
    from core.identity import AgentIdentityAuthority, IdentityRegistry
    from core.skill_qualification import SkillQualificationRegistry
    from core.tools import CapabilityMetadata
    from core.universal_intelligence import SpecialistRoute

    with pytest.raises(ValueError, match="worker_user_principal_binding_invalid"):
        envelope(user_principal_id="user:alice")

    task, action = runtime_pair()
    context = ContextSnapshot("root-task-1", {"objective": "find evidence"}, ("root-task-1",), 1)
    route = SpecialistRoute("scientific_research", "eurelian", "specialist", "test route")
    worker, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    registry.register(worker)
    qualifications, qualification = make_approved_qualification_registry()
    user = AuthenticatedUserPrincipal._from_verified_gateway_session(
        principal_id="user:alice", key_id="device-key-1", key_version=1,
        challenge_id="challenge-1", audience="noryx7-gateway",
        session_client_id="browser-1", method="POST", target="/v1/session",
        body_sha256="a" * 64, issued_at=100, expires_at=200,
    )
    item = envelope(
        uif_route_id=route.route_id,
        interaction_context_digest=context_snapshot_digest(context),
        action_spec_digest=action_spec_digest(action),
        user_principal_id=user.principal_id,
        user_key_id=user.key_id,
        user_key_version=user.key_version,
        user_challenge_id=user.challenge_id,
        user_session_client_id=user.session_client_id,
        user_request_body_sha256=user.body_sha256,
        user_audience=user.audience,
        user_method=user.method,
        user_target=user.target,
        user_issued_at=user.issued_at,
        user_expires_at=user.expires_at,
    )
    common = dict(
        principal_id="principal-1",
        parent_task=parent_task(),
        context_snapshot=context,
        capability_metadata=CapabilityMetadata("search", "1.0.0", "pure", "normal"),
        identity=worker,
        identity_registry=registry,
        recovery_epoch=3,
        specialist_route=route,
        qualification_snapshot=qualification,
        qualification_registry=qualifications,
    )
    with pytest.raises(ValueError, match="worker_user_principal_binding_mismatch"):
        item.validate_complete_runtime_bindings(
            task, action, user_principal_binding=None, **common,
        )
    substituted = AuthenticatedUserPrincipal(
        "user:bob", "device-key-1", 1, "challenge-1",
        "noryx7-gateway", "browser-1", "POST", "/v1/session",
        "a" * 64, 100, 200,
    )
    with pytest.raises(ValueError, match="worker_user_principal_binding_mismatch"):
        item.validate_complete_runtime_bindings(
            task, action, user_principal_binding=substituted, **common,
        )
    body_substituted = AuthenticatedUserPrincipal(
        "user:alice", "device-key-1", 1, "challenge-1",
        "noryx7-gateway", "browser-1", "POST", "/v1/session",
        "b" * 64, 100, 200,
    )
    with pytest.raises(ValueError, match="worker_user_principal_binding_mismatch"):
        item.validate_complete_runtime_bindings(
            task, action, user_principal_binding=body_substituted, **common,
        )
    item.validate_complete_runtime_bindings(
        task, action, user_principal_binding=user, **common,
    )
    forged_matching_claims = AuthenticatedUserPrincipal(
        "user:alice", "device-key-1", 1, "challenge-1",
        "noryx7-gateway", "browser-1", "POST", "/v1/session",
        "a" * 64, 100, 200,
    )
    with pytest.raises(ValueError, match="worker_user_principal_binding_mismatch"):
        item.validate_complete_runtime_bindings(
            task, action, user_principal_binding=forged_matching_claims, **common,
        )

    claim_substitutions = (
        AuthenticatedUserPrincipal(
            "user:alice", "device-key-1", 1, "challenge-1",
            "other-audience", "browser-1", "POST", "/v1/session",
            "a" * 64, 100, 200,
        ),
        AuthenticatedUserPrincipal(
            "user:alice", "device-key-1", 1, "challenge-1",
            "noryx7-gateway", "browser-1", "PUT", "/v1/session",
            "a" * 64, 100, 200,
        ),
        AuthenticatedUserPrincipal(
            "user:alice", "device-key-1", 1, "challenge-1",
            "noryx7-gateway", "browser-1", "POST", "/v1/other",
            "a" * 64, 100, 200,
        ),
        AuthenticatedUserPrincipal(
            "user:alice", "device-key-1", 1, "challenge-1",
            "noryx7-gateway", "browser-1", "POST", "/v1/session",
            "a" * 64, 101, 200,
        ),
        AuthenticatedUserPrincipal(
            "user:alice", "device-key-1", 1, "challenge-1",
            "noryx7-gateway", "browser-1", "POST", "/v1/session",
            "a" * 64, 100, 201,
        ),
    )
    for substituted_claims in claim_substitutions:
        with pytest.raises(ValueError, match="worker_user_principal_binding_mismatch"):
            item.validate_complete_runtime_bindings(
                task, action, user_principal_binding=substituted_claims, **common,
            )


@pytest.mark.parametrize("digest", [None, 7, [], "A" * 64, "g" * 64])
def test_worker_envelope_rejects_malformed_user_body_digest_without_type_error(digest):
    user_fields = {
        "user_principal_id": "user:alice",
        "user_key_id": "device-key-1",
        "user_key_version": 1,
        "user_challenge_id": "challenge-1",
        "user_session_client_id": "browser-1",
        "user_request_body_sha256": digest,
    }
    with pytest.raises(ValueError, match="worker_user_principal_body_digest_invalid"):
        envelope(**user_fields)


def test_canonical_worker_adapter_forwards_exact_approval_grant_to_tool_executor():
    from core.worker_execution import CanonicalWorkerAdapter
    from core.contracts import VerificationResult

    class Capabilities:
        def resolve(self, action_type):
            return object() if action_type == "publish" else None

    class ToolExecutor:
        capabilities = Capabilities()
        action_gate = None

        def __init__(self):
            self.received = None

        def execute(self, action, *, calls_used, execution_id, principal, grant=None):
            self.received = (action, calls_used, execution_id, principal, grant)
            return "published", VerificationResult(True, "tool", "verified")

    class Gate:
        def authorize_and_execute(self, *args, **kwargs):
            raise AssertionError("capability_dispatch_must_use_tool_executor")

    class Agent:
        agent_id = "agent-1"
        identity = "principal-object"

    task, action = runtime_pair()
    action = ActionSpec(
        action.action_id, "publish", target="approved-target",
        execution_id=action.execution_id, requires_authorization=True,
    )
    gate = Gate()
    tools = ToolExecutor()
    tools.action_gate = gate
    grant = object()
    result = CanonicalWorkerAdapter(gate, tool_executor=tools).execute(
        Agent(), task, action, calls_used=0, execution_id="exec-1",
        authorization_grant=grant,
    )
    assert result.verification.valid
    assert tools.received == (action, 0, "exec-1", None, grant)
