import pytest

from core.tools import CapabilityMetadata, CapabilityRegistry


def handler(target, parameters):
    return {"target": target}


def test_capability_metadata_preserves_handler_and_risk_contract():
    registry = CapabilityRegistry()
    registry.register(
        "lookup", handler, risk_class="normal",
        version="2.3.1", effect_class="pure",
    )

    assert registry.resolve("lookup") is handler
    assert registry.risk("lookup") == "normal"
    assert registry.metadata("lookup") == CapabilityMetadata(
        "lookup", "2.3.1", "pure", "normal",
    )


def test_capability_metadata_defaults_to_unknown_effect_not_assumed_pure():
    registry = CapabilityRegistry()
    registry.register("legacy", handler)

    metadata = registry.metadata("legacy")
    assert metadata is not None
    assert metadata.version == "1"
    assert metadata.effect_class == "unknown"


@pytest.mark.parametrize("version", ["", " ", None, 1, "x" * 65])
def test_capability_version_must_be_explicit_bounded_text(version):
    registry = CapabilityRegistry()
    with pytest.raises(ValueError, match="invalid_capability_version"):
        registry.register("lookup", handler, version=version)


@pytest.mark.parametrize("effect_class", ["", "parallel", "safe", None, [], {}])
def test_capability_effect_class_must_be_from_closed_vocabulary(effect_class):
    registry = CapabilityRegistry()
    with pytest.raises(ValueError, match="invalid_capability_effect_class"):
        registry.register("lookup", handler, effect_class=effect_class)


def test_unknown_capability_has_no_metadata():
    registry = CapabilityRegistry()
    assert registry.metadata("missing") is None


def test_side_effecting_capability_uses_durable_provider_executor(tmp_path):
    from core.actions import ActionGate
    from core.contracts import ActionSpec, VerificationResult
    from core.identity import AgentIdentityAuthority
    from core.limits import RuntimeLimits
    from core.provider_operation_ledger import ProviderOperationLedger
    from core.provider_resilience import ResilientProviderExecutor
    from core.provider_router import Provider
    from core.security import SecurityBoundary
    from core.tools import ToolExecutor

    class AllowPolicy:
        def evaluate(self, action):
            return {"allowed": True, "reason": "test_authorized"}
        def allows(self, action):
            return True

    class Verifier:
        def verify_output(self, output, *, stage):
            return VerificationResult(True, stage, "verified")

    policy = AllowPolicy()
    verifier = Verifier()
    gate = ActionGate(policy, SecurityBoundary(policy, verifier), RuntimeLimits())
    ledger = ProviderOperationLedger(str(tmp_path / "tool-provider-ledger.sqlite"))
    provider = ResilientProviderExecutor(operation_ledger=ledger)
    calls = []
    provider.register(Provider(
        "payment-provider", frozenset({"charge"}),
        lambda request: calls.append(request) or {"receipt": "accepted"},
        supports_idempotency_key=True,
    ))
    tools = ToolExecutor(gate, verifier, provider_executor=provider)
    tools.capabilities.register(
        "charge", lambda *_: pytest.fail("raw handler must not execute"),
        effect_class="non_idempotent",
    )
    identity, _ = AgentIdentityAuthority.generate("principal-1")
    action = ActionSpec(
        action_id="stable-charge-1", action_type="charge",
        target="merchant:42", parameters={"amount": 125},
        execution_id="execution-1",
    )

    output, check = tools.execute(action, execution_id="execution-1", principal=identity)
    assert check.valid is True
    assert output == {"receipt": "accepted"}
    import hashlib
    operation_id = hashlib.sha256(
        b"noryx7/provider-operation/v1\x00execution-1\x00stable-charge-1"
    ).hexdigest()
    record = ledger.get(operation_id)
    assert record.status == "succeeded"
    assert record.principal_id == identity.agent_id
    assert record.capability == "charge"
    assert record.logical_target == "merchant:42"
    assert record.provider == "payment-provider"
    assert record.attempt_count == 1
    assert calls == [{"payload": {"amount": 125}, "operation_id": operation_id}]

    replay_output, replay_check = tools.execute(action, execution_id="execution-1", principal=identity)
    assert replay_output is None
    assert replay_check.valid is False
    assert ledger.get(operation_id).attempt_count == 1
    assert len(calls) == 1
    ledger.close()


def test_side_effecting_capability_fails_closed_without_ledger():
    from core.actions import ActionGate
    from core.contracts import ActionSpec, VerificationResult
    from core.limits import RuntimeLimits
    from core.security import SecurityBoundary
    from core.tools import ToolExecutor

    class AllowPolicy:
        def evaluate(self, action):
            return {"allowed": True, "reason": "test_authorized"}
        def allows(self, action):
            return True

    class Verifier:
        def verify_output(self, output, *, stage):
            return VerificationResult(True, stage, "verified")

    policy = AllowPolicy()
    verifier = Verifier()
    gate = ActionGate(policy, SecurityBoundary(policy, verifier), RuntimeLimits())
    tools = ToolExecutor(gate, verifier)
    called = []
    tools.capabilities.register(
        "charge", lambda *_: called.append(True) or "charged",
        effect_class="non_idempotent",
    )
    output, check = tools.execute(
        ActionSpec(
            action_id="stable-charge-2", action_type="charge",
            target="merchant:42", parameters={"amount": 125},
            execution_id="execution-2",
        ),
        execution_id="execution-2",
    )
    assert output is None
    assert check.reason == "provider_operation_ledger_required"
    assert called == []



def test_strict_tool_executor_rejects_unknown_effect_class_before_handler_dispatch():
    from core.actions import ActionGate
    from core.contracts import ActionSpec, VerificationResult
    from core.limits import RuntimeLimits
    from core.security import SecurityBoundary
    from core.tools import ToolExecutor

    class AllowPolicy:
        def evaluate(self, action):
            return {"allowed": True, "reason": "test_authorized"}
        def allows(self, action):
            return True

    class Verifier:
        def verify_output(self, output, *, stage):
            return VerificationResult(True, stage, "verified")

    policy = AllowPolicy()
    verifier = Verifier()
    gate = ActionGate(policy, SecurityBoundary(policy, verifier), RuntimeLimits())
    tools = ToolExecutor(gate, verifier, require_explicit_effect_class=True)
    called = []
    tools.capabilities.register(
        "legacy", lambda *_: called.append(True) or "executed",
    )

    output, check = tools.execute(
        ActionSpec(
            action_id="strict-unknown-1", action_type="legacy",
            target="local", parameters={}, execution_id="strict-execution-1",
        ),
        execution_id="strict-execution-1",
    )

    assert output is None
    assert check.reason == "explicit_capability_effect_class_required"
    assert called == []



def test_unknown_effect_class_fails_closed_without_provider_ledger():
    from core.actions import ActionGate
    from core.contracts import ActionSpec, VerificationResult
    from core.limits import RuntimeLimits
    from core.security import SecurityBoundary
    from core.tools import ToolExecutor

    class AllowPolicy:
        def evaluate(self, action):
            return {"allowed": True, "reason": "test_authorized"}
        def allows(self, action):
            return True

    class Verifier:
        def verify_output(self, output, *, stage):
            return VerificationResult(True, stage, "verified")

    policy = AllowPolicy()
    verifier = Verifier()
    gate = ActionGate(policy, SecurityBoundary(policy, verifier), RuntimeLimits())
    tools = ToolExecutor(gate, verifier)
    called = []
    tools.capabilities.register(
        "legacy-unknown", lambda *_: called.append(True) or "unsafe-direct-call",
    )

    output, check = tools.execute(
        ActionSpec(
            action_id="unknown-effect-1", action_type="legacy-unknown",
            target="external:target", parameters={}, execution_id="unknown-execution-1",
        ),
        execution_id="unknown-execution-1",
    )

    assert output is None
    assert check.reason == "provider_operation_ledger_required"
    assert called == []


def test_unknown_effect_class_requires_identity_and_uses_provider_ledger(tmp_path):
    from core.actions import ActionGate
    from core.contracts import ActionSpec, VerificationResult
    from core.identity import AgentIdentityAuthority
    from core.limits import RuntimeLimits
    from core.provider_operation_ledger import ProviderOperationLedger
    from core.provider_resilience import ResilientProviderExecutor
    from core.provider_router import Provider
    from core.security import SecurityBoundary
    from core.tools import ToolExecutor, provider_operation_id

    class AllowPolicy:
        def evaluate(self, action):
            return {"allowed": True, "reason": "test_authorized"}
        def allows(self, action):
            return True

    class Verifier:
        def verify_output(self, output, *, stage):
            return VerificationResult(True, stage, "verified")

    policy = AllowPolicy()
    verifier = Verifier()
    gate = ActionGate(policy, SecurityBoundary(policy, verifier), RuntimeLimits())
    ledger = ProviderOperationLedger(str(tmp_path / "unknown-effect.sqlite"))
    provider = ResilientProviderExecutor(operation_ledger=ledger)
    calls = []
    provider.register(Provider(
        "legacy-provider", frozenset({"legacy"}),
        lambda request: calls.append(request) or {"accepted": True},
        supports_idempotency_key=True,
    ))
    tools = ToolExecutor(gate, verifier, provider_executor=provider)
    tools.capabilities.register(
        "legacy", lambda *_: pytest.fail("unknown-effect raw handler must not execute"),
    )
    identity, _ = AgentIdentityAuthority.generate("principal-unknown")
    action = ActionSpec(
        action_id="legacy-action-1", action_type="legacy",
        target="external:legacy", parameters={"value": 7},
        execution_id="legacy-execution-1",
    )

    denied_output, denied_check = tools.execute(action, execution_id="legacy-execution-1")
    assert denied_output is None
    assert denied_check.reason == "authenticated_provider_principal_required"
    assert calls == []

    output, check = tools.execute(
        action, execution_id="legacy-execution-1", principal=identity,
    )
    assert check.valid is True
    assert output == {"accepted": True}
    operation_id = provider_operation_id("legacy-execution-1", "legacy-action-1")
    record = ledger.get(operation_id)
    assert record is not None
    assert record.status == "succeeded"
    assert record.principal_id == identity.agent_id
    assert calls == [{
        "payload": {"value": 7},
        "operation_id": operation_id,
    }]
    ledger.close()
