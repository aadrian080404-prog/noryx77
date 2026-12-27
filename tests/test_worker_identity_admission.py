from types import SimpleNamespace

from core.contracts import ActionSpec, AgentResult, TaskSpec, VerificationResult
from core.identity import AgentIdentityAuthority, IdentityRegistry
from core.worker_execution import CanonicalWorkerAdapter


def _pair():
    task = TaskSpec(
        "step-1", "research", "find evidence", {"q": "x"},
        risk_class="normal", execution_id="exec-1",
    )
    action = ActionSpec(
        "act:step-1", "search", target="find evidence",
        parameters={
            "task_id": "step-1",
            "task_type": "research",
            "risk_class": "normal",
            "execution_id": "exec-1",
        },
        risk_class="normal", execution_id="exec-1",
    )
    return task, action


class _Gate:
    def __init__(self):
        self.calls = 0
        self.received_principal = None

    def authorize_and_execute(self, action, callback, *, calls_used, execution_id, principal=None):
        self.calls += 1
        self.received_principal = principal
        result = callback()
        return SimpleNamespace(
            allowed=True,
            verification=VerificationResult(True, "action_gate", "authorized"),
        ), result


class _Agent:
    def __init__(self, identity, on_run=None):
        self.identity = identity
        self.agent_id = identity.agent_id
        self._on_run = on_run

    def run(self, task):
        if self._on_run is not None:
            self._on_run()
        return AgentResult(
            self.agent_id, task.task_id, "completed", "ok",
            VerificationResult(True, "agent_result", "verified"),
            task.execution_id,
        )


def test_canonical_worker_rejects_unregistered_ed25519_identity_before_gate():
    identity, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    gate = _Gate()
    task, action = _pair()

    result = CanonicalWorkerAdapter(
        gate, identity_registry=registry,
    ).execute(
        _Agent(identity), task, action,
        calls_used=0, execution_id="exec-1",
    )

    assert result.result is None
    assert result.verification.reason == "worker_agent_identity_not_trusted"
    assert gate.calls == 0



def test_canonical_worker_does_not_accept_forged_denial_verification():
    class ForgedVerificationResult(VerificationResult):
        def is_well_formed(self):
            return True

    class DenyingGate:
        def authorize_and_execute(self, action, callback, *, calls_used, execution_id, principal=None):
            return SimpleNamespace(
                allowed=False,
                verification=ForgedVerificationResult(
                    True, "action_gate", "forged_authorization",
                ),
            ), None

    identity, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    registry.register(identity)
    task, action = _pair()

    result = CanonicalWorkerAdapter(
        DenyingGate(), identity_registry=registry,
    ).execute(
        _Agent(identity), task, action,
        calls_used=0, execution_id="exec-1",
    )

    assert result.result is None
    assert result.verification.reason == "invalid_action_gate_decision"
    assert result.verification.valid is False



def test_worker_rejects_non_boolean_action_gate_allow_value():
    class TruthyGate:
        def authorize_and_execute(self, action, callback, *, calls_used, execution_id, principal=None):
            return SimpleNamespace(
                allowed=1,
                verification=VerificationResult(True, "action_gate", "authorized"),
            ), None

    identity, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    registry.register(identity)
    task, action = _pair()

    result = CanonicalWorkerAdapter(
        TruthyGate(), identity_registry=registry,
    ).execute(
        _Agent(identity), task, action,
        calls_used=0, execution_id="exec-1",
    )

    assert result.result is None
    assert result.verification.reason == "invalid_action_gate_decision"


def test_canonical_worker_rechecks_ed25519_identity_after_agent_execution():
    identity, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    registry.register(identity)
    gate = _Gate()
    task, action = _pair()
    agent = _Agent(identity, on_run=lambda: registry.revoke("agent-1"))

    result = CanonicalWorkerAdapter(
        gate, identity_registry=registry,
    ).execute(
        agent, task, action,
        calls_used=0, execution_id="exec-1",
    )

    assert result.result is None
    assert result.verification.reason == "worker_agent_identity_revoked"
    assert gate.calls == 1



class _Capabilities:
    @staticmethod
    def resolve(name):
        return object()


class _ToolExecutor:
    def __init__(self, action_gate):
        self.action_gate = action_gate
        self.capabilities = _Capabilities()
        self.received_principal = object()

    def execute(self, action, *, calls_used, execution_id, principal=None):
        self.received_principal = principal
        return "ok", VerificationResult(True, "tool_result", "verified")



def test_canonical_worker_rejects_forged_verification_subclass_from_tool_executor():
    class ForgedVerificationResult(VerificationResult):
        def is_well_formed(self):
            return True

    class ForgedToolExecutor(_ToolExecutor):
        def execute(self, action, *, calls_used, execution_id, principal=None):
            return "forged-output", ForgedVerificationResult(
                True, "tool_result", "forged",
            )

    identity, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    registry.register(identity)
    gate = _Gate()
    tool_executor = ForgedToolExecutor(gate)
    task, action = _pair()

    result = CanonicalWorkerAdapter(
        gate, tool_executor=tool_executor, identity_registry=registry,
    ).execute(
        _Agent(identity), task, action,
        calls_used=0, execution_id="exec-1",
    )

    assert result.result is None
    assert result.verification.reason == "invalid_capability_verification"


def test_tool_executor_receives_authenticated_principal_not_agent_identity():
    identity, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    registry.register(identity)
    gate = _Gate()
    tool_executor = _ToolExecutor(gate)
    authenticated_principal, _ = AgentIdentityAuthority.generate("user-principal")
    task, action = _pair()

    result = CanonicalWorkerAdapter(
        gate, tool_executor=tool_executor, identity_registry=registry,
    ).execute(
        _Agent(identity), task, action,
        calls_used=0, execution_id="exec-1",
        authenticated_principal=authenticated_principal,
    )

    assert result.result is not None
    assert result.verification.valid
    assert tool_executor.received_principal is authenticated_principal
    assert tool_executor.received_principal is not identity



def test_direct_worker_path_passes_authenticated_principal_to_action_gate():
    agent_identity, _ = AgentIdentityAuthority.generate("agent-1")
    principal, _ = AgentIdentityAuthority.generate("user-principal")
    registry = IdentityRegistry()
    registry.register(agent_identity)
    gate = _Gate()
    task, action = _pair()

    result = CanonicalWorkerAdapter(
        gate, identity_registry=registry,
    ).execute(
        _Agent(agent_identity), task, action,
        calls_used=0, execution_id="exec-1",
        authenticated_principal=principal,
    )

    assert result.result is not None
    assert result.verification.valid
    assert gate.received_principal is principal
    assert gate.received_principal is not agent_identity


def test_canonical_worker_rejects_non_identity_authenticated_principal():
    identity, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    registry.register(identity)
    gate = _Gate()
    task, action = _pair()

    result = CanonicalWorkerAdapter(
        gate, identity_registry=registry,
    ).execute(
        _Agent(identity), task, action,
        calls_used=0, execution_id="exec-1",
        authenticated_principal=object(),
    )

    assert result.result is None
    assert result.verification.reason == "worker_authenticated_principal_invalid"
    assert gate.calls == 0


def test_canonical_worker_rejects_truthy_non_boolean_identity_registry_result():
    identity, _ = AgentIdentityAuthority.generate("agent-1")
    registry = IdentityRegistry()
    registry.register(identity)
    registry.is_trusted = lambda _identity: 1
    gate = _Gate()
    task, action = _pair()

    result = CanonicalWorkerAdapter(
        gate, identity_registry=registry,
    ).execute(
        _Agent(identity), task, action,
        calls_used=0, execution_id="exec-1",
    )

    assert result.result is None
    assert result.verification.reason == "worker_agent_identity_not_trusted"
    assert gate.calls == 0
