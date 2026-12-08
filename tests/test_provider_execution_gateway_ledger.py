import pytest

from core.provider_execution import ProviderExecutionGateway
from core.provider_operation_ledger import ProviderOperationLedger
from core.provider_resilience import ProviderOutcomeIndeterminate
from core.provider_router import Provider


def test_gateway_uses_durable_ledger_and_stable_operation_id(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "gateway.sqlite"))
    calls = []
    gateway = ProviderExecutionGateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"chat"}), lambda p: calls.append(p) or {"ok": True}))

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
    gateway = ProviderExecutionGateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"chat"}), lambda p: calls.append(p)))
    with pytest.raises(PermissionError, match="execution_not_authorized"):
        gateway.execute(
            "chat", {"message": "hello"}, principal_id="principal",
            logical_target="provider:chat", authorize_capability="provider_execute",
            authorize=lambda *_: False, operation_id="gateway-denied-1",
        )
    record = ledger.get("gateway-denied-1")
    assert record.status == "prepared"
    assert record.attempt_count == 0
    assert calls == []
    ledger.close()


def test_gateway_ledger_marks_lost_provider_response_indeterminate(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "gateway-unknown.sqlite"))
    calls = []
    def provider(payload):
        calls.append(payload)
        raise TimeoutError("response lost")
    gateway = ProviderExecutionGateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"payment"}), provider))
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


def test_reconciled_applied_operation_remains_fenced_against_replay(tmp_path):
    ledger = ProviderOperationLedger(
        str(tmp_path / "gateway-reconciled-applied.sqlite"),
        authorize_reconciler=lambda actor, operation_id: actor == "independent-reviewer",
    )
    calls = []

    def provider(payload):
        calls.append(payload)
        raise TimeoutError("response lost after dispatch")

    gateway = ProviderExecutionGateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"payment"}), provider))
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

    gateway = ProviderExecutionGateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"payment"}), provider))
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
    ],
)
def test_gateway_rejects_malformed_dispatch_identity_before_provider_call(
    field, value, reason,
):
    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("untrusted_string_method_called")

    calls = []
    gateway = ProviderExecutionGateway()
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
    gateway = ProviderExecutionGateway()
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
    decisions = iter((True, False))
    gateway = ProviderExecutionGateway(operation_ledger=ledger)
    gateway.register(Provider("primary", frozenset({"payment"}), lambda payload: calls.append(payload)))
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
