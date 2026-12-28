"""Truthful release-readiness evaluation for the first protected local profile.

Liveness is deliberately separate. A running HTTP process or connected model
provider does not imply that authenticated, durable, independently verified
execution is safe to admit.
"""

from __future__ import annotations

from collections.abc import Mapping


_LOCAL_REQUIREMENTS = (
    "worker_envelope_required",
    "authorization_authority_configured",
    "authorization_authority_registry_bound",
    "user_action_approval_required",
    "user_action_approval_resolver_configured",
    "recovery_state_persistent",
    "agent_dispatch_protected",
    "agent_canonical_worker_dispatch_configured",
    "agent_fabric_single_instance_bound",
    "skill_qualification_configured",
    "state_journal_persistent",
    "state_journal_encrypted",
    "state_journal_key_lifecycle_configured",
    "memory_persistent",
    "memory_persistence_required",
    "memory_encrypted",
    "memory_key_lifecycle_configured",
    "independent_verifier_configured",
    "protected_commit_verification_configured",
)

_EXTERNAL_EFFECT_REQUIREMENTS = (
    "durable_execution_lease_dispatch_bound",
    "provider_fencing_enforced_at_effect_recipient",
    "provider_recovery_atomic_commit",
    "financial_settlement_finality_attested",
    "provider_executor_configured",
    "provider_operation_ledger_configured",
    "provider_receipts_required",
    "independent_provider_verifier_attestations_required",
    "strict_provider_evidence_configured",
    "network_evidence_authenticator_configured",
    "network_evidence_context_provider_configured",
    "network_evidence_replay_guard_configured",
    "network_evidence_clock_trusted",
    "network_continuity_admission_enforced",
    "egress_resolver_provenance_authenticated",
    "os_egress_enforcement_attested",
)


def evaluate_protected_local_readiness(gateway_health: Mapping[str, object]) -> dict[str, object]:
    """Evaluate the exact local protected-release gates; never infer missing controls."""
    if not isinstance(gateway_health, Mapping):
        gateway_health = {}
    posture = gateway_health.get("security_posture")
    if not isinstance(posture, Mapping):
        posture = {}

    missing: list[str] = []
    expected_gateway_values = {
        "identity_mode": "proof_bound_principal",
        "security_status": "protected",
    }
    for field, expected in expected_gateway_values.items():
        if gateway_health.get(field) != expected:
            missing.append(field)
    for field in ("principal_proof_authority_configured", "principal_proof_authority_durable", "protected_profile_enabled"):
        if gateway_health.get(field) is not True:
            missing.append(field)
    for field in _LOCAL_REQUIREMENTS:
        if posture.get(field) is not True:
            missing.append(field)

    external_missing = [
        field for field in _EXTERNAL_EFFECT_REQUIREMENTS
        if posture.get(field) is not True
    ]
    ready = not missing
    return {
        "status": "ready" if ready else "not_ready",
        "ready": ready,
        "scope": "single_device_protected_local_execution",
        "liveness_status": gateway_health.get("status", "unknown"),
        "missing_requirements": missing,
        "external_effects_ready": ready and not external_missing,
        "external_effects_missing_requirements": external_missing,
        "not_included_in_this_gate": [
            "federated_execution",
            "os_wide_egress_enforcement",
            "financial_settlement_finality",
        ],
    }
