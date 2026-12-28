"""Fail-closed admission policy for NORYX7 Network Sovereignty & Continuity.

This module classifies work against locally verified continuity evidence. It
does not implement transports, routing, peer discovery, cryptographic proofs,
or OS network enforcement; those are composed by the owning subsystems.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable


class NetworkAction(str, Enum):
    LOCAL_READ = "local_read"
    LOCAL_COMPUTE = "local_compute"
    LOCAL_COMMIT = "local_commit"
    FEDERATED_COORDINATION = "federated_coordination"
    MEMBERSHIP_CHANGE = "membership_change"
    KEY_OR_POLICY_CHANGE = "key_or_policy_change"
    EXTERNAL_EFFECT = "external_effect"


class NetworkDecision(str, Enum):
    ALLOW_LOCAL = "allow_local"
    QUEUE_FOR_RECONCILIATION = "queue_for_reconciliation"
    ALLOW_FEDERATED = "allow_federated"
    ALLOW_EXTERNAL = "allow_external"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class NetworkContinuityEvidence:
    """Evidence snapshot supplied by trusted subsystem adapters.

    Boolean fields are assertions from those adapters, not self-authenticating
    proofs. The caller must bind this snapshot to the active node/runtime and
    verify its provenance before constructing it.
    """

    node_id: str
    link_available: bool
    local_state_verified: bool
    offline_snapshot_verified: bool
    membership_epoch: int | None
    peer_identity_verified: bool
    quorum_verified: bool
    reconciliation_required: bool
    reconciliation_complete: bool
    recipient_fence_verified: bool
    external_effect_receipt_verified: bool
    settlement_finality_verified: bool

    def __post_init__(self) -> None:
        if type(self.node_id) is not str or not self.node_id.strip() or len(self.node_id.encode("utf-8")) > 256:
            raise ValueError("invalid_node_id")
        for field in (
            "link_available",
            "local_state_verified",
            "offline_snapshot_verified",
            "peer_identity_verified",
            "quorum_verified",
            "reconciliation_required",
            "reconciliation_complete",
            "recipient_fence_verified",
            "external_effect_receipt_verified",
            "settlement_finality_verified",
        ):
            if type(getattr(self, field)) is not bool:
                raise ValueError(f"invalid_{field}")
        if self.membership_epoch is not None and (
            type(self.membership_epoch) is not int or self.membership_epoch < 0
        ):
            raise ValueError("invalid_membership_epoch")
        if self.reconciliation_required and self.reconciliation_complete:
            raise ValueError("contradictory_reconciliation_state")


@dataclass(frozen=True, slots=True)
class NetworkAdmission:
    decision: NetworkDecision
    reason: str


def _federation_ready(evidence: NetworkContinuityEvidence) -> bool:
    return (
        evidence.link_available
        and evidence.peer_identity_verified
        and evidence.quorum_verified
        and evidence.membership_epoch is not None
        and evidence.reconciliation_complete
        and not evidence.reconciliation_required
    )


def evaluate_network_admission(
    action: NetworkAction,
    evidence: NetworkContinuityEvidence,
    *,
    evidence_verifier: Callable[[NetworkContinuityEvidence], bool],
) -> NetworkAdmission:
    """Return a conservative admission decision for one action class.

    Loss of connectivity never grants authority. Offline local work requires
    a verified local state and an authenticated offline snapshot. External
    effects additionally require recipient fencing, a verified receipt, and
    independently attested settlement finality.
    """
    if type(action) is not NetworkAction or type(evidence) is not NetworkContinuityEvidence:
        raise TypeError("network_action_and_evidence_required")
    if not callable(evidence_verifier):
        raise TypeError("network_evidence_verifier_required")
    try:
        evidence_is_verified = evidence_verifier(evidence)
    except Exception:
        evidence_is_verified = False
    if evidence_is_verified is not True:
        return NetworkAdmission(NetworkDecision.DENY, "network_evidence_unverified")

    if action is NetworkAction.LOCAL_READ:
        if evidence.local_state_verified:
            return NetworkAdmission(NetworkDecision.ALLOW_LOCAL, "local_state_verified")
        return NetworkAdmission(NetworkDecision.DENY, "local_state_unverified")

    if action is NetworkAction.LOCAL_COMPUTE:
        if evidence.reconciliation_required:
            return NetworkAdmission(NetworkDecision.DENY, "reconciliation_in_progress")
        if not evidence.local_state_verified:
            return NetworkAdmission(NetworkDecision.DENY, "local_state_unverified")
        if evidence.link_available:
            return NetworkAdmission(NetworkDecision.ALLOW_LOCAL, "connected_local_execution")
        if evidence.offline_snapshot_verified and not evidence.reconciliation_required:
            return NetworkAdmission(NetworkDecision.ALLOW_LOCAL, "verified_offline_execution")
        return NetworkAdmission(NetworkDecision.DENY, "offline_snapshot_or_reconciliation_gate")

    if action is NetworkAction.LOCAL_COMMIT:
        if not evidence.local_state_verified:
            return NetworkAdmission(NetworkDecision.DENY, "local_state_unverified")
        if evidence.reconciliation_required:
            return NetworkAdmission(NetworkDecision.DENY, "reconciliation_in_progress")
        if not evidence.link_available:
            if evidence.offline_snapshot_verified:
                return NetworkAdmission(NetworkDecision.QUEUE_FOR_RECONCILIATION, "verified_offline_commit")
            return NetworkAdmission(NetworkDecision.DENY, "offline_snapshot_unverified")
        return NetworkAdmission(NetworkDecision.ALLOW_LOCAL, "connected_local_commit")

    if action in {
        NetworkAction.FEDERATED_COORDINATION,
        NetworkAction.MEMBERSHIP_CHANGE,
        NetworkAction.KEY_OR_POLICY_CHANGE,
    }:
        if not _federation_ready(evidence):
            return NetworkAdmission(NetworkDecision.DENY, "federation_evidence_incomplete")
        return NetworkAdmission(NetworkDecision.ALLOW_FEDERATED, "federation_evidence_verified")

    if action is NetworkAction.EXTERNAL_EFFECT:
        if not _federation_ready(evidence):
            return NetworkAdmission(NetworkDecision.DENY, "federation_evidence_incomplete")
        if not evidence.recipient_fence_verified:
            return NetworkAdmission(NetworkDecision.DENY, "recipient_fence_unverified")
        if not evidence.external_effect_receipt_verified:
            return NetworkAdmission(NetworkDecision.DENY, "external_effect_receipt_unverified")
        if not evidence.settlement_finality_verified:
            return NetworkAdmission(NetworkDecision.DENY, "settlement_finality_unverified")
        return NetworkAdmission(NetworkDecision.ALLOW_EXTERNAL, "external_effect_evidence_verified")

    return NetworkAdmission(NetworkDecision.DENY, "unknown_network_action")
