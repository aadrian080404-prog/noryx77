"""Resilient provider execution with explicit side-effect semantics.

Unknown provider outcomes are terminal: the caller must reconcile the logical
operation before attempting another provider. Failover is permitted only when
the provider explicitly proves that the operation was not applied.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Any, Callable
from uuid import uuid4

from core.execution_fabric import ExecutionFabric, ProposedAction
from core.provider_router import ProviderRouter, Provider
from core.provider_operation_ledger import ProviderOperationLedger
from core.provider_receipt import ProviderEffectReceipt
from core.verifier_attestation import VerifierAttestation
from core.canonical_digest import canonical_json_bytes
from core.recovery import RecoveryController, RecoveryState


# In-process capability marker used only after ToolExecutor's ActionGate.
_PROVIDER_DISPATCH_AUTHORITY = object()


@dataclass(frozen=True)
class ProviderReceiptExecutionResult:
    """Provider output accompanied by its signed effect receipt."""

    output: Any
    receipt: ProviderEffectReceipt
    verifier_attestation: VerifierAttestation | None = None


@dataclass(frozen=True)
class ProviderAttempt:
    provider: str
    attempt: int
    success: bool
    error: str | None = None


@dataclass(frozen=True)
class ResilientProviderResult:
    output: Any
    provider: str
    attempts: tuple[ProviderAttempt, ...]
    operation_id: str = ""


class ProviderExecutionFailure(Exception):
    """Typed provider failure with an explicit external-effect classification."""

    VALID_EFFECT_STATES = frozenset({"not_applied", "applied", "unknown"})

    def __init__(self, message: str, *, effect_status: str) -> None:
        if type(effect_status) is not str or effect_status not in self.VALID_EFFECT_STATES:
            raise ValueError("invalid_provider_effect_status")
        super().__init__(message)
        self.effect_status = effect_status


class ProviderOutcomeIndeterminate(RuntimeError):
    """A provider may have performed an effect; reconciliation is required."""

    def __init__(
        self,
        provider: str,
        operation_id: str,
        effect_status: str,
        attempts: tuple[ProviderAttempt, ...],
    ) -> None:
        super().__init__("provider_outcome_requires_reconciliation")
        self.provider = provider
        self.operation_id = operation_id
        self.effect_status = effect_status
        self.attempts = attempts


class ResilientProviderExecutor:
    def __init__(
        self, router: ProviderRouter | None = None, *, max_attempts: int = 3,
        operation_ledger: ProviderOperationLedger | None = None,
        recovery_controller: RecoveryController | None = None,
    ) -> None:
        if type(max_attempts) is not int or max_attempts < 1:
            raise ValueError("invalid_max_attempts")
        if operation_ledger is not None and type(operation_ledger) is not ProviderOperationLedger:
            raise TypeError("invalid_provider_operation_ledger")
        if recovery_controller is not None and type(recovery_controller) is not RecoveryController:
            raise TypeError("invalid_recovery_controller")
        self.router = router if router is not None else ProviderRouter()
        self.max_attempts = max_attempts
        self.operation_ledger = operation_ledger
        self.recovery_controller = recovery_controller
        self._require_action_gate_authority = False

    def _bind_action_gate_dispatch(self) -> None:
        """Permanently require ToolExecutor's post-ActionGate dispatch marker."""
        self._require_action_gate_authority = True

    def register(self, provider: Provider) -> None:
        self.router.register(provider)

    def execute(
        self,
        capability: str,
        payload: Any,
        *,
        principal_id: str,
        logical_target: str,
        authorize: Callable[[str, str, str], bool],
        operation_id: str | None = None,
        authorize_capability: str = "provider_execute",
        expected_effect_class: str | None = None,
        expected_contract_version: str | None = None,
        _dispatch_authority=None,
    ) -> ResilientProviderResult:
        if self._require_action_gate_authority and _dispatch_authority is not _PROVIDER_DISPATCH_AUTHORITY:
            raise PermissionError("provider_dispatch_requires_action_gate")
        if type(principal_id) is not str or not principal_id.strip():
            raise PermissionError("provider_principal_required")
        if not callable(authorize):
            raise TypeError("provider_authorizer_required")
        if type(authorize_capability) is not str or not authorize_capability.strip():
            raise ValueError("provider_authorize_capability_required")
        if (expected_effect_class is None) != (expected_contract_version is None):
            raise ValueError("provider_failover_contract_incomplete")
        if expected_effect_class is not None:
            if (
                type(expected_effect_class) is not str
                or expected_effect_class not in self.router.EFFECT_CLASSES
                or type(expected_contract_version) is not str
                or not expected_contract_version.strip()
            ):
                raise ValueError("provider_failover_contract_invalid")
            try:
                contract_version_length = len(
                    expected_contract_version.encode("utf-8", errors="strict")
                )
            except UnicodeEncodeError:
                raise ValueError("provider_failover_contract_invalid") from None
            if contract_version_length > 64:
                raise ValueError("provider_failover_contract_invalid")
        if operation_id is None:
            if self.operation_ledger is not None:
                raise ValueError("stable_provider_operation_id_required_with_ledger")
            operation_id = uuid4().hex
        if type(operation_id) is not str or not operation_id.strip():
            raise ValueError("invalid_provider_operation_id")
        try:
            operation_id_length = len(operation_id.encode("utf-8", errors="strict"))
        except UnicodeEncodeError:
            raise ValueError("invalid_provider_operation_id") from None
        if operation_id_length > 128:
            raise ValueError("invalid_provider_operation_id")

        # Capture one Recovery epoch for the logical operation. This is an
        # observation fence, not a distributed lease: a transition during the
        # provider call makes the result indeterminate and forbids failover.
        recovery_epoch = None
        if self.recovery_controller is not None:
            state, recovery_epoch = self.recovery_controller.snapshot()
            if state is not RecoveryState.NORMAL:
                raise PermissionError("recovery_state_denies_execution")

        # Reject an initially unauthorized request before creating a durable
        # PREPARED ledger record. Authorization is checked again for each
        # dispatch attempt and immediately before crossing the provider boundary.
        if authorize(principal_id, authorize_capability, logical_target) is not True:
            raise PermissionError("execution_not_authorized")

        if self.operation_ledger is not None:
            self.operation_ledger.prepare(
                operation_id, principal_id=principal_id, capability=capability,
                logical_target=logical_target, payload=payload,
            )

        excluded: set[str] = set()
        attempts: list[ProviderAttempt] = []

        for attempt in range(1, self.max_attempts + 1):
            if self.recovery_controller is not None:
                try:
                    self.recovery_controller.require_normal(expected_epoch=recovery_epoch)
                except PermissionError:
                    if self.operation_ledger is not None:
                        self.operation_ledger.cancel_prepared(operation_id)
                    raise
            provider = self.router._provider_for_dispatch(capability, excluded=frozenset(excluded))
            if expected_effect_class is not None and (
                provider.effect_class != expected_effect_class
                or provider.contract_version != expected_contract_version
            ):
                raise RuntimeError("provider_failover_contract_mismatch")
            action = ProposedAction(
                environment=provider.name,
                action_id=f"provider:{principal_id}:{capability}:{operation_id}",
                action_type=capability,
                target=logical_target,
                parameters={"payload": payload, "operation_id": operation_id},
            )
            # Resolve authorization before marking an external effect dispatched.
            # This keeps an authorization denial distinguishable from a provider-side
            # PermissionError, which may occur after the provider has acted.
            if authorize(principal_id, authorize_capability, logical_target) is not True:
                if self.operation_ledger is not None:
                    self.operation_ledger.cancel_prepared(
                        operation_id, provider=provider.name,
                    )
                raise PermissionError("execution_not_authorized")
            fabric = ExecutionFabric(authorize=lambda _action: True)

            class Adapter:
                environment = provider.name

                def observe(self):
                    from core.execution_fabric import Observation
                    return Observation(
                        environment=self.environment,
                        observation_id=f"provider:{self.environment}",
                        payload={},
                    )

                def execute(self, execution_action):
                    parameters = {"payload": execution_action.parameters["payload"]}
                    if provider.supports_idempotency_key:
                        parameters["operation_id"] = execution_action.parameters["operation_id"]
                    return provider.handler(parameters)

            fabric.register(Adapter())
            if self.operation_ledger is not None:
                self.operation_ledger.begin_attempt(operation_id, provider.name)
            if self.recovery_controller is not None:
                try:
                    self.recovery_controller.require_normal(expected_epoch=recovery_epoch)
                except PermissionError:
                    if self.operation_ledger is not None:
                        self.operation_ledger.cancel_dispatch(
                            operation_id, provider=provider.name,
                        )
                    raise
            # Recheck authority after the durable dispatch reservation and
            # immediately before crossing the provider boundary. If authority
            # was revoked in that interval, record a proven non-dispatch.
            if authorize(principal_id, authorize_capability, logical_target) is not True:
                if self.operation_ledger is not None:
                    self.operation_ledger.cancel_dispatch(
                        operation_id, provider=provider.name,
                    )
                raise PermissionError("execution_not_authorized")
            try:
                output = fabric.execute(action)
                if self.recovery_controller is not None:
                    # If incident/lockdown began while the external provider
                    # was running, its effect cannot safely be retried or
                    # declared committed by this execution path.
                    self.recovery_controller.require_normal(expected_epoch=recovery_epoch)
            except ProviderExecutionFailure as exc:
                attempts.append(
                    ProviderAttempt(provider.name, attempt, False, type(exc).__name__)
                )
                if self.operation_ledger is not None:
                    strict_receipts = self.operation_ledger.requires_provider_receipts
                    self.operation_ledger.finish(
                        operation_id,
                        "indeterminate" if strict_receipts or exc.effect_status != "not_applied" else "not_applied",
                        provider=provider.name,
                    )
                else:
                    strict_receipts = False
                if exc.effect_status != "not_applied" or strict_receipts:
                    raise ProviderOutcomeIndeterminate(
                        provider.name, operation_id,
                        "unknown" if strict_receipts else exc.effect_status,
                        tuple(attempts),
                    ) from exc
                excluded.add(provider.name)
                if (
                    len(excluded) >= self.router.provider_count
                    or attempt >= self.max_attempts
                ):
                    raise RuntimeError("provider_failover_exhausted") from exc
                continue
            except Exception as exc:
                attempts.append(
                    ProviderAttempt(provider.name, attempt, False, type(exc).__name__)
                )
                if self.operation_ledger is not None:
                    self.operation_ledger.finish(operation_id, "indeterminate", provider=provider.name)
                raise ProviderOutcomeIndeterminate(
                    provider.name, operation_id, "unknown", tuple(attempts)
                ) from exc

            if self.operation_ledger is not None and self.operation_ledger.requires_provider_receipts:
                if type(output) is not ProviderReceiptExecutionResult:
                    self.operation_ledger.finish(
                        operation_id, "indeterminate", provider=provider.name,
                    )
                    attempts.append(
                        ProviderAttempt(provider.name, attempt, False, "MissingProviderEffectReceipt")
                    )
                    raise ProviderOutcomeIndeterminate(
                        provider.name, operation_id, "unknown", tuple(attempts)
                    )
                try:
                    result_digest = hashlib.sha256(
                        canonical_json_bytes(output.output)
                    ).hexdigest()
                    completed = self.operation_ledger.finish_with_provider_receipt(
                        operation_id, output.receipt,
                        expected_result_sha256=result_digest,
                        verifier_attestation=output.verifier_attestation,
                    )
                except Exception as exc:
                    # A returned result without an accepted receipt may already
                    # have caused an external effect. Preserve the dispatch fence.
                    try:
                        self.operation_ledger.finish(
                            operation_id, "indeterminate", provider=provider.name,
                        )
                    except Exception:
                        pass
                    attempts.append(
                        ProviderAttempt(provider.name, attempt, False, type(exc).__name__)
                    )
                    raise ProviderOutcomeIndeterminate(
                        provider.name, operation_id, "unknown", tuple(attempts)
                    ) from exc
                if completed.status == "not_applied":
                    attempts.append(
                        ProviderAttempt(provider.name, attempt, False, "SignedNoEffectReceipt")
                    )
                    excluded.add(provider.name)
                    if (
                        len(excluded) >= self.router.provider_count
                        or attempt >= self.max_attempts
                    ):
                        raise RuntimeError("provider_failover_exhausted")
                    continue
                output = output.output
            elif self.operation_ledger is not None:
                self.operation_ledger.finish(operation_id, "succeeded", provider=provider.name)
            attempts.append(ProviderAttempt(provider.name, attempt, True))
            return ResilientProviderResult(
                output=output,
                provider=provider.name,
                attempts=tuple(attempts),
                operation_id=operation_id,
            )

        raise RuntimeError("provider_failover_exhausted")
