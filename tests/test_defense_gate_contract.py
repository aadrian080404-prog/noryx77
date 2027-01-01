import pytest

from core.defense import DefenseController, SegmentationPolicy, TrustDecision
from core.security_integration import DefenseGate, SecurityEnvelope


def envelope(**overrides):
    values = {
        "principal_id": "principal-1",
        "component_id": "component-a",
        "source_zone": "zone-a",
        "target_zone": "zone-b",
        "capability": "provider_execute",
        "risk": "normal",
        "context": {"session_id": "session-1"},
    }
    values.update(overrides)
    return SecurityEnvelope(**values)


def test_defense_gate_requires_authoritative_zone_resolver():
    with pytest.raises(
        ValueError, match="authoritative_component_zone_resolver_required",
    ):
        DefenseGate(DefenseController())


def test_defense_gate_denies_missing_or_mismatched_zone_before_controller_access():
    calls = []
    controller = DefenseController()
    gate = DefenseGate(
        controller,
        resolve_component_zone=lambda principal, component:
            calls.append((principal, component)) or "zone-authoritative",
    )

    result = gate.evaluate(envelope(source_zone="zone-caller"))

    assert result == {"allowed": False, "reason": "component_zone_mismatch"}
    assert calls == [("principal-1", "component-a")]
    assert controller.events() == ()


def test_defense_gate_denies_zone_resolution_failure_closed():
    gate = DefenseGate(
        DefenseController(),
        resolve_component_zone=lambda *_: (_ for _ in ()).throw(RuntimeError("private")),
    )

    assert gate.evaluate(envelope()) == {
        "allowed": False,
        "reason": "component_zone_resolution_failed",
    }


def test_defense_gate_rechecks_zone_after_authorization():
    zones = iter(("zone-a", "zone-changed"))
    controller = DefenseController()
    controller.segmentation.allow("component-a", "zone-b")
    gate = DefenseGate(
        controller,
        resolve_component_zone=lambda *_: next(zones),
    )

    assert gate.evaluate(envelope()) == {
        "allowed": False,
        "reason": "component_zone_changed_during_authorization",
    }


def test_defense_gate_denies_sensitive_risk_without_separate_review_authority():
    controller = DefenseController()
    gate = DefenseGate(
        controller,
        resolve_component_zone=lambda *_: "zone-a",
    )

    assert gate.evaluate(envelope(
        source_zone="zone-a", target_zone="zone-a", risk="sensitive",
    )) == {"allowed": False, "reason": "risk_requires_explicit_review"}


def test_defense_gate_applies_segmentation_for_cross_zone_access():
    controller = DefenseController()
    gate = DefenseGate(
        controller,
        resolve_component_zone=lambda *_: "zone-a",
    )

    denied = gate.evaluate(envelope())
    assert denied["allowed"] is False
    assert denied["reason"] == "segmentation_denied"

    controller.segmentation.allow("component-a", "zone-b")
    allowed = gate.evaluate(envelope())
    assert allowed["allowed"] is True
    assert allowed["decision"] == TrustDecision.ALLOW.value


def test_defense_gate_still_authorizes_same_zone_requests():
    controller = DefenseController()
    controller.revoke("principal-1")
    gate = DefenseGate(
        controller,
        resolve_component_zone=lambda *_: "zone-a",
    )

    result = gate.evaluate(envelope(
        source_zone="zone-a", target_zone="zone-a",
    ))

    assert result["allowed"] is False
    assert result["reason"] == "principal_revoked"


@pytest.mark.parametrize(
    "overrides",
    [
        {"principal_id": ""},
        {"component_id": ""},
        {"source_zone": ""},
        {"target_zone": ""},
        {"capability": ""},
        {"risk": ""},
        {"risk": "unclassified"},
        {"context": {"session_id": object()}},
    ],
)
def test_defense_gate_rejects_malformed_security_envelopes(overrides):
    gate = DefenseGate(
        DefenseController(),
        resolve_component_zone=lambda *_: "zone-a",
    )

    assert gate.evaluate(envelope(**overrides))["allowed"] is False
