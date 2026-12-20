import pytest

from core.provider_execution import ProviderExecutionGateway, _JARVIS_PROVIDER_GATEWAY_AUTHORITY
from core.provider_operation_ledger import ProviderOperationLedger
from core.provider_resilience import ProviderOutcomeIndeterminate
from core.provider_router import Provider
from core.recovery import RecoveryController, RecoveryState


def _trusted_gateway(*args, **kwargs):
    """Test helper simulating JarvisRuntime's post-ActionGate dispatch."""
    gateway = ProviderExecutionGateway(*args, **kwargs)
    gateway._bind_canonical_dispatch()
    original_execute = gateway.execute

    def execute(*call_args, **call_kwargs):
        call_kwargs["_dispatch_authority"] = _JARVIS_PROVIDER_GATEWAY_AUTHORITY
        return original_execute(*call_args, **call_kwargs)

    gateway.execute = execute
    return gateway


def test_gateway_rejects_direct_caller_supplied_authorizer_without_canonical_dispatch(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "direct-gateway-denied.sqlite"))
    calls = []
    gateway = ProviderExecutionGateway(operation_ledger=ledger)
    gateway.register(Provider(
        "primary", frozenset({"payment"}),
        lambda payload: calls.append(payload) or {"charged": True},
        effect_class="non_idempotent",
    ))
    with pytest.raises(PermissionError, match="provider_gateway_requires_canonical_dispatch"):
        gateway.execute(
            "payment", {"amount": 1}, principal_id="principal",
            logical_target="merchant:1", authorize_capability="payment_execute",
            authorize=lambda *_: True, operation_id="direct-gateway-1",
        )
    assert calls == []
    assert ledger.get("direct-gateway-1") is None
    ledger.close()


def test_gateway_uses_durable_ledger_and_stable_operation_id(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "gateway.sqlite"))
    calls = []
    gateway = _trusted_gateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"chat"}), lambda p: calls.append(p) or {"ok": True}, effect_class="non_idempotent"))

    with pytest.raises(ValueError, match="stable_provider_operation_id_required_with_ledger"):
        gateway.execute(
            "chat", {"message": "hello"}, principal_id="principal",
            logical_target="provider:chat", authorize_capability="provider_execute",
            authorize=lambda *_: True,
        )
    assert calls == []

    result = gateway.execute(
        "chat", {"message": "hello"}, principal_id="principal",
        logical_target="provider:chat", authorize_capability="provider_execute",
        authorize=lambda *_: True, operation_id="gateway-op-1",
    )
    assert result.output == {"ok": True}
    assert result.operation_id == "gateway-op-1"
    assert result.provider == "primary"
    assert ledger.get("gateway-op-1").status == "succeeded"
    assert ledger.get("gateway-op-1").attempt_count == 1
    assert len(calls) == 1
    with pytest.raises(RuntimeError, match="provider_operation_state_conflict"):
        gateway.execute(
            "chat", {"message": "hello"}, principal_id="principal",
            logical_target="provider:chat", authorize_capability="provider_execute",
            authorize=lambda *_: True, operation_id="gateway-op-1",
        )
    assert len(calls) == 1
    ledger.close()


def test_gateway_ledger_denies_before_provider_dispatch(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "gateway-denied.sqlite"))
    calls = []
    gateway = _trusted_gateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"chat"}), lambda p: calls.append(p), effect_class="non_idempotent"))
    with pytest.raises(PermissionError, match="execution_not_authorized"):
        gateway.execute(
            "chat", {"message": "hello"}, principal_id="principal",
            logical_target="provider:chat", authorize_capability="provider_execute",
            authorize=lambda *_: False, operation_id="gateway-denied-1",
        )
    # A request denied at preflight must not create durable ledger state.
    assert ledger.get("gateway-denied-1") is None
    assert calls == []
    ledger.close()


def test_gateway_ledger_marks_lost_provider_response_indeterminate(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "gateway-unknown.sqlite"))
    calls = []
    def provider(payload):
        calls.append(payload)
        raise TimeoutError("response lost")
    gateway = _trusted_gateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"payment"}), provider, effect_class="non_idempotent"))
    with pytest.raises(ProviderOutcomeIndeterminate):
        gateway.execute(
            "payment", {"amount": 10}, principal_id="principal",
            logical_target="merchant:1", authorize_capability="payment_execute",
            authorize=lambda actor, capability, target: capability == "payment_execute",
            operation_id="gateway-payment-1",
        )
    record = ledger.get("gateway-payment-1")
    assert record.status == "indeterminate"
    assert record.provider == "primary"
    assert record.attempt_count == 1
    assert len(calls) == 1
    ledger.close()


def test_crash_after_provider_success_before_ledger_commit_is_reconcilable(tmp_path):
    import sqlite3

    path = str(tmp_path / "gateway-crash-after-effect.sqlite")
    calls = []
    ledger = ProviderOperationLedger(path)
    gateway = _trusted_gateway(operation_ledger=ledger)

    def provider(payload):
        calls.append(payload)
        return {"charged": True}

    gateway.register(Provider(
        "primary", frozenset({"payment"}), provider,
        effect_class="non_idempotent",
    ))
    original_finish = ledger.finish

    def fail_success_commit(operation_id, status, *, provider):
        if status == "succeeded":
            raise sqlite3.OperationalError("simulated crash before durable success commit")
        return original_finish(operation_id, status, provider=provider)

    ledger.finish = fail_success_commit
    with pytest.raises(sqlite3.OperationalError, match="simulated crash"):
        gateway.execute(
            "payment", {"amount": 40}, principal_id="principal",
            logical_target="merchant:crash-window",
            authorize_capability="payment_execute", authorize=lambda *_: True,
            operation_id="payment-crash-window-1",
        )

    # The provider may have applied the effect, but the durable dispatch intent
    # remains visible and must be reconciled, never blindly retried.
    assert len(calls) == 1
    assert ledger.get("payment-crash-window-1").status == "dispatched"
    ledger.close()

    recovered_ledger = ProviderOperationLedger(
        path,
        authorize_reconciler_transaction=lambda db, actor, operation_id:
            actor == "independent-reviewer",
    )
    reconciled = recovered_ledger.reconcile(
        "payment-crash-window-1", actor_id="independent-reviewer",
        outcome="applied", receipt_digest="b" * 64,
    )
    assert reconciled.status == "reconciled_applied"

    recovered_gateway = _trusted_gateway(operation_ledger=recovered_ledger)
    recovered_gateway.register(Provider(
        "primary", frozenset({"payment"}), provider,
        effect_class="non_idempotent",
    ))
    with pytest.raises(RuntimeError, match="provider_operation_state_conflict"):
        recovered_gateway.execute(
            "payment", {"amount": 40}, principal_id="principal",
            logical_target="merchant:crash-window",
            authorize_capability="payment_execute", authorize=lambda *_: True,
            operation_id="payment-crash-window-1",
        )
    assert len(calls) == 1
    recovered_ledger.close()


def test_reconciled_applied_operation_remains_fenced_against_replay(tmp_path):
    ledger = ProviderOperationLedger(
        str(tmp_path / "gateway-reconciled-applied.sqlite"),
        authorize_reconciler=lambda actor, operation_id: actor == "independent-reviewer",
    )
    calls = []

    def provider(payload):
        calls.append(payload)
        raise TimeoutError("response lost after dispatch")

    gateway = _trusted_gateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"payment"}), provider, effect_class="non_idempotent"))
    with pytest.raises(ProviderOutcomeIndeterminate):
        gateway.execute(
            "payment", {"amount": 25}, principal_id="principal",
            logical_target="merchant:2", authorize_capability="payment_execute",
            authorize=lambda *_: True, operation_id="payment-applied-1",
        )

    reconciled = ledger.reconcile(
        "payment-applied-1", actor_id="independent-reviewer",
        outcome="applied", receipt_digest="a" * 64,
    )
    assert reconciled.status == "reconciled_applied"
    assert reconciled.provider == "primary"
    assert reconciled.reconciler_id == "independent-reviewer"

    with pytest.raises(RuntimeError, match="provider_operation_state_conflict"):
        gateway.execute(
            "payment", {"amount": 25}, principal_id="principal",
            logical_target="merchant:2", authorize_capability="payment_execute",
            authorize=lambda *_: True, operation_id="payment-applied-1",
        )
    assert len(calls) == 1
    ledger.close()


def test_reconciled_not_applied_operation_can_resume_with_same_stable_id(tmp_path):
    ledger = ProviderOperationLedger(
        str(tmp_path / "gateway-reconciled-not-applied.sqlite"),
        authorize_reconciler=lambda actor, operation_id: actor == "independent-reviewer",
    )
    calls = []

    def provider(payload):
        calls.append(payload)
        if len(calls) == 1:
            raise TimeoutError("response lost")
        return {"settled": True}

    gateway = _trusted_gateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"payment"}), provider, effect_class="non_idempotent"))
    with pytest.raises(ProviderOutcomeIndeterminate):
        gateway.execute(
            "payment", {"amount": 25}, principal_id="principal",
            logical_target="merchant:2", authorize_capability="payment_execute",
            authorize=lambda *_: True, operation_id="payment-not-applied-1",
        )

    reconciled = ledger.reconcile(
        "payment-not-applied-1", actor_id="independent-reviewer",
        outcome="not_applied", receipt_digest="b" * 64,
    )
    assert reconciled.status == "reconciled_not_applied"

    result = gateway.execute(
        "payment", {"amount": 25}, principal_id="principal",
        logical_target="merchant:2", authorize_capability="payment_execute",
        authorize=lambda *_: True, operation_id="payment-not-applied-1",
    )
    assert result.output == {"settled": True}
    assert result.operation_id == "payment-not-applied-1"
    assert ledger.get("payment-not-applied-1").status == "succeeded"
    assert ledger.get("payment-not-applied-1").attempt_count == 2
    assert len(calls) == 2
    ledger.close()



@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("principal_id", None, "provider_principal_required"),
        ("capability", "", "provider_capability_required"),
        ("logical_target", "", "provider_logical_target_required"),
        ("authorize_capability", "", "provider_authorize_capability_required"),
        ("operation_id", 7, "invalid_provider_operation_id"),
        ("operation_id", "\ud800", "invalid_provider_operation_id"),
        ("operation_id", "x" * 129, "invalid_provider_operation_id"),
    ],
)
def test_gateway_rejects_malformed_dispatch_identity_before_provider_call(
    field, value, reason,
):
    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("untrusted_string_method_called")

    calls = []
    gateway = _trusted_gateway()
    gateway.register(Provider("primary", frozenset({"chat"}), lambda p: calls.append(p)))
    values = {
        "capability": "chat",
        "payload": {},
        "principal_id": "principal",
        "logical_target": "provider:chat",
        "authorize_capability": "provider_execute",
        "authorize": lambda *_: True,
        "operation_id": "operation-1",
    }
    values[field] = value
    with pytest.raises((ValueError, PermissionError), match=reason):
        gateway.execute(**values)
    assert calls == []


def test_gateway_rejects_hostile_principal_without_invoking_string_methods():
    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("untrusted_string_method_called")

    calls = []
    gateway = _trusted_gateway()
    gateway.register(Provider("primary", frozenset({"chat"}), lambda p: calls.append(p)))
    with pytest.raises(PermissionError, match="provider_principal_required"):
        gateway.execute(
            "chat", {}, principal_id=HostileString("principal"),
            logical_target="provider:chat", authorize_capability="provider_execute",
            authorize=lambda *_: True,
        )
    assert calls == []


def test_gateway_rejects_derived_ledger_authority():
    class ExtendedLedger(ProviderOperationLedger):
        pass

    with pytest.raises(TypeError, match="invalid_provider_operation_ledger"):
        ProviderExecutionGateway(operation_ledger=ExtendedLedger.__new__(ExtendedLedger))

def test_gateway_rechecks_authorization_after_dispatch_reservation(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "gateway-revoked-before-call.sqlite"))
    calls = []
    # preflight allowed -> pre-dispatch allowed -> revoked after reservation
    decisions = iter((True, True, False))
    gateway = _trusted_gateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"payment"}), lambda payload: calls.append(payload), effect_class="non_idempotent"))
    with pytest.raises(PermissionError, match="execution_not_authorized"):
        gateway.execute(
            "payment", {"amount": 10}, principal_id="principal",
            logical_target="merchant:1", authorize_capability="payment_execute",
            authorize=lambda *_: next(decisions), operation_id="revoked-before-provider-1",
        )
    record = ledger.get("revoked-before-provider-1")
    assert record.status == "not_applied"
    assert record.attempt_count == 1
    assert record.provider == "primary"
    assert calls == []
    ledger.close()


def test_gateway_strict_mode_denies_unknown_effect_before_dispatch():
    calls = []
    gateway = _trusted_gateway()
    gateway.register(Provider("legacy", frozenset({"custom"}), lambda payload: calls.append(payload)))
    with pytest.raises(PermissionError, match="provider_effect_class_required"):
        gateway.execute(
            "custom", {}, principal_id="principal", logical_target="provider:custom",
            authorize_capability="provider_execute", authorize=lambda *_: True,
        )
    assert calls == []


def test_gateway_pure_provider_does_not_require_or_write_side_effect_ledger(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "pure-provider.sqlite"))
    calls = []
    gateway = _trusted_gateway(operation_ledger=ledger)
    gateway.register(Provider("reader", frozenset({"lookup"}), lambda p: calls.append(p) or {"value": 1}, effect_class="pure"))
    result = gateway.execute(
        "lookup", {"key": "x"}, principal_id="principal", logical_target="cache:x",
        authorize_capability="provider_read", authorize=lambda *_: True,
    )
    assert result.output == {"value": 1}
    assert calls == [{"payload": {"key": "x"}}]
    assert ledger.get("unused-pure-operation") is None
    ledger.close()


def test_gateway_effectful_provider_requires_ledger_and_stable_operation_id():
    calls = []
    gateway = _trusted_gateway()
    gateway.register(Provider("writer", frozenset({"write"}), lambda p: calls.append(p), effect_class="idempotent"))
    with pytest.raises(PermissionError, match="provider_operation_ledger_required"):
        gateway.execute(
            "write", {}, principal_id="principal", logical_target="resource:1",
            authorize_capability="provider_write", authorize=lambda *_: True,
        )
    assert calls == []


def test_gateway_rejects_malformed_provider_effect_contract():
    with pytest.raises(ValueError, match="provider_contract_invalid"):
        from core.provider_router import ProviderRouter
        router = ProviderRouter()
        router.register(Provider("bad", frozenset({"write"}), lambda p: p, effect_class="maybe"))



def test_gateway_failover_rejects_provider_with_mismatched_effect_contract(tmp_path):
    from core.provider_resilience import ProviderExecutionFailure

    ledger = ProviderOperationLedger(str(tmp_path / "gateway-contract-mismatch.sqlite"))
    calls = []

    def primary(_payload):
        raise ProviderExecutionFailure("rejected before dispatch", effect_status="not_applied")

    gateway = _trusted_gateway(operation_ledger=ledger)
    gateway.register(
        Provider(
            "primary", frozenset({"payment"}), primary,
            effect_class="non_idempotent", contract_version="2026-12",
        )
    )
    gateway.register(
        Provider(
            "secondary", frozenset({"payment"}),
            lambda payload: calls.append(payload) or {"charged": True},
            effect_class="unknown", contract_version="2026-12",
        )
    )

    with pytest.raises(RuntimeError, match="provider_failover_contract_mismatch"):
        gateway.execute(
            "payment", {"amount": 10}, principal_id="principal",
            logical_target="merchant:1", authorize_capability="payment_execute",
            authorize=lambda *_: True, operation_id="contract-mismatch-1",
        )

    record = ledger.get("contract-mismatch-1")
    assert record.status == "not_applied"
    assert record.provider == "primary"
    assert record.attempt_count == 1
    assert calls == []
    ledger.close()


def test_gateway_retries_prepared_operation_after_authorization_is_restored(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "gateway-auth-retry.sqlite"))
    calls = []
    gateway = _trusted_gateway(operation_ledger=ledger)
    gateway.register(
        Provider(
            "primary", frozenset({"write"}),
            lambda payload: calls.append(payload) or {"written": True},
            effect_class="non_idempotent",
        )
    )

    def denied(*_):
        return False

    with pytest.raises(PermissionError, match="execution_not_authorized"):
        gateway.execute(
            "write", {"value": 1}, principal_id="principal",
            logical_target="resource:1", authorize_capability="provider_write",
            authorize=denied, operation_id="stable-auth-retry-1",
        )

    # A denied preflight leaves no operation; the same stable ID can be
    # safely prepared when authorization is later granted.
    assert ledger.get("stable-auth-retry-1") is None
    assert calls == []

    result = gateway.execute(
        "write", {"value": 1}, principal_id="principal",
        logical_target="resource:1", authorize_capability="provider_write",
        authorize=lambda *_: True, operation_id="stable-auth-retry-1",
    )

    completed = ledger.get("stable-auth-retry-1")
    assert result.operation_id == "stable-auth-retry-1"
    assert result.output == {"written": True}
    assert completed.status == "succeeded"
    assert completed.attempt_count == 1
    assert completed.provider == "primary"
    assert len(calls) == 1
    ledger.close()


@pytest.mark.parametrize(
    "secondary_effect_class,secondary_contract_version",
    [("unknown", "contract-v1"), ("non_idempotent", "contract-v2")],
)
def test_tool_executor_pins_provider_effect_and_version_across_failover(
    tmp_path, secondary_effect_class, secondary_contract_version,
):
    from core.actions import ActionGate, AuthorizationAuthority
    from core.contracts import ActionSpec
    from core.identity import AgentIdentityAuthority, IdentityRegistry
    from core.limits import RuntimeLimits
    from core.policy import PolicyEngine
    from core.provider_resilience import ProviderExecutionFailure, ResilientProviderExecutor
    from core.provider_router import ProviderRouter
    from core.tools import ToolExecutor, provider_operation_id
    from core.security import SecurityBoundary
    from core.verification import VerificationEngine

    ledger = ProviderOperationLedger(str(tmp_path / "tool-contract.sqlite"))
    router = ProviderRouter()
    secondary_calls = []

    def primary(_payload):
        raise ProviderExecutionFailure(
            "explicitly not applied", effect_status="not_applied",
        )

    router.register(Provider(
        "primary", frozenset({"payments"}), primary,
        effect_class="non_idempotent", contract_version="contract-v1",
    ))
    router.register(Provider(
        "secondary", frozenset({"payments"}),
        lambda payload: secondary_calls.append(payload) or {"charged": True},
        effect_class=secondary_effect_class,
        contract_version=secondary_contract_version,
    ))
    provider_executor = ResilientProviderExecutor(
        router, max_attempts=2, operation_ledger=ledger,
    )
    verifier = VerificationEngine()
    policy = PolicyEngine()
    registry = IdentityRegistry()
    principal, _ = AgentIdentityAuthority.generate("principal-1")
    registry.register(principal)
    authorization = AuthorizationAuthority(
        b"p" * 32, identity_registry=registry,
    )
    tool = ToolExecutor(
        ActionGate(
            policy, SecurityBoundary(policy, verifier), RuntimeLimits(),
            authorization=authorization,
        ),
        verifier,
        provider_executor=provider_executor,
        require_explicit_effect_class=True,
    )
    tool.capabilities.register(
        "payments", lambda *_: {"legacy_handler_must_not_run": True},
        effect_class="non_idempotent",
    )
    action = ActionSpec(
        "action-1", "payments", target="merchant:1",
        requires_authorization=True, execution_id="execution-1",
    )
    grant = authorization.issue(action, "execution-1", principal=principal)

    output, verification = tool.execute(
        action, execution_id="execution-1", principal=principal, grant=grant,
    )

    operation_id = provider_operation_id("execution-1", "action-1")
    record = ledger.get(operation_id)
    assert output is None
    assert not verification.valid
    assert record.status == "not_applied"
    assert record.provider == "primary"
    assert record.attempt_count == 1
    assert secondary_calls == []
    ledger.close()


def test_jarvis_tool_ledger_identity_is_stable_across_bridge_nonces(tmp_path):
    from core.actions import ActionGate, AuthorizationAuthority
    from core.contracts import ActionSpec
    from core.identity import AgentIdentityAuthority, IdentityRegistry
    from core.limits import RuntimeLimits
    from core.policy import PolicyEngine
    from core.provider_resilience import ResilientProviderExecutor
    from core.provider_router import ProviderRouter
    from core.security import SecurityBoundary
    from core.tools import ToolExecutor, jarvis_provider_operation_id
    from core.verification import VerificationEngine

    ledger = ProviderOperationLedger(str(tmp_path / "jarvis-stable-operation.sqlite"))
    router = ProviderRouter()
    calls = []
    router.register(Provider(
        "payment-provider", frozenset({"payments"}),
        lambda payload: calls.append(payload) or {"receipt": "accepted"},
        effect_class="non_idempotent", contract_version="contract-v1",
    ))
    provider_executor = ResilientProviderExecutor(
        router, operation_ledger=ledger,
    )
    verifier = VerificationEngine()
    policy = PolicyEngine()
    registry = IdentityRegistry()
    principal, _ = AgentIdentityAuthority.generate("jarvis-principal")
    registry.register(principal)
    authorization = AuthorizationAuthority(
        b"j" * 32, identity_registry=registry,
    )
    tool = ToolExecutor(
        ActionGate(
            policy, SecurityBoundary(policy, verifier), RuntimeLimits(),
            authorization=authorization,
        ),
        verifier,
        provider_executor=provider_executor,
        require_explicit_effect_class=True,
    )
    tool.capabilities.register(
        "payments", lambda *_: {"legacy_handler_must_not_run": True},
        effect_class="non_idempotent",
    )
    operation_id = jarvis_provider_operation_id("execution-1", "step-1")
    parameters = {
        "__jarvis_capability": "payments",
        "__jarvis_step_id": "step-1",
        "__jarvis_operation_id": operation_id,
        "amount": 125,
    }

    first_action = ActionSpec(
        "execution-1:step-1:nonce-a", "jarvis_capability",
        target="merchant:42", parameters=parameters,
        requires_authorization=True, execution_id="execution-1",
    )
    first_grant = authorization.issue(
        first_action, "execution-1", principal=principal,
    )
    first, first_check = tool.execute(
        first_action, execution_id="execution-1",
        principal=principal, grant=first_grant,
    )
    second_action = ActionSpec(
        "execution-1:step-1:nonce-b", "jarvis_capability",
        target="merchant:42", parameters=parameters,
        requires_authorization=True, execution_id="execution-1",
    )
    second_grant = authorization.issue(
        second_action, "execution-1", principal=principal,
    )
    second, second_check = tool.execute(
        second_action, execution_id="execution-1",
        principal=principal, grant=second_grant,
    )

    record = ledger.get(operation_id)
    assert first == {"receipt": "accepted"}
    assert first_check.valid is True
    assert second is None
    assert second_check.valid is False
    assert record.status == "succeeded"
    assert record.attempt_count == 1
    assert len(calls) == 1
    ledger.close()


def test_gateway_recovery_transition_during_effectful_provider_call_is_indeterminate(tmp_path):
    recovery = RecoveryController()
    ledger = ProviderOperationLedger(str(tmp_path / "gateway-recovery-fence.sqlite"))
    calls = []

    def provider(payload):
        calls.append(payload)
        recovery.incident()
        return {"charged": True}

    gateway = _trusted_gateway(
        operation_ledger=ledger, recovery_controller=recovery,
    )
    gateway.register(Provider(
        "primary", frozenset({"payment"}), provider,
        effect_class="non_idempotent",
    ))

    with pytest.raises(ProviderOutcomeIndeterminate):
        gateway.execute(
            "payment", {"amount": 55}, principal_id="principal",
            logical_target="merchant:recovery-fence",
            authorize_capability="payment_execute", authorize=lambda *_: True,
            operation_id="payment-recovery-fence-1",
        )

    record = ledger.get("payment-recovery-fence-1")
    assert record.status == "indeterminate"
    assert record.provider == "primary"
    assert record.attempt_count == 1
    assert len(calls) == 1
    assert recovery.snapshot()[0] is RecoveryState.INCIDENT
    ledger.close()
    recovery.close()


def test_gateway_pure_provider_is_denied_during_recovery_incident():
    recovery = RecoveryController()
    recovery.incident()
    calls = []
    gateway = _trusted_gateway(recovery_controller=recovery)
    gateway.register(Provider(
        "reader", frozenset({"lookup"}),
        lambda payload: calls.append(payload) or {"value": 1},
        effect_class="pure",
    ))

    with pytest.raises(PermissionError, match="recovery_state_denies_execution"):
        gateway.execute(
            "lookup", {"key": "x"}, principal_id="principal",
            logical_target="cache:x", authorize_capability="provider_read",
            authorize=lambda *_: True,
        )

    assert calls == []
    recovery.close()


def test_gateway_rejects_invalid_recovery_controller():
    with pytest.raises(TypeError, match="invalid_recovery_controller"):
        ProviderExecutionGateway(recovery_controller=object())



def test_gateway_pure_provider_rejects_truthy_non_boolean_authorization():
    calls = []
    gateway = _trusted_gateway()
    gateway.register(Provider(
        "reader", frozenset({"lookup"}),
        lambda payload: calls.append(payload) or {"value": "should-not-run"},
        effect_class="pure",
    ))

    with pytest.raises(PermissionError, match="execution_not_authorized"):
        gateway.execute(
            "lookup", {"key": "x"}, principal_id="principal",
            logical_target="cache:x", authorize_capability="provider_read",
            authorize=lambda *_: 1,
        )

    assert calls == []



def test_tool_executor_linearizes_identity_revocation_through_provider_dispatch(tmp_path):
    import threading

    from core.actions import ActionGate, AuthorizationAuthority
    from core.contracts import ActionSpec
    from core.identity import AgentIdentityAuthority, IdentityRegistry
    from core.limits import RuntimeLimits
    from core.policy import PolicyEngine
    from core.provider_resilience import ResilientProviderExecutor
    from core.provider_router import ProviderRouter
    from core.security import SecurityBoundary
    from core.tools import ToolExecutor
    from core.verification import VerificationEngine

    registry = IdentityRegistry()
    principal, _ = AgentIdentityAuthority.generate("provider-dispatch-principal")
    registry.register(principal)
    authorization = AuthorizationAuthority(
        b"a" * 32, identity_registry=registry,
    )
    policy = PolicyEngine()
    verifier = VerificationEngine()
    gate = ActionGate(
        policy, SecurityBoundary(policy, verifier), RuntimeLimits(),
        authorization=authorization,
    )
    ledger = ProviderOperationLedger(str(tmp_path / "identity-dispatch-lock.sqlite"))
    provider_started = threading.Event()
    release_provider = threading.Event()
    revoked = threading.Event()
    calls = []

    def provider(payload):
        calls.append(payload)
        provider_started.set()
        if not release_provider.wait(timeout=5):
            raise TimeoutError("test_provider_release_timeout")
        return {"applied": True}

    router = ProviderRouter()
    router.register(Provider(
        "primary", frozenset({"payments"}), provider,
        effect_class="non_idempotent", contract_version="v1",
    ))
    provider_executor = ResilientProviderExecutor(
        router, operation_ledger=ledger,
    )
    tool = ToolExecutor(
        gate, verifier, provider_executor=provider_executor,
        require_explicit_effect_class=True,
    )
    tool.capabilities.register(
        "payments", lambda *_: {"legacy_handler_must_not_run": True},
        effect_class="non_idempotent",
    )
    action = ActionSpec(
        "payment-action-1", "payments", target="merchant:1",
        requires_authorization=True, execution_id="payment-execution-1",
    )
    grant = authorization.issue(
        action, "payment-execution-1", principal=principal,
    )
    execution_result = []

    def execute():
        execution_result.append(tool.execute(
            action, execution_id="payment-execution-1",
            grant=grant, principal=principal,
        ))

    def revoke():
        registry.revoke(principal.agent_id)
        revoked.set()

    worker = threading.Thread(target=execute)
    revoker = threading.Thread(target=revoke)
    worker.start()
    try:
        assert provider_started.wait(timeout=5)
        revoker.start()
        # The authorization/identity locks remain held across the admitted
        # provider call, so revocation cannot linearize in the dispatch window.
        assert not revoked.wait(timeout=0.1)
    finally:
        release_provider.set()
        worker.join(timeout=5)
        if revoker.ident is not None:
            revoker.join(timeout=5)

    assert not worker.is_alive()
    assert not revoker.is_alive()
    assert revoked.is_set()
    assert len(calls) == 1
    from core.tools import provider_operation_id
    operation_id = provider_operation_id("payment-execution-1", "payment-action-1")
    assert ledger.get(operation_id).status == "succeeded"
    assert len(execution_result) == 1
    output, verification = execution_result[0]
    assert output == {"applied": True}
    assert verification.valid is True
    assert registry.is_trusted(principal) is False

    with pytest.raises(ValueError, match="untrusted_authorization_principal"):
        authorization.issue(
            ActionSpec(
                "payment-action-2", "payments", target="merchant:1",
                requires_authorization=True, execution_id="payment-execution-2",
            ),
            "payment-execution-2", principal=principal,
        )
    ledger.close()
    registry.close()



def test_tool_executor_denies_effectful_provider_without_trusted_one_shot_grant(tmp_path):
    from core.actions import ActionGate, AuthorizationAuthority
    from core.contracts import ActionSpec
    from core.identity import AgentIdentityAuthority, IdentityRegistry
    from core.limits import RuntimeLimits
    from core.policy import PolicyEngine
    from core.provider_resilience import ResilientProviderExecutor
    from core.provider_router import ProviderRouter
    from core.security import SecurityBoundary
    from core.tools import ToolExecutor, provider_operation_id
    from core.verification import VerificationEngine

    ledger = ProviderOperationLedger(str(tmp_path / "provider-auth-required.sqlite"))
    calls = []
    router = ProviderRouter()
    router.register(Provider(
        "writer", frozenset({"payments"}),
        lambda payload: calls.append(payload) or {"applied": True},
        effect_class="non_idempotent", contract_version="v1",
    ))
    verifier = VerificationEngine()
    policy = PolicyEngine()
    registry = IdentityRegistry()
    principal, _ = AgentIdentityAuthority.generate("untrusted-dispatch-attempt")
    registry.register(principal)
    authority = AuthorizationAuthority(
        b"t" * 32, identity_registry=registry,
    )
    tool = ToolExecutor(
        ActionGate(
            policy, SecurityBoundary(policy, verifier), RuntimeLimits(),
            authorization=authority,
        ),
        verifier,
        provider_executor=ResilientProviderExecutor(
            router, operation_ledger=ledger,
        ),
        require_explicit_effect_class=True,
    )
    tool.capabilities.register(
        "payments", lambda *_: {"legacy_handler_must_not_run": True},
        effect_class="non_idempotent",
    )

    output, check = tool.execute(
        ActionSpec(
            "unauthorized-payment", "payments", target="merchant:1",
            execution_id="unauthorized-execution",
        ),
        execution_id="unauthorized-execution", principal=principal,
    )

    assert output is None
    assert check.valid is False
    assert check.reason == "trusted_provider_action_authorization_required"
    assert calls == []
    operation_id = provider_operation_id(
        "unauthorized-execution", "unauthorized-payment",
    )
    assert ledger.get(operation_id) is None
    ledger.close()
    registry.close()
