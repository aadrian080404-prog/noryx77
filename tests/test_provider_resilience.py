import hashlib
from dataclasses import replace

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.provider_router import Provider
from core.recovery import RecoveryController
from core.provider_operation_ledger import ProviderOperationLedger
from core.provider_receipt import (
    ProviderEffectReceipt,
    ProviderReceiptKey,
    ProviderReceiptTrustStore,
)
from core.canonical_digest import canonical_json_bytes
from core.provider_resilience import (
    ProviderExecutionFailure,
    ProviderOutcomeIndeterminate,
    ProviderReceiptExecutionResult,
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



def _strict_provider_receipt_setup(provider_names, *, now=1_800_000_000):
    private_keys = {}
    pinned = []
    for provider_name in provider_names:
        private = Ed25519PrivateKey.generate()
        public = private.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        private_keys[provider_name] = private
        pinned.append(ProviderReceiptKey(provider_name, "signing-key", 1, public))
    trust = ProviderReceiptTrustStore(tuple(pinned), clock=lambda: now)
    context = ("execution-provider-test", 5)

    def signed_result(provider_name, operation_id, request_digest, output, *, outcome="applied", wrong_digest=False):
        result_digest = hashlib.sha256(canonical_json_bytes(output)).hexdigest()
        if wrong_digest:
            result_digest = hashlib.sha256(b"substituted-result").hexdigest()
        unsigned = ProviderEffectReceipt(
            provider_name, "signing-key", 1, operation_id, request_digest,
            result_digest, context[0], context[1], outcome,
            now - 2, now + 60, b"\x00" * 64,
        )
        return replace(
            unsigned,
            signature=private_keys[provider_name].sign(unsigned.statement()),
        )

    return trust, context, signed_result


def test_strict_provider_executor_requires_and_commits_signed_effect_receipt(tmp_path):
    trust, context, signed_result = _strict_provider_receipt_setup(("primary",))
    ledger = ProviderOperationLedger(
        str(tmp_path / "strict-executor-success.sqlite"),
        provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: context,
        require_provider_receipts=True,
    )
    output = {"charged": True, "reference": "txn-55"}

    def handler(parameters):
        operation = ledger.get(parameters["operation_id"])
        receipt = signed_result(
            "primary", operation.operation_id, operation.request_digest, output,
        )
        return ProviderReceiptExecutionResult(output, receipt)

    executor = ResilientProviderExecutor(operation_ledger=ledger)
    executor.register(
        Provider("primary", frozenset({"payment"}), handler, supports_idempotency_key=True)
    )
    result = executor.execute(
        "payment", {"amount": 100}, principal_id="principal",
        logical_target="merchant:55", authorize=lambda *_: True,
        operation_id="strict-executor-op",
    )
    assert result.output == output
    assert result.provider == "primary"
    assert ledger.get("strict-executor-op").status == "succeeded"
    assert ledger.get_provider_receipt_envelope("strict-executor-op")["outcome"] == "applied"
    ledger.close()


def test_strict_provider_executor_uses_signed_no_effect_receipt_for_failover(tmp_path):
    trust, context, signed_result = _strict_provider_receipt_setup(("primary", "secondary"))
    ledger = ProviderOperationLedger(
        str(tmp_path / "strict-executor-failover.sqlite"),
        provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: context,
        require_provider_receipts=True,
    )
    calls = []

    def make_handler(provider_name, outcome):
        def handler(parameters):
            calls.append(provider_name)
            operation = ledger.get(parameters["operation_id"])
            output = {"provider": provider_name}
            receipt = signed_result(
                provider_name, operation.operation_id, operation.request_digest,
                output, outcome=outcome,
            )
            return ProviderReceiptExecutionResult(output, receipt)
        return handler

    executor = ResilientProviderExecutor(operation_ledger=ledger, max_attempts=2)
    executor.register(
        Provider("primary", frozenset({"payment"}), make_handler("primary", "not_applied"),
                 supports_idempotency_key=True)
    )
    executor.register(
        Provider("secondary", frozenset({"payment"}), make_handler("secondary", "applied"),
                 supports_idempotency_key=True)
    )
    result = executor.execute(
        "payment", {"amount": 50}, principal_id="principal",
        logical_target="merchant:50", authorize=lambda *_: True,
        operation_id="strict-executor-failover-op",
    )
    assert calls == ["primary", "secondary"]
    assert result.provider == "secondary"
    assert result.output == {"provider": "secondary"}
    assert [attempt.error for attempt in result.attempts] == ["SignedNoEffectReceipt", None]
    assert ledger.get("strict-executor-failover-op").status == "succeeded"
    assert ledger.get_provider_receipt_envelope(
        "strict-executor-failover-op", attempt_count=1,
    )["outcome"] == "not_applied"
    assert ledger.get_provider_receipt_envelope(
        "strict-executor-failover-op", attempt_count=2,
    )["outcome"] == "applied"
    ledger.close()


def test_strict_provider_executor_fences_unreceipted_success_as_indeterminate(tmp_path):
    trust, context, _signed_result = _strict_provider_receipt_setup(("primary", "secondary"))
    ledger = ProviderOperationLedger(
        str(tmp_path / "strict-executor-missing-receipt.sqlite"),
        provider_receipt_trust_store=trust,
        provider_execution_context=lambda _operation_id: context,
        require_provider_receipts=True,
    )
    secondary_calls = []
    executor = ResilientProviderExecutor(operation_ledger=ledger, max_attempts=2)
    executor.register(
        Provider("primary", frozenset({"payment"}), lambda _p: {"charged": True})
    )
    executor.register(
        Provider("secondary", frozenset({"payment"}), lambda p: secondary_calls.append(p))
    )
    with pytest.raises(ProviderOutcomeIndeterminate) as raised:
        executor.execute(
            "payment", {"amount": 9}, principal_id="principal",
            logical_target="merchant:9", authorize=lambda *_: True,
            operation_id="strict-missing-receipt-op",
        )
    assert raised.value.effect_status == "unknown"
    assert ledger.get("strict-missing-receipt-op").status == "indeterminate"
    assert secondary_calls == []
    ledger.close()


def test_provider_dispatch_is_denied_when_recovery_is_already_active():
    recovery = RecoveryController()
    recovery.incident()
    calls = []
    executor = ResilientProviderExecutor(recovery_controller=recovery)
    executor.register(Provider("primary", frozenset({"chat"}), lambda payload: calls.append(payload)))
    with pytest.raises(PermissionError, match="recovery_state_denies_execution"):
        executor.execute(
            "chat", {"message": "blocked"}, principal_id="principal",
            logical_target="provider:chat", authorize=lambda *_: True,
            operation_id="recovery-blocked-op",
        )
    assert calls == []
    recovery.close()


def test_recovery_transition_during_provider_call_marks_effect_indeterminate(tmp_path):
    recovery = RecoveryController()
    ledger = ProviderOperationLedger(str(tmp_path / "recovery-provider-fence.sqlite"))

    def provider_handler(_payload):
        recovery.incident()
        return {"result": "provider may have applied"}

    executor = ResilientProviderExecutor(
        operation_ledger=ledger, recovery_controller=recovery,
    )
    executor.register(Provider("primary", frozenset({"payment"}), provider_handler))
    executor.register(Provider(
        "secondary", frozenset({"payment"}),
        lambda _payload: pytest.fail("recovery_transition_must_block_failover"),
    ))

    with pytest.raises(ProviderOutcomeIndeterminate) as raised:
        executor.execute(
            "payment", {"amount": 25}, principal_id="principal",
            logical_target="merchant:25", authorize=lambda *_: True,
            operation_id="recovery-provider-race",
        )

    assert raised.value.effect_status == "unknown"
    assert ledger.get("recovery-provider-race").status == "indeterminate"
    assert ledger.get("recovery-provider-race").attempt_count == 1
    ledger.close()
    recovery.close()


@pytest.mark.parametrize("authorization_result", [1, "true", object(), None])
def test_execution_fabric_rejects_non_boolean_authorization_results(authorization_result):
    from core.execution_fabric import ExecutionFabric, Observation, ProposedAction

    calls = []

    class Adapter:
        environment = "test-provider"

        def observe(self):
            return Observation(self.environment, "observation-1", {})

        def execute(self, action):
            calls.append(action)
            return "executed"

    fabric = ExecutionFabric(authorize=lambda _action: authorization_result)
    fabric.register(Adapter())
    action = ProposedAction(
        environment="test-provider", action_id="action-1",
        action_type="invoke", target="target-1", parameters={},
    )

    with pytest.raises(PermissionError, match="execution_not_authorized"):
        fabric.execute(action)
    assert calls == []


def test_execution_fabric_accepts_only_explicit_true_authorization():
    from core.execution_fabric import ExecutionFabric, Observation, ProposedAction

    calls = []

    class Adapter:
        environment = "test-provider"

        def observe(self):
            return Observation(self.environment, "observation-1", {})

        def execute(self, action):
            calls.append(action)
            return "executed"

    fabric = ExecutionFabric(authorize=lambda _action: True)
    fabric.register(Adapter())
    action = ProposedAction(
        environment="test-provider", action_id="action-2",
        action_type="invoke", target="target-1", parameters={},
    )

    assert fabric.execute(action) == "executed"
    assert calls == [action]


def test_pre_dispatch_authorization_revocation_closes_prepared_ledger_and_allows_safe_retry(tmp_path):
    calls = []
    ledger = ProviderOperationLedger(str(tmp_path / "provider-ledger.sqlite"))
    executor = ResilientProviderExecutor(operation_ledger=ledger)
    executor.register(
        Provider("primary", frozenset({"payment"}), lambda payload: calls.append(payload) or {"ok": True})
    )
    decisions = iter((True, False))

    with pytest.raises(PermissionError, match="execution_not_authorized"):
        executor.execute(
            "payment", {"amount": 10}, principal_id="principal",
            logical_target="merchant:1", authorize=lambda *_: next(decisions),
            operation_id="payment-pre-dispatch-denial",
        )

    denied = ledger.get("payment-pre-dispatch-denial")
    assert denied.status == "not_dispatched"
    assert denied.attempt_count == 0
    assert denied.provider == ""
    assert calls == []

    result = executor.execute(
        "payment", {"amount": 10}, principal_id="principal",
        logical_target="merchant:1", authorize=lambda *_: True,
        operation_id="payment-pre-dispatch-denial",
    )
    assert result.output == {"ok": True}
    assert ledger.get("payment-pre-dispatch-denial").status == "succeeded"
    assert ledger.get("payment-pre-dispatch-denial").attempt_count == 1
    assert calls == [{"payload": {"amount": 10}}]
    ledger.close()


def test_recovery_denial_after_dispatch_reservation_records_proven_non_dispatch(tmp_path):
    recovery = RecoveryController()
    ledger = ProviderOperationLedger(str(tmp_path / "recovery-pre-call-denial.sqlite"))
    calls = []
    decisions = 0

    def authorize(*_):
        nonlocal decisions
        decisions += 1
        if decisions == 2:
            recovery.incident()
        return True

    executor = ResilientProviderExecutor(
        operation_ledger=ledger, recovery_controller=recovery,
    )
    executor.register(
        Provider("primary", frozenset({"payment"}), lambda payload: calls.append(payload))
    )

    with pytest.raises(PermissionError, match="recovery_state_denies_execution"):
        executor.execute(
            "payment", {"amount": 25}, principal_id="principal",
            logical_target="merchant:25", authorize=authorize,
            operation_id="recovery-pre-call-denial",
        )

    record = ledger.get("recovery-pre-call-denial")
    assert record.status == "not_applied"
    assert record.attempt_count == 1
    assert record.provider == "primary"
    assert calls == []
    ledger.close()
    recovery.close()


def test_recovery_denial_after_ledger_prepare_closes_operation_without_dispatch(tmp_path):
    recovery = RecoveryController()
    ledger = ProviderOperationLedger(str(tmp_path / "recovery-pre-admission-denial.sqlite"))
    original_prepare = ledger.prepare
    calls = []

    def prepare_then_enter_incident(*args, **kwargs):
        record = original_prepare(*args, **kwargs)
        recovery.incident()
        return record

    ledger.prepare = prepare_then_enter_incident
    executor = ResilientProviderExecutor(
        operation_ledger=ledger, recovery_controller=recovery,
    )
    executor.register(
        Provider("primary", frozenset({"payment"}), lambda payload: calls.append(payload))
    )

    with pytest.raises(PermissionError, match="recovery_state_denies_execution"):
        executor.execute(
            "payment", {"amount": 25}, principal_id="principal",
            logical_target="merchant:25", authorize=lambda *_: True,
            operation_id="recovery-pre-admission-denial",
        )

    record = ledger.get("recovery-pre-admission-denial")
    assert record.status == "not_dispatched"
    assert record.attempt_count == 0
    assert record.provider == ""
    assert calls == []
    ledger.close()
    recovery.close()
