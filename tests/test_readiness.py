import pytest
from core.readiness import evaluate_protected_local_readiness
from fastapi.testclient import TestClient
from web import app as web_app


def _ready_health():
    local = {
        "worker_envelope_required": True,
        "authorization_authority_configured": True,
        "authorization_authority_registry_bound": True,
        "user_action_approval_required": True,
        "user_action_approval_resolver_configured": True,
        "recovery_state_persistent": True,
        "agent_dispatch_protected": True,
        "agent_canonical_worker_dispatch_configured": True,
        "agent_fabric_single_instance_bound": True,
        "skill_qualification_configured": True,
        "state_journal_persistent": True,
        "state_journal_encrypted": True,
        "state_journal_key_lifecycle_configured": True,
        "memory_persistent": True,
        "memory_persistence_required": True,
        "memory_encrypted": True,
        "memory_key_lifecycle_configured": True,
        "independent_verifier_configured": True,
        "protected_commit_verification_configured": True,
    }
    external = {
        "durable_execution_lease_dispatch_bound": True,
        "provider_fencing_enforced_at_effect_recipient": True,
        "provider_recovery_atomic_commit": True,
        "financial_settlement_finality_attested": True,
        "provider_executor_configured": True,
        "provider_operation_ledger_configured": True,
        "provider_receipts_required": True,
        "independent_provider_verifier_attestations_required": True,
        "strict_provider_evidence_configured": True,
        "network_evidence_authenticator_configured": True,
        "network_evidence_context_provider_configured": True,
        "network_evidence_replay_guard_configured": True,
        "network_evidence_clock_trusted": True,
        "network_continuity_admission_enforced": True,
        "egress_resolver_provenance_authenticated": True,
        "os_egress_enforcement_attested": True,
    }
    return {
        "status": "ok",
        "identity_mode": "proof_bound_principal",
        "principal_proof_authority_configured": True,
        "principal_proof_authority_durable": True,
        "protected_profile_enabled": True,
        "security_status": "protected",
        "security_posture": {**local, **external},
    }


def test_protected_local_readiness_requires_every_gate():
    health = _ready_health()
    report = evaluate_protected_local_readiness(health)
    assert report["ready"] is True
    assert report["status"] == "ready"
    assert report["external_effects_ready"] is True


def test_bootstrap_or_untrusted_gateway_is_never_release_ready():
    health = _ready_health()
    health["identity_mode"] = "untrusted_client_label"
    health["principal_proof_authority_durable"] = False
    health["protected_profile_enabled"] = False
    health["security_status"] = "unprotected"

    report = evaluate_protected_local_readiness(health)
    assert report["ready"] is False
    assert "identity_mode" in report["missing_requirements"]
    assert "principal_proof_authority_durable" in report["missing_requirements"]
    assert "protected_profile_enabled" in report["missing_requirements"]


def test_structural_output_check_without_independent_verifier_is_not_ready():
    health = _ready_health()
    health["security_posture"]["independent_verifier_configured"] = False
    health["security_posture"]["protected_commit_verification_configured"] = False

    report = evaluate_protected_local_readiness(health)
    assert report["ready"] is False
    assert "independent_verifier_configured" in report["missing_requirements"]
    assert "protected_commit_verification_configured" in report["missing_requirements"]


def test_local_readiness_does_not_claim_external_effect_readiness():
    health = _ready_health()
    health["security_posture"]["provider_receipts_required"] = False
    health["security_posture"]["strict_provider_evidence_configured"] = False

    report = evaluate_protected_local_readiness(health)
    assert report["ready"] is True
    assert report["external_effects_ready"] is False
    assert "provider_receipts_required" in report["external_effects_missing_requirements"]



def test_external_effect_readiness_requires_recipient_fencing_and_finality():
    health = _ready_health()
    health["security_posture"]["provider_fencing_enforced_at_effect_recipient"] = False
    health["security_posture"]["financial_settlement_finality_attested"] = False

    report = evaluate_protected_local_readiness(health)
    assert report["ready"] is True
    assert report["external_effects_ready"] is False
    assert "provider_fencing_enforced_at_effect_recipient" in report["external_effects_missing_requirements"]
    assert "financial_settlement_finality_attested" in report["external_effects_missing_requirements"]


def test_missing_or_malformed_posture_fails_closed():
    report = evaluate_protected_local_readiness({"status": "ok"})
    assert report["ready"] is False
    assert "security_status" in report["missing_requirements"]
    assert "worker_envelope_required" in report["missing_requirements"]


def test_ready_http_endpoint_returns_success_only_for_complete_local_profile(monkeypatch):
    class Gateway:
        def health(self):
            return _ready_health()

    monkeypatch.setattr(web_app, "get_gateway", lambda: Gateway())
    response = TestClient(web_app.app).get("/ready")
    assert response.status_code == 200
    assert response.json()["ready"] is True
    assert response.json()["external_effects_ready"] is True

def test_ready_endpoint_fails_closed_for_live_but_unprotected_gateway(monkeypatch):
    health = _ready_health()
    health["identity_mode"] = "untrusted_client_label"
    health["principal_proof_authority_configured"] = False
    health["principal_proof_authority_durable"] = False
    health["protected_profile_enabled"] = False
    health["security_status"] = "unprotected"

    class Gateway:
        def health(self):
            return health

    monkeypatch.setattr(web_app, "get_gateway", lambda: Gateway())
    response = TestClient(web_app.app).get("/ready")

    assert response.status_code == 503
    assert response.json()["ready"] is False
    assert response.json()["liveness_status"] == "ok"
    assert response.json()["external_effects_ready"] is False
    assert "identity_mode" in response.json()["missing_requirements"]


@pytest.mark.parametrize(
    "field",
    [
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
    ],
)
def test_each_external_effect_gate_is_required_without_blocking_local_readiness(field):
    health = _ready_health()
    health["security_posture"][field] = False

    report = evaluate_protected_local_readiness(health)

    assert report["ready"] is True
    assert report["external_effects_ready"] is False
    assert field in report["external_effects_missing_requirements"]



def test_readiness_scope_does_not_exclude_controls_that_are_external_effect_gates():
    health = _ready_health()
    report = evaluate_protected_local_readiness(health)

    assert "os_wide_egress_enforcement" not in report["not_included_in_this_gate"]
    assert "financial_settlement_finality" not in report["not_included_in_this_gate"]
    assert "federated_execution" in report["not_included_in_this_gate"]
    assert report["external_effects_ready"] is True
