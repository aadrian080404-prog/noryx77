"""Fail-closed admission policy for NORYX7 Network Sovereignty & Continuity.

This module classifies work against locally verified continuity evidence. It
does not implement transports, routing, peer discovery, cryptographic proofs,
or OS network enforcement; those are composed by the owning subsystems.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import json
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

    The authenticator is opaque to this policy. The evidence verifier must
    authenticate canonical_bytes(), validate its validity window, and bind
    node, principal, runtime, recovery epoch, state version and (when relevant)
    membership epoch to authoritative subsystem state. This data model alone
    does not establish a cryptographic trust root.
    """

    node_id: str
    evidence_id: str
    principal_id: str
    runtime_id: str
    recovery_epoch: int
    state_version: str
    issued_at: int
    expires_at: int
    authenticator: bytes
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
        for field in ("node_id", "evidence_id", "principal_id", "runtime_id", "state_version"):
            value = getattr(self, field)
            if type(value) is not str or not value.strip():
                raise ValueError(f"invalid_{field}")
            try:
                if len(value.encode("utf-8", errors="strict")) > 256:
                    raise ValueError(f"invalid_{field}")
            except UnicodeEncodeError:
                raise ValueError(f"invalid_{field}") from None
        for field in ("recovery_epoch", "issued_at", "expires_at"):
            value = getattr(self, field)
            if type(value) is not int or value < 0:
                raise ValueError(f"invalid_{field}")
        if self.expires_at <= self.issued_at:
            raise ValueError("invalid_evidence_validity_window")
        if type(self.authenticator) is not bytes or not 1 <= len(self.authenticator) <= 4096:
            raise ValueError("invalid_evidence_authenticator")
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

    def canonical_bytes(self) -> bytes:
        """Stable claims encoding; the owning trust adapter verifies authenticator."""
        claims = {
            "schema": "noryx7.network-continuity-evidence/v1",
            "node_id": self.node_id,
            "evidence_id": self.evidence_id,
            "principal_id": self.principal_id,
            "runtime_id": self.runtime_id,
            "recovery_epoch": self.recovery_epoch,
            "state_version": self.state_version,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "link_available": self.link_available,
            "local_state_verified": self.local_state_verified,
            "offline_snapshot_verified": self.offline_snapshot_verified,
            "membership_epoch": self.membership_epoch,
            "peer_identity_verified": self.peer_identity_verified,
            "quorum_verified": self.quorum_verified,
            "reconciliation_required": self.reconciliation_required,
            "reconciliation_complete": self.reconciliation_complete,
            "recipient_fence_verified": self.recipient_fence_verified,
            "external_effect_receipt_verified": self.external_effect_receipt_verified,
            "settlement_finality_verified": self.settlement_finality_verified,
        }
        return json.dumps(
            claims, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")


@dataclass(frozen=True, slots=True)
class NetworkEvidenceContext:
    """Authoritative current identity/state supplied by the owning runtime."""

    node_id: str
    principal_id: str
    runtime_id: str
    recovery_epoch: int
    state_version: str
    membership_epoch: int | None

    def __post_init__(self) -> None:
        for field in ("node_id", "principal_id", "runtime_id", "state_version"):
            value = getattr(self, field)
            if type(value) is not str or not value.strip():
                raise ValueError(f"invalid_network_context_{field}")
            try:
                if len(value.encode("utf-8", errors="strict")) > 256:
                    raise ValueError(f"invalid_network_context_{field}")
            except UnicodeEncodeError:
                raise ValueError(f"invalid_network_context_{field}") from None
        if type(self.recovery_epoch) is not int or self.recovery_epoch < 0:
            raise ValueError("invalid_network_context_recovery_epoch")
        if self.membership_epoch is not None and (
            type(self.membership_epoch) is not int or self.membership_epoch < 0
        ):
            raise ValueError("invalid_network_context_membership_epoch")


class AuthenticatedNetworkEvidenceVerifier:
    """Bind signed evidence to a fresh authoritative runtime context.

    The caller must provide a real trust-root-backed authenticator verifier,
    a current-context reader owned by the runtime, and a trusted clock. This
    class deliberately creates no keys and accepts no context from a request.
    """

    def __init__(
        self,
        *,
        context_provider: Callable[[], NetworkEvidenceContext],
        authenticator_verifier: Callable[[bytes, bytes], bool],
        replay_guard: Callable[[str, int], bool],
        clock: Callable[[], int],
        max_lifetime_seconds: int = 60,
    ) -> None:
        if not callable(context_provider):
            raise TypeError("network_evidence_context_provider_required")
        if not callable(authenticator_verifier):
            raise TypeError("network_evidence_authenticator_verifier_required")
        if not callable(replay_guard):
            raise TypeError("network_evidence_replay_guard_required")
        if not callable(clock):
            raise TypeError("network_evidence_trusted_clock_required")
        if type(max_lifetime_seconds) is not int or not 1 <= max_lifetime_seconds <= 3600:
            raise ValueError("invalid_network_evidence_max_lifetime")
        self._context_provider = context_provider
        self._authenticator_verifier = authenticator_verifier
        self._replay_guard = replay_guard
        self._clock = clock
        self._max_lifetime_seconds = max_lifetime_seconds

    def __call__(self, evidence: NetworkContinuityEvidence) -> bool:
        if type(evidence) is not NetworkContinuityEvidence:
            return False
        try:
            context = self._context_provider()
            now = self._clock()
        except Exception:
            return False
        if type(context) is not NetworkEvidenceContext:
            return False
        if type(now) is not int or now < 0:
            return False
        if not evidence.issued_at <= now < evidence.expires_at:
            return False
        if evidence.expires_at - evidence.issued_at > self._max_lifetime_seconds:
            return False
        if (
            evidence.node_id != context.node_id
            or evidence.principal_id != context.principal_id
            or evidence.runtime_id != context.runtime_id
            or evidence.recovery_epoch != context.recovery_epoch
            or evidence.state_version != context.state_version
            or evidence.membership_epoch != context.membership_epoch
        ):
            return False
        try:
            authenticated = self._authenticator_verifier(
                evidence.authenticator, evidence.canonical_bytes(),
            )
        except Exception:
            return False
        if authenticated is not True:
            return False
        # The authenticator adapter may block or invoke external policy. The
        # runtime identity, recovery epoch and state version must still match
        # the snapshot that was authenticated before this proof is consumed.
        try:
            current_context = self._context_provider()
        except Exception:
            return False
        if type(current_context) is not NetworkEvidenceContext or current_context != context:
            return False
        # Signature verification can block on a trust adapter. Recheck
        # freshness immediately before consuming the replay identifier.
        try:
            verified_at = self._clock()
        except Exception:
            return False
        if (
            type(verified_at) is not int
            or verified_at < 0
            or not evidence.issued_at <= verified_at < evidence.expires_at
        ):
            return False
        # The guard must atomically consume evidence_id until expires_at in a
        # durable, shared authority. In-memory test guards are not production
        # replay protection. Treat the guard as external composition code too:
        # it may block while identity or runtime state is revoked.
        try:
            replay_accepted = self._replay_guard(evidence.evidence_id, evidence.expires_at)
        except Exception:
            return False
        if replay_accepted is not True:
            return False
        try:
            final_context = self._context_provider()
            final_now = self._clock()
        except Exception:
            return False
        # Replay protection is an external callback and may block. Evidence
        # must still be within its validity window after that callback and
        # after the final authoritative-context read, not merely before the
        # replay identifier was consumed.
        return (
            type(final_context) is NetworkEvidenceContext
            and final_context == context
            and type(final_now) is int
            and final_now >= 0
            and evidence.issued_at <= final_now < evidence.expires_at
        )


@dataclass(frozen=True, slots=True)
class NetworkAdmission:
    decision: NetworkDecision
    reason: str


class NetworkContinuityController:
    """Admission facade that obtains evidence only from a trusted runtime source.

    Request handlers pass an action class, never an evidence object or a set of
    caller-controlled booleans. The evidence provider is an internal adapter
    that must read authoritative subsystem state.
    """

    def __init__(
        self,
        *,
        evidence_provider: Callable[[], NetworkContinuityEvidence],
        evidence_verifier: Callable[[NetworkContinuityEvidence], bool],
    ) -> None:
        if not callable(evidence_provider):
            raise TypeError("network_evidence_provider_required")
        if not callable(evidence_verifier):
            raise TypeError("network_evidence_verifier_required")
        self._evidence_provider = evidence_provider
        self._evidence_verifier = evidence_verifier

    def admit(self, action: NetworkAction) -> NetworkAdmission:
        if type(action) is not NetworkAction:
            raise TypeError("network_action_required")
        try:
            evidence = self._evidence_provider()
        except Exception:
            return NetworkAdmission(NetworkDecision.DENY, "network_evidence_unavailable")
        if type(evidence) is not NetworkContinuityEvidence:
            return NetworkAdmission(NetworkDecision.DENY, "network_evidence_malformed")
        return evaluate_network_admission(
            action, evidence, evidence_verifier=self._evidence_verifier,
        )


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
