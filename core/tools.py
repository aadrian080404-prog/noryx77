from dataclasses import dataclass

from .actions import ActionGate
from .contracts import ActionSpec, VerificationResult
from .limits import RuntimeLimits
from .policy import PolicyEngine
from .security import SecurityBoundary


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

    def __init__(self, policy_or_gate, verifier):
        if type(policy_or_gate) is object:
            raise ValueError("canonical_gate_or_policy_required")
        if isinstance(policy_or_gate, ActionGate):
            self.action_gate = policy_or_gate
        else:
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
        self.verifier = verifier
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
        if not isinstance(action, ActionSpec) or not action.is_well_formed():
            return None, VerificationResult(False, "tool_contract", "invalid_action")

        capability_name = action.action_type
        parameters = dict(action.parameters)

        if action.action_type == "jarvis_capability":
            capability_name = parameters.pop("__jarvis_capability", None)

        handler = self.capabilities.resolve(capability_name)
        if handler is None:
            return None, VerificationResult(
                False,
                "tool_policy",
                "unknown_capability",
            )

        effective_execution_id = (
            action.execution_id
            if execution_id is None and action.execution_id
            else execution_id
        )

        try:
            decision, output = self.action_gate.authorize_and_execute(
                action,
                lambda: handler(action.target, dict(action.parameters)),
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
            not isinstance(check, VerificationResult)
            or not check.is_well_formed()
            or not check.valid
            or check.stage != "tool_result"
        ):
            return output, VerificationResult(
                False,
                "tool_verification",
                "invalid_tool_verification",
            )

        return output, check
