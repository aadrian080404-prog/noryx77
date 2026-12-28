import pytest

from core.network_continuity import (
    NetworkAction,
    NetworkContinuityEvidence,
    NetworkDecision,
    evaluate_network_admission,
)


def evidence(**overrides):
    values = {
        "node_id": "node-a",
        "link_available": False,
        "local_state_verified": True,
        "offline_snapshot_verified": True,
        "membership_epoch": 4,
        "peer_identity_verified": True,
        "quorum_verified": True,
        "reconciliation_required": False,
        "reconciliation_complete": True,
        "recipient_fence_verified": True,
        "external_effect_receipt_verified": True,
        "settlement_finality_verified": True,
    }
    values.update(overrides)
    return NetworkContinuityEvidence(**values)


def verify_bound_evidence(item):
    # Test double only. Production composition must verify authenticated
    # evidence bound to the active node, runtime, epoch and evidence lifetime.
    return (
        type(item) is NetworkContinuityEvidence
        and item.node_id == "node-a"
        and item.membership_epoch == 4
    )


def decide(action, posture):
    return evaluate_network_admission(
        action, posture, evidence_verifier=verify_bound_evidence,
    )


def test_partition_preserves_verified_local_read_and_compute():
    posture = evidence()
    assert decide(NetworkAction.LOCAL_READ, posture).decision is NetworkDecision.ALLOW_LOCAL
    assert decide(NetworkAction.LOCAL_COMPUTE, posture).decision is NetworkDecision.ALLOW_LOCAL


def test_partition_queues_local_commit_without_claiming_remote_commit():
    result = decide(NetworkAction.LOCAL_COMMIT, evidence())
    assert result.decision is NetworkDecision.QUEUE_FOR_RECONCILIATION
    assert result.reason == "verified_offline_commit"


def test_partition_never_grants_federated_or_external_authority():
    posture = evidence()
    assert decide(NetworkAction.FEDERATED_COORDINATION, posture).decision is NetworkDecision.DENY
    assert decide(NetworkAction.EXTERNAL_EFFECT, posture).decision is NetworkDecision.DENY


def test_offline_execution_requires_verified_snapshot():
    result = decide(
        NetworkAction.LOCAL_COMPUTE,
        evidence(offline_snapshot_verified=False),
    )
    assert result.decision is NetworkDecision.DENY
    assert result.reason == "offline_snapshot_or_reconciliation_gate"


def test_reconciliation_blocks_new_local_commit_compute_and_federated_work():
    posture = evidence(reconciliation_required=True, reconciliation_complete=False)
    assert decide(NetworkAction.LOCAL_COMMIT, posture).decision is NetworkDecision.DENY
    assert decide(NetworkAction.LOCAL_COMPUTE, posture).decision is NetworkDecision.DENY
    assert decide(NetworkAction.FEDERATED_COORDINATION, posture).decision is NetworkDecision.DENY


def test_federation_requires_peer_identity_epoch_and_quorum():
    for changes in (
        {"peer_identity_verified": False},
        {"membership_epoch": None},
        {"quorum_verified": False},
        {"reconciliation_complete": False},
    ):
        result = decide(
            NetworkAction.FEDERATED_COORDINATION,
            evidence(**changes),
        )
        assert result.decision is NetworkDecision.DENY


def test_external_effect_requires_recipient_fence_receipt_and_finality():
    for changes, reason in (
        ({"recipient_fence_verified": False}, "recipient_fence_unverified"),
        ({"external_effect_receipt_verified": False}, "external_effect_receipt_unverified"),
        ({"settlement_finality_verified": False}, "settlement_finality_unverified"),
    ):
        result = decide(
            NetworkAction.EXTERNAL_EFFECT,
            evidence(link_available=True, **changes),
        )
        assert result.decision is NetworkDecision.DENY
        assert result.reason == reason


def test_verified_connected_federation_and_external_effect_can_pass_policy_gate():
    posture = evidence(link_available=True)
    assert decide(NetworkAction.FEDERATED_COORDINATION, posture).decision is NetworkDecision.ALLOW_FEDERATED
    assert decide(NetworkAction.EXTERNAL_EFFECT, posture).decision is NetworkDecision.ALLOW_EXTERNAL


def test_unverified_or_malformed_evidence_is_rejected():
    with pytest.raises(ValueError, match="invalid_link_available"):
        evidence(link_available=1)
    assert evaluate_network_admission(
        NetworkAction.LOCAL_READ,
        evidence(node_id="untrusted-node"),
        evidence_verifier=verify_bound_evidence,
    ).decision is NetworkDecision.DENY
    with pytest.raises(TypeError, match="network_evidence_verifier_required"):
        evaluate_network_admission(NetworkAction.LOCAL_READ, evidence(), evidence_verifier=None)


def test_contradictory_reconciliation_evidence_is_rejected():
    with pytest.raises(ValueError, match="contradictory_reconciliation_state"):
        evidence(reconciliation_required=True, reconciliation_complete=True)


def test_evidence_verifier_exception_fails_closed():
    result = evaluate_network_admission(
        NetworkAction.LOCAL_READ,
        evidence(),
        evidence_verifier=lambda _item: (_ for _ in ()).throw(RuntimeError("verifier offline")),
    )
    assert result.decision is NetworkDecision.DENY
    assert result.reason == "network_evidence_unverified"



def test_stale_membership_epoch_is_rejected_by_evidence_provenance_verifier():
    result = decide(
        NetworkAction.FEDERATED_COORDINATION,
        evidence(link_available=True, membership_epoch=3),
    )
    assert result.decision is NetworkDecision.DENY
    assert result.reason == "network_evidence_unverified"
