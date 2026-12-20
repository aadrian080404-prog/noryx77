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

    expected = CapabilityMetadata("lookup", "2.3.1", "pure", "normal")
    assert registry.resolve("lookup") == expected
    assert not callable(registry.resolve("lookup"))
    assert registry.risk("lookup") == "normal"
    assert registry.metadata("lookup") == expected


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
    from core.actions import ActionGate, AuthorizationAuthority
    from core.contracts import ActionSpec, VerificationResult
    from core.identity import AgentIdentityAuthority, IdentityRegistry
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
    registry = IdentityRegistry()
    identity, _ = AgentIdentityAuthority.generate("principal-1")
    registry.register(identity)
    authorization = AuthorizationAuthority(
        b"c" * 32, identity_registry=registry,
    )
    gate = ActionGate(
        policy, SecurityBoundary(policy, verifier), RuntimeLimits(),
        authorization=authorization,
    )
    ledger = ProviderOperationLedger(str(tmp_path / "tool-provider-ledger.sqlite"))
    provider = ResilientProviderExecutor(operation_ledger=ledger)
    calls = []
    provider.register(Provider(
        "payment-provider", frozenset({"charge"}),
        lambda request: calls.append(request) or {"receipt": "accepted"},
        supports_idempotency_key=True,
    ))
    tools = ToolExecutor(gate, verifier, provider_executor=provider)
    assert provider.recovery_controller is gate.security.recovery
    tools.capabilities.register(
        "charge", lambda *_: pytest.fail("raw handler must not execute"),
        effect_class="non_idempotent",
    )
    action = ActionSpec(
        action_id="stable-charge-1", action_type="charge",
        target="merchant:42", parameters={"amount": 125},
        requires_authorization=True, execution_id="execution-1",
    )
    grant = authorization.issue(action, "execution-1", principal=identity)

    output, check = tools.execute(
        action, execution_id="execution-1", principal=identity, grant=grant,
    )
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

    replay_output, replay_check = tools.execute(
        action, execution_id="execution-1", principal=identity, grant=grant,
    )
    assert replay_output is None
    assert replay_check.valid is False
    assert ledger.get(operation_id).attempt_count == 1
    assert len(calls) == 1

    # Once bound to ToolExecutor, a direct provider call cannot supply its own
    # permissive authorizer to bypass the ActionGate.
    with pytest.raises(
        PermissionError,
        match="provider_dispatch_requires_action_gate",
    ):
        provider.execute(
            "charge", {"amount": 125},
            principal_id=identity.agent_id,
            logical_target="merchant:42",
            authorize=lambda *_: True,
            operation_id="direct-provider-bypass",
        )
    assert len(calls) == 1
    ledger.close()
    registry.close()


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




def test_frontier_capabilities_declare_effect_classes_explicitly():
    from core.frontier_capabilities import install_frontier_capabilities

    class Executor:
        def __init__(self):
            self.capabilities = CapabilityRegistry()

    executor = Executor()
    install_frontier_capabilities(executor)
    assert executor.capabilities.metadata("web_research").effect_class == "pure"
    assert executor.capabilities.metadata("chess_analyze").effect_class == "pure"
    for name in ("payments", "flights", "insurance"):
        assert executor.capabilities.metadata(name).effect_class == "idempotent"


def test_public_capability_resolution_never_exposes_handler_reference():
    registry = CapabilityRegistry()
    registry.register("lookup", handler, effect_class="pure")
    resolved = registry.resolve("lookup")
    assert isinstance(resolved, CapabilityMetadata)
    assert not callable(resolved)
    assert resolved.name == "lookup"


def test_tool_executor_rejects_split_provider_recovery_authority():
    from core.actions import ActionGate
    from core.limits import RuntimeLimits
    from core.provider_resilience import ResilientProviderExecutor
    from core.recovery import RecoveryController
    from core.security import SecurityBoundary
    from core.tools import ToolExecutor

    class AllowPolicy:
        def evaluate(self, action):
            return {"allowed": True, "reason": "test_authorized"}
        def allows(self, action):
            return True

    class Verifier:
        def verify_output(self, output, *, stage):
            from core.contracts import VerificationResult
            return VerificationResult(True, stage, "verified")

    policy = AllowPolicy()
    verifier = Verifier()
    gate = ActionGate(policy, SecurityBoundary(policy, verifier), RuntimeLimits())
    separate_recovery = RecoveryController()
    provider = ResilientProviderExecutor(recovery_controller=separate_recovery)
    with pytest.raises(ValueError, match="provider_recovery_authority_mismatch"):
        ToolExecutor(gate, verifier, provider_executor=provider)
    separate_recovery.close()
