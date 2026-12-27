from dataclasses import dataclass
import hashlib

from .actions import ActionDecision, ActionGate, AuthorizationAuthority
from .contracts import ActionSpec, VerificationResult
from .limits import RuntimeLimits
from .policy import PolicyEngine
from .security import SecurityBoundary
from .identity import AgentIdentity
from .provider_resilience import ResilientProviderExecutor, _PROVIDER_DISPATCH_AUTHORITY




def jarvis_provider_operation_id(execution_id: str, step_id: str) -> str:
    """Bind one JARVIS provider effect to its stable execution and plan-step identity."""
    if (
        type(execution_id) is not str or not execution_id.strip()
        or type(step_id) is not str or not step_id.strip()
    ):
        raise ValueError("provider_operation_identity_required")
    try:
        execution_bytes = execution_id.encode("utf-8", errors="strict")
        step_bytes = step_id.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        raise ValueError("provider_operation_identity_invalid_unicode") from None
    if len(execution_bytes) > 256 or len(step_bytes) > 256:
        raise ValueError("provider_operation_identity_too_long")
    material = (
        b"noryx7/jarvis-provider-operation/v2\x00"
        + len(execution_bytes).to_bytes(8, "big")
        + execution_bytes
        + len(step_bytes).to_bytes(8, "big")
        + step_bytes
    )
    return hashlib.sha256(material).hexdigest()


def provider_operation_id(execution_id: str, action_id: str) -> str:
    """Return the canonical stable ID shared by envelopes and provider dispatch."""
    if type(execution_id) is not str or not execution_id.strip():
        raise ValueError("provider_execution_identity_required")
    if type(action_id) is not str or not action_id.strip():
        raise ValueError("stable_provider_operation_id_required")
    try:
        execution_bytes = execution_id.encode("utf-8")
        action_bytes = action_id.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("provider_operation_identity_invalid_unicode") from None
    return hashlib.sha256(
        b"noryx7/provider-operation/v1\x00"
        + execution_bytes + b"\x00" + action_bytes
    ).hexdigest()


@dataclass(frozen=True, slots=True)
class CapabilityMetadata:
    """Versioned capability contract; effect class is explicit, never inferred."""
    name: str
    version: str
    effect_class: str
    risk_class: str


class CapabilityRegistry:
    """Explicit registry of capabilities. Unknown capabilities are denied."""
    EFFECT_CLASSES = frozenset({"pure", "idempotent", "non_idempotent", "unknown"})

    def __init__(self):
        self._capabilities = {}

    def register(
        self, name, handler, *, risk_class="normal",
        version="1", effect_class="unknown",
    ):
        if type(name) is not str or not name.strip() or not callable(handler):
            raise ValueError("invalid_capability")
        if name in self._capabilities:
            raise ValueError("capability_already_registered")
        if type(risk_class) is not str or not risk_class.strip():
            raise ValueError("invalid_capability_risk")
        if (
            type(version) is not str or not version.strip()
            or len(version.encode("utf-8")) > 64
        ):
            raise ValueError("invalid_capability_version")
        if type(effect_class) is not str or effect_class not in self.EFFECT_CLASSES:
            raise ValueError("invalid_capability_effect_class")
        self._capabilities[name] = (handler, risk_class, version, effect_class)

    def resolve(self, name):
        """Return public capability metadata, never a callable handler reference."""
        if type(name) is not str:
            return None
        item = self._capabilities.get(name)
        if item is None:
            return None
        return CapabilityMetadata(name, item[2], item[3], item[1])

    def _handler_for_dispatch(self, name):
        """Internal ToolExecutor lookup; handler references must not escape dispatch."""
        if type(name) is not str:
            return None
        item = self._capabilities.get(name)
        return None if item is None else item[0]

    def risk(self, name):
        if type(name) is not str:
            return None
        item = self._capabilities.get(name)
        return None if item is None else item[1]

    def metadata(self, name):
        if type(name) is not str:
            return None
        item = self._capabilities.get(name)
        if item is None:
            return None
        return CapabilityMetadata(name, item[2], item[3], item[1])

    def names(self):
        return tuple(sorted(self._capabilities))


class ToolExecutor:
    """Tool boundary: capability lookup -> canonical ActionGate -> execution -> verification."""

    def __init__(self, policy_or_gate, verifier, *, provider_executor=None, require_explicit_effect_class=False):
        if type(policy_or_gate) is object:
            raise ValueError("canonical_gate_or_policy_required")
        if isinstance(policy_or_gate, ActionGate):
            if type(policy_or_gate) is not ActionGate or not policy_or_gate.is_canonical_for(verifier):
                raise ValueError("invalid_action_gate")
            self.action_gate = policy_or_gate
        else:
            # Standalone ToolExecutor keeps its fail-closed policy adapter
            # contract; protected HYPERSYNTH additionally requires the built-in
            # PolicyEngine in its canonical composition.
            security = SecurityBoundary(policy_or_gate, verifier)
            self.action_gate = ActionGate(
                policy_or_gate,
                security,
                RuntimeLimits(),
            )

        # Keep constructor compatibility with the runtime contract: the
        # verifier is exercised at the verification boundary, not rejected
        # here. This lets fail-closed tests inject malformed verifiers and
        # prove that forged verification results are rejected during runtime.
        if provider_executor is not None and type(provider_executor) is not ResilientProviderExecutor:
            raise TypeError("invalid_resilient_provider_executor")
        if type(require_explicit_effect_class) is not bool:
            raise TypeError("invalid_explicit_effect_class_policy")
        self.verifier = verifier
        self.provider_executor = provider_executor
        if self.provider_executor is not None:
            gate_recovery = getattr(self.action_gate.security, "recovery", None)
            provider_recovery = self.provider_executor.recovery_controller
            if gate_recovery is not None:
                if provider_recovery is None:
                    self.provider_executor.recovery_controller = gate_recovery
                elif provider_recovery is not gate_recovery:
                    raise ValueError("provider_recovery_authority_mismatch")
            self.provider_executor._bind_action_gate_dispatch()
        self.require_explicit_effect_class = require_explicit_effect_class
        self.capabilities = CapabilityRegistry()

    def execute(
        self,
        action: ActionSpec,
        calls_used: int = 0,
        *,
        execution_id=None,
        grant=None,
        principal=None,
    ):
        if type(self.action_gate) is not ActionGate or not self.action_gate.is_canonical_for(self.verifier):
            return None, VerificationResult(False, "tool_policy", "action_gate_authority_changed")
        if type(action) is not ActionSpec or not action.is_well_formed():
            return None, VerificationResult(False, "tool_contract", "invalid_action")

        capability_name = action.action_type
        parameters = dict(action.parameters)

        if action.action_type == "jarvis_capability":
            capability_name = parameters.pop("__jarvis_capability", None)

        handler = self.capabilities._handler_for_dispatch(capability_name)
        metadata = self.capabilities.metadata(capability_name)
        if handler is None or metadata is None:
            return None, VerificationResult(
                False,
                "tool_policy",
                "unknown_capability",
            )

        if self.require_explicit_effect_class and metadata.effect_class == "unknown":
            return None, VerificationResult(
                False, "tool_policy", "explicit_capability_effect_class_required",
            )

        effective_execution_id = (
            action.execution_id
            if execution_id is None and action.execution_id
            else execution_id
        )

        # Declared side-effecting capabilities must pass through the durable
        # provider ledger. Unknown-effect capabilities are denied in strict
        # runtimes by require_explicit_effect_class; non-strict legacy runtimes
        # retain their compatibility handler path and are not production-safe.
        if metadata.effect_class in {"idempotent", "non_idempotent"}:
            if self.provider_executor is None or self.provider_executor.operation_ledger is None:
                return None, VerificationResult(
                    False, "tool_policy", "provider_operation_ledger_required",
                )
            # Effectful provider dispatch must never inherit authorization from
            # an unconditional inner callback. Require a one-shot ActionGate
            # grant bound to an identity currently trusted by the configured
            # registry; otherwise a default ActionSpec (authorization=False)
            # could reach the provider with a self-asserted AgentIdentity.
            authority = self.action_gate.authorization
            if (
                action.requires_authorization is not True
                or grant is None
                or type(principal) is not AgentIdentity
                or not principal.is_well_formed()
                or type(authority) is not AuthorizationAuthority
                or authority.has_trusted_identity_registry is not True
            ):
                return None, VerificationResult(
                    False, "tool_identity",
                    "trusted_provider_action_authorization_required",
                )
            if type(principal) is not AgentIdentity or not principal.is_well_formed():
                return None, VerificationResult(
                    False, "tool_identity", "authenticated_provider_principal_required",
                )
            if type(effective_execution_id) is not str or not effective_execution_id.strip():
                return None, VerificationResult(
                    False, "tool_identity", "provider_execution_identity_required",
                )
            if type(action.action_id) is not str or not action.action_id.strip():
                return None, VerificationResult(
                    False, "tool_identity", "stable_provider_operation_id_required",
                )
            # Pin the complete provider effect contract before the first
            # attempt. A later provider is eligible for failover only when it
            # matches both the selected provider's effect class and version.
            try:
                provider_contract = self.provider_executor.router.resolve(
                    capability_name,
                )
            except (LookupError, ValueError):
                return None, VerificationResult(
                    False, "tool_policy", "provider_route_unavailable",
                )
            if (
                provider_contract.effect_class != metadata.effect_class
                and (
                    provider_contract.effect_class != "unknown"
                    or self.require_explicit_effect_class
                )
            ):
                return None, VerificationResult(
                    False, "tool_policy", "provider_effect_class_mismatch",
                )
            if action.action_type == "jarvis_capability":
                step_id = parameters.get("__jarvis_step_id")
                supplied_operation_id = parameters.get("__jarvis_operation_id")
                try:
                    operation_id = jarvis_provider_operation_id(
                        effective_execution_id, step_id,
                    )
                except (TypeError, ValueError):
                    return None, VerificationResult(
                        False, "tool_identity", "invalid_jarvis_provider_operation_identity",
                    )
                if (
                    type(supplied_operation_id) is not str
                    or supplied_operation_id != operation_id
                ):
                    return None, VerificationResult(
                        False, "tool_identity", "jarvis_provider_operation_identity_mismatch",
                    )
            else:
                operation_id = provider_operation_id(
                    effective_execution_id, action.action_id,
                )
            dispatch = lambda: self.provider_executor.execute(
                capability_name, parameters,
                principal_id=principal.agent_id,
                logical_target=action.target,
                authorize=lambda *_: True,
                operation_id=operation_id,
                expected_effect_class=provider_contract.effect_class,
                expected_contract_version=provider_contract.contract_version,
                _dispatch_authority=_PROVIDER_DISPATCH_AUTHORITY,
            ).output
        else:
            dispatch = lambda: handler(action.target, dict(action.parameters))

        try:
            decision, output = self.action_gate.authorize_and_execute(
                action,
                dispatch,
                calls_used,
                execution_id=effective_execution_id,
                grant=grant,
                principal=principal,
            )
        except Exception:
            return None, VerificationResult(
                False,
                "tool_policy",
                "action_gate_failure",
            )

        if (
            type(decision) is not ActionDecision
            or type(decision.allowed) is not bool
            or type(decision.verification) is not VerificationResult
            or not decision.verification.is_well_formed()
            or decision.verification.valid is not decision.allowed
        ):
            return None, VerificationResult(
                False, "tool_policy", "invalid_action_gate_decision",
            )
        if not decision.allowed:
            return None, VerificationResult(
                False,
                "tool_policy",
                decision.verification.reason or "action_denied",
            )

        try:
            check = self.verifier.verify_output(
                output,
                stage="tool_result",
            )
        except Exception:
            return None, VerificationResult(
                False,
                "tool_verification",
                "verification_failure",
            )

        if (
            type(check) is not VerificationResult
            or not check.is_well_formed()
            or not check.valid
            or check.stage != "tool_result"
        ):
            # A result whose independent verification failed must not escape
            # the tool boundary as usable output.
            return None, VerificationResult(
                False,
                "tool_verification",
                "invalid_tool_verification",
            )

        return output, check
