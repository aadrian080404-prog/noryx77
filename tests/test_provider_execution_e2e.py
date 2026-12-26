from core.provider_router import Provider
from core.provider_resilience import ProviderAttempt
from jarvis.core.contracts import Plan, PlanStep
from jarvis.core.runtime import JarvisRuntime
from jarvis.runtime_facade import JarvisFacade
from jarvis.agent.front_end import JarvisInteractionFrontEnd
from jarvis.interaction.session import SessionController
from jarvis.perception.audio import ClapDetector


def _wake():
    detector = ClapDetector()
    frontend = JarvisInteractionFrontEnd(SessionController())
    assert detector.register_clap(100, 0.95) is None
    event = detector.register_clap(300, 0.95)
    frontend.on_wake(event, session_id="provider-e2e")
    return frontend


def _plan(request_id: str) -> Plan:
    return Plan(
        request_id=request_id,
        steps=(
            PlanStep(
                step_id="provider-step",
                capability="provider_execute",
                target="provider:chat",
                parameters={
                    "provider_capability": "chat",
                    "payload": {"message": "NORYX7-PROVIDER-E2E"},
                },
            ),
        ),
    )


def test_jarvis_provider_router_to_execution_fabric_to_provider_and_state():
    calls = []

    def external_provider(parameters):
        calls.append(parameters)
        return {"provider_reply": parameters["payload"]["message"]}

    runtime = JarvisRuntime()
    runtime.register_provider(
        Provider(
            name="deterministic-provider",
            capabilities=frozenset({"chat"}),
            handler=external_provider,
            effect_class="pure",
        )
    )
    runtime.grant("user", "provider_execute", "provider:chat")

    request_id = "provider-runtime-001"
    frontend = _wake()
    item = frontend.build_input("usa il provider")
    result = JarvisFacade(runtime=runtime, frontend=frontend).accept_input(
        item,
        _plan(request_id),
    )

    assert result.accepted is True
    assert result.reason == "executed"
    assert result.results[0].success is True
    assert result.results[0].output == {
        "provider": "deterministic-provider",
        "capability": "chat",
        "output": {"provider_reply": "NORYX7-PROVIDER-E2E"},
        "attempts": ({"provider": "deterministic-provider", "attempt": 1, "success": True, "error": None},),
    }
    assert calls == [{"payload": {"message": "NORYX7-PROVIDER-E2E"}}]

    trace = runtime.execution_traces[request_id]
    assert trace.verify() is True
    committed = runtime.state.get(request_id, principal_id="user")
    assert committed is not None
    assert committed.state.status == "committed"


def test_jarvis_provider_path_fails_closed_when_provider_is_unavailable():
    calls = []

    runtime = JarvisRuntime()
    runtime.grant("user", "provider_execute", "provider:chat")

    request_id = "provider-runtime-unavailable-001"
    frontend = _wake()
    item = frontend.build_input("usa il provider")
    result = JarvisFacade(runtime=runtime, frontend=frontend).accept_input(
        item,
        _plan(request_id),
    )

    assert result.accepted is False
    assert result.reason == "execution_rejected"
    assert calls == []
    assert runtime.state.get(request_id, principal_id="user") is None
    trace = runtime.execution_traces[request_id]
    assert trace.verify() is True
    assert trace.events()[-1].event_type == "execution_verification_failed"


def test_jarvis_provider_path_fails_closed_without_user_grant():
    calls = []

    runtime = JarvisRuntime()
    runtime.register_provider(
        Provider(
            name="deterministic-provider",
            capabilities=frozenset({"chat"}),
            handler=lambda parameters: calls.append(parameters),
        )
    )

    request_id = "provider-runtime-denied-001"
    frontend = _wake()
    item = frontend.build_input("usa il provider")
    result = JarvisFacade(runtime=runtime, frontend=frontend).accept_input(
        item,
        _plan(request_id),
    )

    assert result.accepted is False
    assert result.reason == "PermissionError"
    assert calls == []
    assert runtime.state.get(request_id, principal_id="user") is None
    trace = runtime.execution_traces[request_id]
    assert trace.verify() is True
    assert trace.events()[-1].event_type == "execution_denied"


def test_jarvis_provider_generic_failure_does_not_retry_secondary():
    calls = []

    def primary(parameters):
        calls.append("primary")
        raise RuntimeError("primary_down")

    def secondary(parameters):
        calls.append("secondary")
        return {"provider_reply": parameters["payload"]["message"]}

    runtime = JarvisRuntime()
    runtime.register_provider(Provider("primary", frozenset({"chat"}), primary, effect_class="pure"))
    runtime.register_provider(Provider("secondary", frozenset({"chat"}), secondary, effect_class="pure"))
    runtime.grant("user", "provider_execute", "provider:chat")

    request_id = "provider-runtime-indeterminate-001"
    frontend = _wake()
    item = frontend.build_input("usa il provider")
    result = JarvisFacade(runtime=runtime, frontend=frontend).accept_input(
        item,
        _plan(request_id),
    )

    # A generic exception does not prove that the primary had no side effect.
    assert result.accepted is False
    assert calls == ["primary"]
    assert runtime.state.get(request_id, principal_id="user") is None
    assert runtime.execution_traces[request_id].verify() is True


def test_jarvis_effectful_provider_uses_gateway_ledger_and_request_stable_id(tmp_path):
    import hashlib

    from core.provider_operation_ledger import ProviderOperationLedger
    from core.provider_router import Provider

    ledger = ProviderOperationLedger(str(tmp_path / "jarvis-provider-ledger.sqlite"))
    calls = []

    def provider(parameters):
        calls.append(parameters)
        return {"accepted": True}

    runtime = JarvisRuntime(provider_operation_ledger=ledger)
    runtime.register_provider(
        Provider(
            "durable-writer", frozenset({"write"}), provider,
            effect_class="non_idempotent", contract_version="2026-12",
        )
    )
    runtime.grant("user", "provider_execute", "provider:write")

    request_id = "jarvis-ledger-request-001"
    step_id = "ledger-step"
    plan = Plan(
        request_id=request_id,
        steps=(PlanStep(
            step_id=step_id,
            capability="provider_execute",
            target="provider:write",
            parameters={
                "provider_capability": "write", "payload": {"value": 7},
                "__jarvis_operation_id": "planner-controlled-id",
            },
        ),),
    )
    frontend = _wake()
    result = JarvisFacade(runtime=runtime, frontend=frontend).accept_input(
        frontend.build_input("scrivi tramite provider"), plan,
    )

    request_bytes = request_id.encode("utf-8")
    step_bytes = step_id.encode("utf-8")
    expected_operation_id = hashlib.sha256(
        b"noryx7/jarvis-provider-operation/v2\x00"
        + len(request_bytes).to_bytes(8, "big") + request_bytes
        + len(step_bytes).to_bytes(8, "big") + step_bytes
    ).hexdigest()
    assert result.accepted is True
    assert result.results[0].output["output"] == {"accepted": True}
    # Non-idempotent providers need not accept an idempotency header; the
    # stable ID remains durable in NORYX7's operation ledger for reconciliation.
    assert calls == [{"payload": {"value": 7}}]
    record = ledger.get(expected_operation_id)
    assert record is not None
    assert record.status == "succeeded"
    assert record.attempt_count == 1
    assert record.provider == "durable-writer"
    assert runtime.state.get(request_id, principal_id="user").state.status == "committed"
    ledger.close()


def test_jarvis_default_provider_profile_rejects_unknown_effect_before_dispatch():
    from core.provider_router import Provider

    calls = []
    runtime = JarvisRuntime()
    runtime.register_provider(
        Provider("legacy", frozenset({"chat"}), lambda p: calls.append(p))
    )
    runtime.grant("user", "provider_execute", "provider:chat")

    request_id = "jarvis-strict-unknown-001"
    plan = Plan(
        request_id=request_id,
        steps=(PlanStep(
            step_id="strict-step", capability="provider_execute",
            target="provider:chat",
            parameters={"provider_capability": "chat", "payload": {"message": "x"}},
        ),),
    )
    frontend = _wake()
    result = JarvisFacade(runtime=runtime, frontend=frontend).accept_input(
        frontend.build_input("usa provider"), plan,
    )
    assert result.accepted is False
    assert calls == []
    assert runtime.state.get(request_id, principal_id="user") is None


def test_jarvis_provider_operation_identity_length_prefix_prevents_delimiter_collisions():
    from core.jarvis_runtime_bridge import JarvisRuntimeBridge

    first = JarvisRuntimeBridge._provider_operation_id("a\x00b", "c")
    second = JarvisRuntimeBridge._provider_operation_id("a", "b\x00c")
    assert first != second
    assert first == JarvisRuntimeBridge._provider_operation_id("a\x00b", "c")



def test_jarvis_runtime_shares_recovery_authority_and_fences_legacy_executor():
    import pytest

    calls = []
    runtime = JarvisRuntime()
    assert runtime.core_security.recovery is runtime.recovery
    assert runtime.provider_execution.recovery_controller is runtime.recovery
    assert runtime.provider_resilience.recovery_controller is runtime.recovery
    runtime.register_provider(
        Provider("legacy-surface", frozenset({"chat"}), lambda payload: calls.append(payload), effect_class="pure")
    )

    with pytest.raises(
        PermissionError,
        match="provider_dispatch_requires_action_gate",
    ):
        runtime.provider_resilience.execute(
            "chat", {}, principal_id="principal",
            logical_target="provider:chat",
            authorize=lambda *_: True,
        )
    assert calls == []


def test_jarvis_provider_gateway_rejects_direct_dispatch_before_provider_call():
    calls = []
    runtime = JarvisRuntime()
    runtime.register_provider(
        Provider(
            name="deterministic-provider",
            capabilities=frozenset({"chat"}),
            handler=lambda parameters: calls.append(parameters),
            effect_class="pure",
        )
    )

    import pytest
    with pytest.raises(PermissionError, match="provider_gateway_requires_canonical_dispatch"):
        runtime.provider_execution.execute(
            "chat", {"message": "must-not-run"},
            principal_id="user", logical_target="provider:chat",
            authorize_capability="provider_execute", authorize=lambda *_: True,
        )
    assert calls == []
