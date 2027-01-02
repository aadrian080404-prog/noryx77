"""Cross-workstream fail-closed regression tests for NORYX7.

These tests exercise existing composition boundaries. They do not claim that
DefenseGate or network evidence has been attached to every production runtime.
"""
from core.defense import DefenseController, SegmentationPolicy, DefenseMode
from core.security_integration import DefenseGate, SecurityEnvelope
from core.network_continuity import (
    AuthenticatedNetworkEvidenceVerifier,
    NetworkAction,
    NetworkContinuityEvidence,
    NetworkContinuityContext,
    NetworkDecision,
    evaluate_network_admission,
)


def _envelope(**changes):
    values = {
        "principal_id": "principal-1",
        "component_id": "worker-1",
        "source_zone": "workload",
        "target_zone": "workload",
        "capability": "observe",
        "risk": "normal",
    }
    values.update(changes)
    return SecurityEnvelope(**values)


def test_defense_gate_same_zone_still_uses_controller():
    controller = DefenseController()
    gate = DefenseGate(controller, resolve_component_zone=lambda _p, _c: "workload")

    assert gate.evaluate(_envelope()) == {
        "allowed": True,
        "decision": "allow",
        "reason": "policy_ok",
        "mode": "normal",
    }

    controller.revoke("principal-1")
    assert gate.evaluate(_envelope())["reason"] == "principal_revoked"


def test_defense_gate_rejects_caller_supplied_zone_mismatch():
    gate = DefenseGate(
        DefenseController(),
        resolve_component_zone=lambda _p, _c: "trusted-zone",
    )

    result = gate.evaluate(_envelope(source_zone="caller-zone"))
    assert result == {"allowed": False, "reason": "component_zone_mismatch"}


def test_defense_gate_rechecks_zone_after_controller_authorization():
    zones = iter(("workload", "restricted"))
    gate = DefenseGate(
        DefenseController(),
        resolve_component_zone=lambda _p, _c: next(zones),
    )

    result = gate.evaluate(_envelope())
    assert result == {
        "allowed": False,
        "reason": "component_zone_changed_during_authorization",
    }


def test_defense_gate_denies_sensitive_risk_without_independent_review():
    gate = DefenseGate(
        DefenseController(),
        resolve_component_zone=lambda _p, _c: "workload",
    )

    result = gate.evaluate(_envelope(risk="sensitive"))
    assert result == {"allowed": False, "reason": "risk_requires_explicit_review"}


def test_defense_gate_fails_closed_when_zone_registry_is_unavailable():
    def unavailable(_principal, _component):
        raise RuntimeError("registry unavailable")

    gate = DefenseGate(DefenseController(), resolve_component_zone=unavailable)
    assert gate.evaluate(_envelope()) == {
        "allowed": False,
        "reason": "component_zone_resolution_failed",
    }


def _network_evidence(**changes):
    values = {
        "node_id": "node-1",
        "evidence_id": "evidence-1",
        "principal_id": "principal-1",
        "runtime_id": "runtime-1",
        "recovery_epoch": 7,
        "state_version": "state-12",
        "issued_at": 100,
        "expires_at": 130,
        "authenticator": b"test-authenticator",
        "link_available": True,
        "local_state_verified": True,
        "offline_snapshot_verified": True,
        "membership_epoch": 3,
        "peer_identity_verified": True,
        "quorum_verified": True,
        "reconciliation_required": False,
        "reconciliation_complete": True,
        "recipient_fence_verified": True,
        "external_effect_receipt_verified": True,
        "settlement_finality_verified": True,
    }
    values.update(changes)
    return NetworkContinuityEvidence(**values)


def _network_context(**changes):
    values = {
        "node_id": "node-1",
        "principal_id": "principal-1",
        "runtime_id": "runtime-1",
        "recovery_epoch": 7,
        "state_version": "state-12",
        "membership_epoch": 3,
    }
    values.update(changes)
    return NetworkContinuityContext(**values)


def test_network_evidence_verifier_binds_fresh_context_and_consumes_replay_id():
    context = _network_context()
    consumed = []
    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: context,
        authenticator_verifier=lambda signature, payload: (
            signature == b"test-authenticator" and b'"node_id":"node-1"' in payload
        ),
        replay_guard=lambda evidence_id, expiry: consumed.append((evidence_id, expiry)) is None,
        clock=lambda: 110,
    )

    assert verifier(_network_evidence()) is True
    assert consumed == [("evidence-1", 130)]


def test_network_evidence_verifier_rejects_stale_recovery_epoch():
    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: _network_context(recovery_epoch=8),
        authenticator_verifier=lambda _signature, _payload: True,
        replay_guard=lambda _evidence_id, _expiry: True,
        clock=lambda: 110,
    )

    assert verifier(_network_evidence()) is False


def test_network_evidence_verifier_rejects_replayed_evidence():
    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: _network_context(),
        authenticator_verifier=lambda _signature, _payload: True,
        replay_guard=lambda _evidence_id, _expiry: False,
        clock=lambda: 110,
    )

    assert verifier(_network_evidence()) is False


def test_network_evidence_verifier_rechecks_context_after_authentication():
    contexts = iter((_network_context(), _network_context(recovery_epoch=8)))
    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: next(contexts),
        authenticator_verifier=lambda _signature, _payload: True,
        replay_guard=lambda _evidence_id, _expiry: True,
        clock=lambda: 110,
    )

    assert verifier(_network_evidence()) is False


def test_network_external_effect_requires_recipient_and_settlement_proofs():
    evidence = _network_evidence(settlement_finality_verified=False)
    result = evaluate_network_admission(
        NetworkAction.EXTERNAL_EFFECT,
        evidence,
        evidence_verifier=lambda _evidence: True,
    )

    assert result.decision is NetworkDecision.DENY
    assert result.reason == "settlement_finality_unverified"


def test_network_offline_local_commit_is_queued_not_externally_committed():
    evidence = _network_evidence(
        link_available=False,
        offline_snapshot_verified=True,
        recipient_fence_verified=False,
        external_effect_receipt_verified=False,
        settlement_finality_verified=False,
    )
    result = evaluate_network_admission(
        NetworkAction.LOCAL_COMMIT,
        evidence,
        evidence_verifier=lambda _evidence: True,
    )

    assert result.decision is NetworkDecision.QUEUE_FOR_RECONCILIATION
    assert result.reason == "verified_offline_commit"
