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
