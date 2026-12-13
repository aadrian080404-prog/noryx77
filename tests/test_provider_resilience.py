import pytest

from core.provider_router import Provider
from core.provider_operation_ledger import ProviderOperationLedger
from core.provider_resilience import (
    ProviderExecutionFailure,
    ProviderOutcomeIndeterminate,
    ResilientProviderExecutor,
)


def test_provider_failover_requires_proof_that_first_attempt_was_not_applied():
    calls = []
    executor = ResilientProviderExecutor(max_attempts=2)
    executor.register(
        Provider(
            "primary",
            frozenset({"chat"}),
            lambda p: (_ for _ in ()).throw(
                ProviderExecutionFailure("connection refused before dispatch", effect_status="not_applied")
            ),
        )
    )
    executor.register(
        Provider("secondary", frozenset({"chat"}), lambda p: calls.append(p) or {"ok": True}, supports_idempotency_key=True)
    )

    result = executor.execute(
        "chat",
        {"message": "x"},
        principal_id="user",
        logical_target="provider:chat",
        authorize=lambda p, c, t: True,
        operation_id="logical-op-1",
    )

    assert result.provider == "secondary"
    assert result.output == {"ok": True}
    assert result.operation_id == "logical-op-1"
    assert [a.provider for a in result.attempts] == ["primary", "secondary"]
    assert calls == [{"payload": {"message": "x"}, "operation_id": "logical-op-1"}]


def test_generic_provider_exception_is_indeterminate_and_never_fails_over():
    calls = []
    executor = ResilientProviderExecutor(max_attempts=2)
    executor.register(
        Provider("primary", frozenset({"payment"}), lambda p: (_ for _ in ()).throw(TimeoutError("response lost")))
    )
    executor.register(
        Provider("secondary", frozenset({"payment"}), lambda p: calls.append(p) or {"charged": True})
    )

    with pytest.raises(ProviderOutcomeIndeterminate) as raised:
        executor.execute(
            "payment",
            {"amount": 100},
            principal_id="user",
            logical_target="payment:merchant",
            authorize=lambda p, c, t: True,
            operation_id="payment-op-7",
        )

    assert raised.value.provider == "primary"
    assert raised.value.operation_id == "payment-op-7"
    assert raised.value.effect_status == "unknown"
    assert calls == []


@pytest.mark.parametrize("effect_status", ["applied", "unknown"])
def test_explicit_applied_or_unknown_effect_requires_reconciliation(effect_status):
    calls = []
    executor = ResilientProviderExecutor(max_attempts=2)
    executor.register(
        Provider(
            "primary",
            frozenset({"payment"}),
            lambda p: (_ for _ in ()).throw(
                ProviderExecutionFailure("provider response lost", effect_status=effect_status)
            ),
        )
    )
    executor.register(
        Provider("secondary", frozenset({"payment"}), lambda p: calls.append(p) or {"charged": True})
    )

    with pytest.raises(ProviderOutcomeIndeterminate) as raised:
        executor.execute(
            "payment",
            {"amount": 100},
            principal_id="user",
            logical_target="payment:merchant",
            authorize=lambda p, c, t: True,
            operation_id="payment-op-8",
        )

    assert raised.value.effect_status == effect_status
    assert calls == []


def test_provider_resilience_is_fail_closed_when_authorization_denied():
    calls = []
    executor = ResilientProviderExecutor(max_attempts=2)
    executor.register(Provider("primary", frozenset({"chat"}), lambda p: calls.append(p)))

    with pytest.raises(PermissionError, match="execution_not_authorized"):
        executor.execute(
            "chat",
            {},
            principal_id="user",
            logical_target="provider:chat",
            authorize=lambda p, c, t: False,
        )

    assert calls == []


def test_provider_resilience_exhaustion_is_bounded_after_confirmed_no_effect():
    executor = ResilientProviderExecutor(max_attempts=2)
    executor.register(
        Provider(
            "only",
            frozenset({"chat"}),
            lambda p: (_ for _ in ()).throw(
                ProviderExecutionFailure("rejected before execution", effect_status="not_applied")
            ),
        )
    )

    with pytest.raises(RuntimeError, match="provider_failover_exhausted"):
        executor.execute(
            "chat",
            {},
            principal_id="user",
            logical_target="provider:chat",
            authorize=lambda p, c, t: True,
        )


def test_operation_id_is_required_to_be_bounded_and_nonempty():
    executor = ResilientProviderExecutor()
    executor.register(Provider("only", frozenset({"chat"}), lambda p: {"ok": True}))

    with pytest.raises(ValueError, match="invalid_provider_operation_id"):
        executor.execute(
            "chat",
            {},
            principal_id="user",
            logical_target="provider:chat",
            authorize=lambda p, c, t: True,
            operation_id=" ",
        )

    with pytest.raises(ValueError, match="invalid_provider_operation_id"):
        executor.execute(
            "chat",
            {},
            principal_id="user",
            logical_target="provider:chat",
            authorize=lambda p, c, t: True,
            operation_id=chr(0xD800),
        )



def test_provider_resilience_rejects_derived_authority_inputs():
    class ExtendedInt(int):
        pass

    class ExtendedString(str):
        pass

    class ExtendedLedger(ProviderOperationLedger):
        pass

    with pytest.raises(ValueError, match="invalid_max_attempts"):
        ResilientProviderExecutor(max_attempts=ExtendedInt(2))
    with pytest.raises(TypeError, match="invalid_provider_operation_ledger"):
        ResilientProviderExecutor(operation_ledger=ExtendedLedger.__new__(ExtendedLedger))

    executor = ResilientProviderExecutor()
    executor.register(Provider("only", frozenset({"chat"}), lambda p: {"ok": True}))
    with pytest.raises(PermissionError, match="provider_principal_required"):
        executor.execute(
            "chat", {}, principal_id=ExtendedString("principal"),
            logical_target="provider:chat", authorize=lambda *_: True,
        )
    with pytest.raises(ValueError, match="invalid_provider_operation_id"):
        executor.execute(
            "chat", {}, principal_id="principal", logical_target="provider:chat",
            authorize=lambda *_: True, operation_id=ExtendedString("stable-op"),
        )


def test_provider_failure_rejects_derived_effect_classification():
    class ExtendedString(str):
        pass

    with pytest.raises(ValueError, match="invalid_provider_effect_status"):
        ProviderExecutionFailure(
            "derived effect classification",
            effect_status=ExtendedString("not_applied"),
        )



def test_initial_provider_authorization_denial_does_not_create_ledger_operation(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "denied-before-prepare.sqlite"))
    executor = ResilientProviderExecutor(operation_ledger=ledger)
    executor.register(Provider("primary", frozenset({"payment"}), lambda payload: pytest.fail("provider_must_not_run")))

    with pytest.raises(PermissionError, match="execution_not_authorized"):
        executor.execute(
            "payment",
            {"amount": 100},
            principal_id="user",
            logical_target="payment:merchant",
            authorize=lambda principal, capability, target: False,
            operation_id="denied-payment-op",
        )

    assert ledger.get("denied-payment-op") is None
    ledger.close()
