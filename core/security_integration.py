from dataclasses import dataclass
from typing import Callable, Mapping

from .defense import AccessRequest, DefenseController, DefenseDecision, DefenseMode, TrustDecision


@dataclass(frozen=True)
class SecurityEnvelope:
    """Minimal security context passed to a defense decision boundary."""

    principal_id: str
    component_id: str
    source_zone: str
    target_zone: str
    capability: str
    risk: str = "normal"
    context: Mapping[str, str] | None = None


class DefenseGate:
    """Fail-closed bridge between runtime actions and the defense control plane.

    This layer does not execute actions. It delegates authorization to the
    canonical DefenseController for every request, including same-zone traffic.
    Same-zone traffic still crosses the authorization boundary; it simply does
    not require a cross-zone segmentation rule.
    """

    def __init__(
        self,
        controller: DefenseController,
        *,
        resolve_component_zone: Callable[[str, str], str] | None = None,
    ):
        if not isinstance(controller, DefenseController):
            raise ValueError("defense_controller_required")
        if not callable(resolve_component_zone):
            raise ValueError("authoritative_component_zone_resolver_required")
        self._controller = controller
        self._resolve_component_zone = resolve_component_zone

    def evaluate(self, envelope: SecurityEnvelope) -> dict:
        if not isinstance(envelope, SecurityEnvelope):
            return {"allowed": False, "reason": "invalid_security_envelope"}
        fields = (
            envelope.principal_id,
            envelope.component_id,
            envelope.source_zone,
            envelope.target_zone,
            envelope.capability,
            envelope.risk,
        )
        try:
            if any(
                type(value) is not str
                or not value.strip()
                or len(value.encode("utf-8", errors="strict")) > 256
                for value in fields
            ):
                return {"allowed": False, "reason": "invalid_security_envelope"}
        except (UnicodeError, TypeError):
            return {"allowed": False, "reason": "invalid_security_envelope"}
        try:
            authoritative_zone = self._resolve_component_zone(
                envelope.principal_id, envelope.component_id,
            )
        except Exception:
            return {"allowed": False, "reason": "component_zone_resolution_failed"}
        if (
            type(authoritative_zone) is not str
            or not authoritative_zone.strip()
            or authoritative_zone != envelope.source_zone
        ):
            return {"allowed": False, "reason": "component_zone_mismatch"}
        if envelope.risk not in {"normal", "sensitive"}:
            return {"allowed": False, "reason": "invalid_security_risk"}
        if envelope.risk == "sensitive":
            # This bridge has no independent approval token or signed
            # authorization for elevated-risk work. Never silently discard
            # the risk label and authorize it as an ordinary capability.
            return {"allowed": False, "reason": "risk_requires_explicit_review"}
        try:
            context = envelope.context or {}
            if not isinstance(context, Mapping):
                return {"allowed": False, "reason": "invalid_security_context"}
            context_items = tuple(context.items())
            if any(
                type(key) is not str or type(value) is not str
                for key, value in context_items
            ):
                return {"allowed": False, "reason": "invalid_security_context"}
            session_id = context.get("session_id", "")
            request = AccessRequest(
                principal_id=envelope.principal_id,
                component=envelope.component_id,
                capability=envelope.capability,
                target=envelope.target_zone if envelope.source_zone != envelope.target_zone else "",
                session_id=session_id,
            )
        except Exception:
            # Mapping implementations and AccessRequest validation are part
            # of the untrusted input boundary; malformed values must not
            # escape the gate as an exception.
            return {"allowed": False, "reason": "invalid_security_context"}
        try:
            decision = self._controller.authorize(request)
        except Exception:
            return {"allowed": False, "reason": "defense_authorization_failure"}
        if (
            type(decision) is not DefenseDecision
            or type(decision.decision) is not TrustDecision
            or type(decision.mode) is not DefenseMode
            or type(decision.reason) is not str
            or not decision.reason.strip()
        ):
            return {"allowed": False, "reason": "invalid_defense_decision"}
        try:
            final_zone = self._resolve_component_zone(
                envelope.principal_id, envelope.component_id,
            )
        except Exception:
            return {"allowed": False, "reason": "component_zone_resolution_failed"}
        if type(final_zone) is not str or final_zone != authoritative_zone:
            return {"allowed": False, "reason": "component_zone_changed_during_authorization"}
        return {
            "allowed": decision.decision is TrustDecision.ALLOW,
            "decision": decision.decision.value,
            "reason": decision.reason,
            "mode": decision.mode.value,
        }

    def allows(self, envelope: SecurityEnvelope) -> bool:
        return bool(self.evaluate(envelope).get("allowed"))
