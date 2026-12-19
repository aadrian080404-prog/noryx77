"""Provider routing bound to the canonical deny-by-default execution fabric.

The gateway deliberately keeps provider discovery (ProviderRouter) separate from
execution authorization/dispatch (ExecutionFabric). A provider is never called
unless the logical JARVIS capability is authorized immediately before dispatch.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from core.execution_fabric import ExecutionFabric, Observation, ProposedAction
from core.provider_router import Provider, ProviderRouter
from core.provider_operation_ledger import ProviderOperationLedger
from core.provider_resilience import ResilientProviderExecutor, ProviderAttempt
from core.recovery import RecoveryController, RecoveryState


# In-process capability marker supplied only by JarvisRuntime's registered
# ToolExecutor handler after canonical ActionGate admission.
_JARVIS_PROVIDER_GATEWAY_AUTHORITY = object()


@dataclass(frozen=True)
class ProviderExecutionResult:
    provider: str
    capability: str
    output: Any
    operation_id: str = ""
    attempts: tuple[ProviderAttempt, ...] = ()


class _ProviderAdapter:
    def __init__(self, provider: Provider) -> None:
        self.provider = provider
        self.environment = provider.name

    def observe(self) -> Observation:
        return Observation(
            environment=self.environment,
            observation_id=f"provider:{self.environment}",
            payload={"provider": self.environment},
        )

    def execute(self, action: ProposedAction) -> Any:
        if action.environment != self.provider.name:
            raise PermissionError("provider_environment_mismatch")
        return self.provider.handler(dict(action.parameters))


class ProviderExecutionGateway:
    """ProviderRouter -> ExecutionFabric bridge with per-call authorization."""

    def __init__(
        self, router: ProviderRouter | None = None, *,
        operation_ledger: ProviderOperationLedger | None = None,
        require_explicit_effect_class: bool = False,
        recovery_controller: RecoveryController | None = None,
    ) -> None:
        if type(require_explicit_effect_class) is not bool:
            raise TypeError("invalid_explicit_provider_effect_policy")
        self.require_explicit_effect_class = require_explicit_effect_class
        self.router = router or ProviderRouter()
        if operation_ledger is not None and type(operation_ledger) is not ProviderOperationLedger:
            raise TypeError("invalid_provider_operation_ledger")
        if recovery_controller is not None and type(recovery_controller) is not RecoveryController:
            raise TypeError("invalid_recovery_controller")
        self.operation_ledger = operation_ledger
        self.recovery_controller = recovery_controller
        # The same executor handles legacy unknown-effect providers only in
        # compatibility mode, and effectful providers when a durable ledger exists.
        self._resilient = ResilientProviderExecutor(
            self.router, operation_ledger=operation_ledger,
            recovery_controller=recovery_controller,
        )
        self._providers: dict[str, Provider] = {}
        self._require_canonical_dispatch = False

    def _bind_canonical_dispatch(self) -> None:
        """Require the JARVIS composition's post-ActionGate dispatch marker."""
        self._require_canonical_dispatch = True

    def register(self, provider: Provider) -> None:
        self.router.register(provider)
        self._providers[provider.name] = provider

    def providers(self) -> tuple[str, ...]:
        return tuple(sorted(self._providers))

    def execute(
        self,
        capability: str,
        payload: Any,
        *,
        principal_id: str,
        logical_target: str,
        authorize_capability: str,
        authorize: Callable[[str, str, str], bool],
        operation_id: str | None = None,
        _dispatch_authority=None,
    ) -> ProviderExecutionResult:
        if self._require_canonical_dispatch and _dispatch_authority is not _JARVIS_PROVIDER_GATEWAY_AUTHORITY:
            raise PermissionError("provider_gateway_requires_canonical_dispatch")
        if type(principal_id) is not str or not principal_id.strip():
            raise PermissionError("provider_principal_required")
        if type(capability) is not str or not capability.strip():
            raise ValueError("provider_capability_required")
        if type(logical_target) is not str or not logical_target.strip():
            raise ValueError("provider_logical_target_required")
        if type(authorize_capability) is not str or not authorize_capability.strip():
            raise ValueError("provider_authorize_capability_required")
        if operation_id is not None:
            if type(operation_id) is not str or not operation_id.strip():
                raise ValueError("invalid_provider_operation_id")
            try:
                operation_id_length = len(
                    operation_id.encode("utf-8", errors="strict")
                )
            except UnicodeEncodeError:
                raise ValueError("invalid_provider_operation_id") from None
            if operation_id_length > 128:
                raise ValueError("invalid_provider_operation_id")
        if not callable(authorize):
            raise TypeError("provider_authorizer_required")

        provider = self.router._provider_for_dispatch(capability)
        effect_class = provider.effect_class
        if effect_class == "unknown":
            if self.require_explicit_effect_class or self.operation_ledger is not None:
                raise PermissionError("provider_effect_class_required")
            # Legacy compatibility remains single-policy: it uses the gateway's
            # resilience path, but no durable crash-recovery claim is made.
            result = self._resilient.execute(
                capability, payload, principal_id=principal_id,
                logical_target=logical_target,
                authorize=lambda actor, _capability, target: authorize(
                    actor, authorize_capability, target,
                ),
                operation_id=operation_id,
                authorize_capability=authorize_capability,
                expected_effect_class=effect_class,
                expected_contract_version=provider.contract_version,
            )
            return ProviderExecutionResult(
                provider=result.provider, capability=capability,
                output=result.output, operation_id=result.operation_id,
                attempts=result.attempts,
            )
        elif effect_class in {"idempotent", "non_idempotent"}:
            if self.operation_ledger is None:
                raise PermissionError("provider_operation_ledger_required")
            if operation_id is None:
                raise ValueError("stable_provider_operation_id_required_with_ledger")
            result = self._resilient.execute(
                capability, payload, principal_id=principal_id,
                logical_target=logical_target,
                authorize=lambda actor, _capability, target: authorize(
                    actor, authorize_capability, target,
                ),
                operation_id=operation_id,
                authorize_capability=authorize_capability,
                expected_effect_class=effect_class,
                expected_contract_version=provider.contract_version,
            )
            return ProviderExecutionResult(
                provider=result.provider, capability=capability,
                output=result.output, operation_id=result.operation_id,
                attempts=result.attempts,
            )
        # Pure providers never enter the side-effect ledger. Their call still
        # crosses the normal per-call ExecutionFabric authorization boundary.


        recovery_epoch = None
        if self.recovery_controller is not None:
            state, recovery_epoch = self.recovery_controller.snapshot()
            if state is not RecoveryState.NORMAL:
                raise PermissionError("recovery_state_denies_execution")

        adapter = _ProviderAdapter(provider)
        fabric = ExecutionFabric(
            authorize=lambda action: authorize(
                principal_id,
                authorize_capability,
                logical_target,
            )
        )
        fabric.register(adapter)

        action = ProposedAction(
            environment=provider.name,
            action_id=f"provider:{principal_id}:{provider.name}:{capability}",
            action_type=capability,
            target=logical_target,
            parameters={"payload": payload},
        )
        if self.recovery_controller is not None:
            self.recovery_controller.require_normal(expected_epoch=recovery_epoch)
        output = fabric.execute(action)
        if self.recovery_controller is not None:
            # Pure calls have no side-effect ledger, but their output must not
            # be admitted if Recovery changed while the provider was running.
            self.recovery_controller.require_normal(expected_epoch=recovery_epoch)
        # Pure calls do not use the external-effect ledger, but still emit a
        # bounded execution receipt so the outer trace can prove which provider
        # actually ran. This is an execution observation, not an effect receipt.
        return ProviderExecutionResult(
            provider=provider.name,
            capability=capability,
            output=output,
            attempts=(ProviderAttempt(provider.name, 1, True, None),),
        )
