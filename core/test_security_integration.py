from .defense import DefenseController, SegmentationPolicy, TrustDecision
from .security_integration import DefenseGate, SecurityEnvelope


def gate(controller, *, resolver=None):
    return DefenseGate(
        controller,
        resolve_component_zone=(lambda principal_id, component_id: "zone-a") if resolver is None else resolver,
    )


def envelope(**overrides):
    values = {
        "principal_id": "principal",
        "component_id": "agent",
        "source_zone": "zone-a",
        "target_zone": "zone-a",
        "capability": "observe",
    }
    values.update(overrides)
    return SecurityEnvelope(**values)


def test_same_zone_requests_still_cross_defense_authorization_boundary():
    controller = DefenseController()
    decision = gate(controller).evaluate(envelope())
    assert decision["allowed"] is True
    assert decision["decision"] == TrustDecision.ALLOW.value
    assert decision["reason"] == "policy_ok"


def test_same_zone_revoked_principal_is_denied():
    controller = DefenseController()
    controller.revoke("principal")
    decision = gate(controller).evaluate(envelope())
    assert decision["allowed"] is False
    assert decision["decision"] == TrustDecision.DENY.value
    assert decision["reason"] == "principal_revoked"


def test_cross_zone_request_uses_canonical_segmentation_policy():
    policy = SegmentationPolicy()
    policy.allow("agent", "zone-b")
    controller = DefenseController(segmentation=policy)
    decision = gate(controller).evaluate(envelope(target_zone="zone-b"))
    assert decision["allowed"] is True
    assert decision["decision"] == TrustDecision.ALLOW.value


def test_cross_zone_request_without_policy_is_denied():
    controller = DefenseController()
    decision = gate(controller).evaluate(envelope(target_zone="zone-b"))
    assert decision["allowed"] is False
    assert decision["decision"] == TrustDecision.DENY.value
    assert decision["reason"] == "segmentation_denied"


def test_invalid_context_fails_closed():
    controller = DefenseController()
    decision = gate(controller).evaluate(envelope(context={"session_id": 123}))
    assert decision == {"allowed": False, "reason": "invalid_security_context"}


def test_sensitive_risk_requires_explicit_review_before_defense_authorization():
    controller = DefenseController()
    decision = gate(controller).evaluate(envelope(risk="sensitive"))
    assert decision == {"allowed": False, "reason": "risk_requires_explicit_review"}


def test_unknown_risk_class_is_rejected_before_defense_authorization():
    controller = DefenseController()
    decision = gate(controller).evaluate(envelope(risk="critical"))
    assert decision == {"allowed": False, "reason": "invalid_security_risk"}


def test_defense_authorization_exception_fails_closed():
    class BrokenController(DefenseController):
        def authorize(self, request):
            raise RuntimeError("adapter unavailable")

    decision = gate(BrokenController()).evaluate(envelope())
    assert decision == {"allowed": False, "reason": "defense_authorization_failure"}


def test_malformed_defense_decision_fails_closed():
    class MalformedController(DefenseController):
        def authorize(self, request):
            return {"allowed": True}

    decision = gate(MalformedController()).evaluate(envelope())
    assert decision == {"allowed": False, "reason": "invalid_defense_decision"}


def test_oversized_or_non_utf8_security_identifiers_fail_closed():
    controller = DefenseController()
    oversized = gate(controller).evaluate(envelope(principal_id="p" * 257))
    non_utf8 = gate(controller).evaluate(envelope(component_id="\ud800"))
    assert oversized == {"allowed": False, "reason": "invalid_security_envelope"}
    assert non_utf8 == {"allowed": False, "reason": "invalid_security_envelope"}


def test_context_mapping_failure_is_contained_by_defense_gate():
    from collections.abc import Mapping

    class BrokenContext(Mapping):
        def __getitem__(self, key):
            raise RuntimeError("context read failed")

        def __iter__(self):
            raise RuntimeError("context iteration failed")

        def __len__(self):
            return 1

    decision = gate(DefenseController()).evaluate(envelope(context=BrokenContext()))
    assert decision == {"allowed": False, "reason": "invalid_security_context"}


def test_invalid_session_identifier_is_contained_by_defense_gate():
    decision = gate(DefenseController()).evaluate(
        envelope(context={"session_id": "s" * 257})
    )
    assert decision == {"allowed": False, "reason": "invalid_security_context"}


def test_missing_authoritative_zone_resolver_is_rejected():
    try:
        DefenseGate(DefenseController())
    except ValueError as exc:
        assert str(exc) == "authoritative_component_zone_resolver_required"
    else:
        raise AssertionError("untrusted zone claims must not be accepted")


def test_component_zone_mismatch_is_denied_before_policy_authorization():
    controller = DefenseController()
    decision = gate(
        controller,
        resolver=lambda principal_id, component_id: "zone-b",
    ).evaluate(envelope(source_zone="zone-a"))
    assert decision == {"allowed": False, "reason": "component_zone_mismatch"}


def test_component_zone_resolution_failure_is_denied():
    def unavailable(_principal_id, _component_id):
        raise RuntimeError("identity authority unavailable")

    decision = gate(DefenseController(), resolver=unavailable).evaluate(envelope())
    assert decision == {"allowed": False, "reason": "component_zone_resolution_failed"}



def test_component_zone_change_during_authorization_is_denied():
    zone = ["zone-a"]

    class ZoneChangingController(DefenseController):
        def authorize(self, request):
            zone[0] = "zone-b"
            return super().authorize(request)

    decision = gate(
        ZoneChangingController(),
        resolver=lambda principal_id, component_id: zone[0],
    ).evaluate(envelope())
    assert decision == {
        "allowed": False,
        "reason": "component_zone_changed_during_authorization",
    }



def test_component_zone_recheck_failure_after_authorization_is_denied():
    calls = []

    def resolver(_principal_id, _component_id):
        calls.append(True)
        if len(calls) == 1:
            return "zone-a"
        raise RuntimeError("zone authority became unavailable")

    decision = gate(
        DefenseController(),
        resolver=resolver,
    ).evaluate(envelope())

    assert len(calls) == 2
    assert decision == {
        "allowed": False,
        "reason": "component_zone_resolution_failed",
    }


def test_authoritative_zone_resolver_rejects_noncanonical_truthy_values_before_authorization():
    class ZoneString(str):
        pass

    for resolved in (True, 1, ZoneString("zone-a")):
        calls = []

        class TrackingController(DefenseController):
            def authorize(self, request):
                calls.append(request)
                return super().authorize(request)

        decision = gate(
            TrackingController(),
            resolver=lambda _principal_id, _component_id, value=resolved: value,
        ).evaluate(envelope())
        assert decision == {
            "allowed": False, "reason": "component_zone_mismatch",
        }
        assert calls == []
