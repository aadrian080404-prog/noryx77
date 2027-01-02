import hashlib
import hmac
from dataclasses import replace

import pytest

from core.network_evidence_replay import SQLiteNetworkEvidenceReplayGuard
from core.network_continuity import (
    AuthenticatedNetworkEvidenceVerifier,
    NetworkEvidenceContext,
    NetworkContinuityController,
    NetworkAction,
    NetworkContinuityEvidence,
    NetworkDecision,
    evaluate_network_admission,
)


_TEST_EVIDENCE_KEY = b"noryx7-test-only-evidence-key"


def evidence(**overrides):
    values = {
        "node_id": "node-a",
        "evidence_id": "evidence-1",
        "principal_id": "principal-a",
        "runtime_id": "runtime-a",
        "recovery_epoch": 7,
        "state_version": "state-12",
        "issued_at": 100,
        "expires_at": 200,
        "authenticator": b"placeholder-authenticator",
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
    item = NetworkContinuityEvidence(**values)
    if "authenticator" in overrides:
        return item
    tag = hmac.new(_TEST_EVIDENCE_KEY, item.canonical_bytes(), hashlib.sha256).digest()
    return replace(item, authenticator=tag)


def verify_bound_evidence(item):
    # Test double only. Production composition must verify authenticated
    # evidence bound to the active node, runtime, epoch and evidence lifetime.
    return (
        type(item) is NetworkContinuityEvidence
        and item.node_id == "node-a"
        and item.principal_id == "principal-a"
        and item.runtime_id == "runtime-a"
        and item.recovery_epoch == 7
        and item.state_version == "state-12"
        and item.membership_epoch == 4
        and hmac.compare_digest(
            item.authenticator,
            hmac.new(_TEST_EVIDENCE_KEY, item.canonical_bytes(), hashlib.sha256).digest(),
        )
        and item.issued_at <= 150 < item.expires_at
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



@pytest.mark.parametrize(
    "changes",
    [
        {"principal_id": "other-principal"},
        {"runtime_id": "other-runtime"},
        {"recovery_epoch": 6},
        {"state_version": "stale-state"},
        {"authenticator": b"forged-authenticator"},
        {"expires_at": 149},
    ],
)
def test_evidence_provenance_rejects_context_substitution_and_expiry(changes):
    result = decide(
        NetworkAction.LOCAL_READ,
        evidence(**changes),
    )
    assert result.decision is NetworkDecision.DENY
    assert result.reason == "network_evidence_unverified"


def test_evidence_canonical_encoding_binds_security_context():
    original = evidence()
    altered = evidence(recovery_epoch=8)
    assert original.canonical_bytes() == evidence().canonical_bytes()
    assert original.canonical_bytes() != altered.canonical_bytes()


@pytest.mark.parametrize(
    "changes,reason",
    [
        ({"evidence_id": ""}, "invalid_evidence_id"),
        ({"principal_id": ""}, "invalid_principal_id"),
        ({"runtime_id": ""}, "invalid_runtime_id"),
        ({"recovery_epoch": True}, "invalid_recovery_epoch"),
        ({"issued_at": True}, "invalid_issued_at"),
        ({"expires_at": 100}, "invalid_evidence_validity_window"),
        ({"authenticator": b""}, "invalid_evidence_authenticator"),
    ],
)
def test_evidence_binding_fields_are_strictly_validated(changes, reason):
    with pytest.raises(ValueError, match=reason):
        evidence(**changes)



def test_claim_mutation_without_resigning_is_rejected():
    original = evidence()
    tampered = replace(original, principal_id="substituted-principal")
    result = decide(NetworkAction.LOCAL_READ, tampered)
    assert result.decision is NetworkDecision.DENY
    assert result.reason == "network_evidence_unverified"



def _authenticated_verifier(*, context=None, now=150, max_lifetime_seconds=120):
    active = context or NetworkEvidenceContext(
        node_id="node-a",
        principal_id="principal-a",
        runtime_id="runtime-a",
        recovery_epoch=7,
        state_version="state-12",
        membership_epoch=4,
    )
    consumed_evidence_ids = set()

    def consume_once(evidence_id, expires_at):
        if evidence_id in consumed_evidence_ids:
            return False
        consumed_evidence_ids.add(evidence_id)
        return True

    return AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: active,
        authenticator_verifier=lambda tag, payload: hmac.compare_digest(
            tag, hmac.new(_TEST_EVIDENCE_KEY, payload, hashlib.sha256).digest(),
        ),
        replay_guard=consume_once,
        clock=lambda: now,
        max_lifetime_seconds=max_lifetime_seconds,
    )


def test_authenticated_verifier_binds_fresh_runtime_context_and_signature():
    verifier = _authenticated_verifier()
    assert verifier(evidence()) is True
    # Each admission consumes a one-time evidence identifier; use a
    # freshly issued proof for the independent policy-decision assertion.
    assert evaluate_network_admission(
        NetworkAction.LOCAL_READ,
        evidence(evidence_id="evidence-2"),
        evidence_verifier=_authenticated_verifier(),
    ).decision is NetworkDecision.ALLOW_LOCAL


@pytest.mark.parametrize(
    "context",
    [
        NetworkEvidenceContext("node-b", "principal-a", "runtime-a", 7, "state-12", 4),
        NetworkEvidenceContext("node-a", "principal-b", "runtime-a", 7, "state-12", 4),
        NetworkEvidenceContext("node-a", "principal-a", "runtime-b", 7, "state-12", 4),
        NetworkEvidenceContext("node-a", "principal-a", "runtime-a", 8, "state-12", 4),
        NetworkEvidenceContext("node-a", "principal-a", "runtime-a", 7, "state-13", 4),
        NetworkEvidenceContext("node-a", "principal-a", "runtime-a", 7, "state-12", 5),
    ],
)
def test_authenticated_verifier_rejects_stale_or_substituted_active_context(context):
    assert _authenticated_verifier(context=context)(evidence()) is False


@pytest.mark.parametrize("now", [99, 200])
def test_authenticated_verifier_rejects_not_yet_valid_or_expired_evidence(now):
    assert _authenticated_verifier(now=now)(evidence()) is False


def test_authenticated_verifier_rejects_excessive_evidence_lifetime():
    assert _authenticated_verifier(max_lifetime_seconds=30)(evidence()) is False


def test_authenticated_verifier_rejects_tampered_claims_and_signature():
    original = evidence()
    tampered = replace(original, state_version="other-state")
    assert _authenticated_verifier()(tampered) is False
    assert _authenticated_verifier()(evidence(authenticator=b"forged")) is False


def test_authenticated_verifier_fails_closed_when_context_or_clock_is_invalid():
    bad_context = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: {"node_id": "node-a"},
        authenticator_verifier=lambda _tag, _payload: True,
        replay_guard=lambda _evidence_id, _expires_at: True,
        clock=lambda: 150,
    )
    bad_clock = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: NetworkEvidenceContext(
            "node-a", "principal-a", "runtime-a", 7, "state-12", 4,
        ),
        authenticator_verifier=lambda _tag, _payload: True,
        replay_guard=lambda _evidence_id, _expires_at: True,
        clock=lambda: True,
    )
    assert bad_context(evidence()) is False
    assert bad_clock(evidence()) is False


@pytest.mark.parametrize(
    "failure_stage",
    ["initial_context", "initial_clock", "authenticator", "recheck_context", "freshness_clock", "replay_guard"],
)
def test_authenticated_verifier_callback_failures_are_denied(failure_stage):
    context = NetworkEvidenceContext(
        "node-a", "principal-a", "runtime-a", 7, "state-12", 4,
    )
    context_calls = 0
    clock_calls = 0

    def context_provider():
        nonlocal context_calls
        context_calls += 1
        if failure_stage == "initial_context" or (
            failure_stage == "recheck_context" and context_calls == 2
        ):
            raise RuntimeError("context unavailable")
        return context

    def clock():
        nonlocal clock_calls
        clock_calls += 1
        if failure_stage == "initial_clock" or (
            failure_stage == "freshness_clock" and clock_calls == 2
        ):
            raise RuntimeError("clock unavailable")
        return 150

    def authenticator(_tag, _payload):
        if failure_stage == "authenticator":
            raise RuntimeError("trust adapter unavailable")
        return True

    def replay_guard(_evidence_id, _expires_at):
        if failure_stage == "replay_guard":
            raise RuntimeError("replay authority unavailable")
        return True

    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=context_provider,
        authenticator_verifier=authenticator,
        replay_guard=replay_guard,
        clock=clock,
    )
    assert verifier(evidence()) is False


def test_authenticated_verifier_requires_trusted_dependencies():
    with pytest.raises(TypeError, match="network_evidence_context_provider_required"):
        AuthenticatedNetworkEvidenceVerifier(
            context_provider=None,
            authenticator_verifier=lambda _tag, _payload: True,
            replay_guard=lambda _evidence_id, _expires_at: True,
            clock=lambda: 150,
        )
    with pytest.raises(ValueError, match="invalid_network_evidence_max_lifetime"):
        AuthenticatedNetworkEvidenceVerifier(
            context_provider=lambda: NetworkEvidenceContext(
                "node-a", "principal-a", "runtime-a", 7, "state-12", 4,
            ),
            authenticator_verifier=lambda _tag, _payload: True,
            replay_guard=lambda _evidence_id, _expires_at: True,
            clock=lambda: 150,
            max_lifetime_seconds=0,
        )



def test_controller_obtains_evidence_from_internal_provider_not_request():
    calls = []
    controller = NetworkContinuityController(
        evidence_provider=lambda: calls.append("read") or evidence(),
        evidence_verifier=_authenticated_verifier(),
    )
    result = controller.admit(NetworkAction.LOCAL_READ)
    assert result.decision is NetworkDecision.ALLOW_LOCAL
    assert calls == ["read"]


def test_controller_denies_when_evidence_provider_is_unavailable():
    controller = NetworkContinuityController(
        evidence_provider=lambda: (_ for _ in ()).throw(RuntimeError("state unavailable")),
        evidence_verifier=_authenticated_verifier(),
    )
    result = controller.admit(NetworkAction.LOCAL_READ)
    assert result.decision is NetworkDecision.DENY
    assert result.reason == "network_evidence_unavailable"


@pytest.mark.parametrize("provided", [None, {"local_state_verified": True}, object()])
def test_controller_denies_malformed_evidence_from_provider(provided):
    controller = NetworkContinuityController(
        evidence_provider=lambda: provided,
        evidence_verifier=_authenticated_verifier(),
    )
    result = controller.admit(NetworkAction.LOCAL_READ)
    assert result.decision is NetworkDecision.DENY
    assert result.reason == "network_evidence_malformed"


def test_controller_denies_when_runtime_evidence_is_not_authenticated():
    controller = NetworkContinuityController(
        evidence_provider=lambda: evidence(authenticator=b"forged"),
        evidence_verifier=_authenticated_verifier(),
    )
    result = controller.admit(NetworkAction.EXTERNAL_EFFECT)
    assert result.decision is NetworkDecision.DENY
    assert result.reason == "network_evidence_unverified"


def test_controller_rejects_non_enum_action_before_reading_runtime_state():
    calls = []
    controller = NetworkContinuityController(
        evidence_provider=lambda: calls.append("read") or evidence(),
        evidence_verifier=_authenticated_verifier(),
    )
    with pytest.raises(TypeError, match="network_action_required"):
        controller.admit("external_effect")
    assert calls == []


def test_controller_requires_internal_evidence_provider_and_verifier():
    with pytest.raises(TypeError, match="network_evidence_provider_required"):
        NetworkContinuityController(
            evidence_provider=None,
            evidence_verifier=_authenticated_verifier(),
        )
    with pytest.raises(TypeError, match="network_evidence_verifier_required"):
        NetworkContinuityController(
            evidence_provider=lambda: evidence(),
            evidence_verifier=None,
        )



@pytest.mark.parametrize(
    "values,reason",
    [
        ({"node_id": ""}, "invalid_network_context_node_id"),
        ({"principal_id": ""}, "invalid_network_context_principal_id"),
        ({"runtime_id": ""}, "invalid_network_context_runtime_id"),
        ({"state_version": ""}, "invalid_network_context_state_version"),
        ({"recovery_epoch": True}, "invalid_network_context_recovery_epoch"),
        ({"membership_epoch": True}, "invalid_network_context_membership_epoch"),
        ({"recovery_epoch": -1}, "invalid_network_context_recovery_epoch"),
    ],
)
def test_authoritative_network_context_rejects_malformed_values(values, reason):
    base = {
        "node_id": "node-a",
        "principal_id": "principal-a",
        "runtime_id": "runtime-a",
        "recovery_epoch": 7,
        "state_version": "state-12",
        "membership_epoch": 4,
    }
    base.update(values)
    with pytest.raises(ValueError, match=reason):
        NetworkEvidenceContext(**base)



def test_authenticated_verifier_rejects_replayed_evidence_id():
    verifier = _authenticated_verifier()
    assert verifier(evidence()) is True
    assert verifier(evidence()) is False


def test_authenticated_verifier_requires_replay_guard():
    with pytest.raises(TypeError, match="network_evidence_replay_guard_required"):
        AuthenticatedNetworkEvidenceVerifier(
            context_provider=lambda: NetworkEvidenceContext(
                "node-a", "principal-a", "runtime-a", 7, "state-12", 4,
            ),
            authenticator_verifier=lambda _tag, _payload: True,
            replay_guard=None,
            clock=lambda: 150,
        )


def test_authenticated_verifier_does_not_consume_replay_id_for_bad_signature():
    calls = []
    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: NetworkEvidenceContext(
            "node-a", "principal-a", "runtime-a", 7, "state-12", 4,
        ),
        authenticator_verifier=lambda _tag, _payload: False,
        replay_guard=lambda evidence_id, expires_at: calls.append((evidence_id, expires_at)) or True,
        clock=lambda: 150,
    )
    assert verifier(evidence()) is False
    assert calls == []



def test_runtime_admission_composes_durable_replay_guard(tmp_path):
    replay_path = str(tmp_path / "nscl-runtime-replay.sqlite3")
    guard = SQLiteNetworkEvidenceReplayGuard(replay_path, clock=lambda: 150)
    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: NetworkEvidenceContext(
            "node-a", "principal-a", "runtime-a", 7, "state-12", 4,
        ),
        authenticator_verifier=lambda tag, payload: hmac.compare_digest(
            tag, hmac.new(_TEST_EVIDENCE_KEY, payload, hashlib.sha256).digest(),
        ),
        replay_guard=guard,
        clock=lambda: 150,
        max_lifetime_seconds=120,
    )
    controller = NetworkContinuityController(
        evidence_provider=evidence,
        evidence_verifier=verifier,
    )
    try:
        assert controller.admit(NetworkAction.LOCAL_READ).decision is NetworkDecision.ALLOW_LOCAL
        assert controller.admit(NetworkAction.LOCAL_READ).decision is NetworkDecision.DENY
    finally:
        guard.close()

    reopened_guard = SQLiteNetworkEvidenceReplayGuard(
        replay_path, clock=lambda: 150,
    )
    reopened_verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: NetworkEvidenceContext(
            "node-a", "principal-a", "runtime-a", 7, "state-12", 4,
        ),
        authenticator_verifier=lambda tag, payload: hmac.compare_digest(
            tag, hmac.new(_TEST_EVIDENCE_KEY, payload, hashlib.sha256).digest(),
        ),
        replay_guard=reopened_guard,
        clock=lambda: 150,
        max_lifetime_seconds=120,
    )
    reopened_controller = NetworkContinuityController(
        evidence_provider=evidence,
        evidence_verifier=reopened_verifier,
    )
    try:
        assert reopened_controller.admit(NetworkAction.LOCAL_READ).decision is NetworkDecision.DENY
    finally:
        reopened_guard.close()


def test_authenticated_verifier_rechecks_expiry_after_signature_verification():
    clock_values = iter((150, 200))
    replay_calls = []
    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: NetworkEvidenceContext(
            "node-a", "principal-a", "runtime-a", 7, "state-12", 4,
        ),
        authenticator_verifier=lambda _tag, _payload: True,
        replay_guard=lambda evidence_id, expires_at: replay_calls.append(
            (evidence_id, expires_at)
        ) or True,
        clock=lambda: next(clock_values),
    )

    # The proof is fresh at initial validation (150), but expires while the
    # signature adapter is running. It must not be consumed as fresh evidence.
    assert verifier(evidence(expires_at=200)) is False
    assert replay_calls == []


def test_authenticated_verifier_rechecks_runtime_context_after_authenticator_callback():
    context = NetworkEvidenceContext(
        node_id="node-a",
        principal_id="principal-a",
        runtime_id="runtime-a",
        recovery_epoch=7,
        state_version="state-12",
        membership_epoch=4,
    )
    active = {"value": context}
    replay_calls = []

    def authenticate(tag, payload):
        active["value"] = NetworkEvidenceContext(
            node_id="node-a",
            principal_id="principal-a",
            runtime_id="runtime-a",
            recovery_epoch=8,
            state_version="state-12",
            membership_epoch=4,
        )
        return hmac.compare_digest(
            tag, hmac.new(_TEST_EVIDENCE_KEY, payload, hashlib.sha256).digest(),
        )

    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: active["value"],
        authenticator_verifier=authenticate,
        replay_guard=lambda evidence_id, expires_at: replay_calls.append(
            (evidence_id, expires_at)
        ) or True,
        clock=lambda: 150,
    )
    assert verifier(evidence()) is False
    assert replay_calls == []

def test_authenticated_verifier_rechecks_context_after_replay_guard_callback():
    original = NetworkEvidenceContext(
        node_id="node-a",
        principal_id="principal-a",
        runtime_id="runtime-a",
        recovery_epoch=7,
        state_version="state-12",
        membership_epoch=4,
    )
    revoked = NetworkEvidenceContext(
        node_id="node-a",
        principal_id="principal-a",
        runtime_id="runtime-a",
        recovery_epoch=8,
        state_version="state-12",
        membership_epoch=4,
    )
    active = {"value": original}
    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: active["value"],
        authenticator_verifier=lambda tag, payload: hmac.compare_digest(
            tag, hmac.new(_TEST_EVIDENCE_KEY, payload, hashlib.sha256).digest(),
        ),
        replay_guard=lambda _evidence_id, _expires_at: (
            active.update(value=revoked) or True
        ),
        clock=lambda: 150,
    )
    # The replay identifier may have been consumed, but a stale context must
    # never be reported as successfully authenticated admission evidence.
    assert verifier(evidence()) is False

def test_authenticated_verifier_rechecks_expiry_after_replay_guard_callback():
    clock_values = iter((150, 150, 200))
    replay_calls = []

    def replay_guard(evidence_id, expires_at):
        replay_calls.append((evidence_id, expires_at))
        return True

    verifier = AuthenticatedNetworkEvidenceVerifier(
        context_provider=lambda: NetworkEvidenceContext(
            "node-a", "principal-a", "runtime-a", 7, "state-12", 4,
        ),
        authenticator_verifier=lambda _tag, _payload: True,
        replay_guard=replay_guard,
        clock=lambda: next(clock_values),
    )

    # The proof remains fresh through signature verification, but the replay
    # authority blocks until the expiry boundary. Its identifier may be
    # consumed, but the verifier must not report stale evidence as valid.
    assert verifier(evidence(issued_at=140, expires_at=200)) is False
    assert replay_calls == [("evidence-1", 200)]


def test_network_evidence_verifier_requires_exact_true_and_fails_closed_on_exception():
    posture = evidence()
    truthy = evaluate_network_admission(
        NetworkAction.LOCAL_READ, posture, evidence_verifier=lambda _item: 1,
    )
    assert truthy.decision is NetworkDecision.DENY
    assert truthy.reason == "network_evidence_unverified"

    def broken_verifier(_item):
        raise RuntimeError("trust_adapter_unavailable")

    unavailable = evaluate_network_admission(
        NetworkAction.EXTERNAL_EFFECT, evidence(link_available=True),
        evidence_verifier=broken_verifier,
    )
    assert unavailable.decision is NetworkDecision.DENY
    assert unavailable.reason == "network_evidence_unverified"
