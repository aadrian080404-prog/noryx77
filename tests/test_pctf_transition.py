import copy
import json
from pathlib import Path

import pytest

from core.canonical_digest import canonical_sha256
from core.pctf_transition import (
    validate_intent,
    validate_receipt,
    validate_transition_pair,
)


def make_intent():
    return {
        "protocol": "noryx7.pctf.v1",
        "kind": "intent",
        "transition_id": "transition-1",
        "idempotency_key": "idem-1",
        "principal": {
            "principal_id": "principal-1",
            "proof_ref": "proof-1",
            "proof_digest": "a" * 64,
        },
        "task": {"task_id": "task-1", "execution_id": "exec-1", "step_id": "step-1"},
        "action": {
            "capability_id": "capability-1",
            "capability_version": "v1",
            "effect_class": "idempotent",
            "parameters_digest": "b" * 64,
        },
        "policy": {
            "policy_id": "policy-1",
            "revision": 2,
            "decision_ref": "decision-1",
            "decision_digest": "c" * 64,
        },
        "recovery": {"controller_id": "recovery-1", "epoch": 4, "fencing_token": "fence-4"},
        "data": {"classification": "confidential", "residency": "eu", "retention_class": "standard"},
        "expected": {"pre_state_digest": "d" * 64, "postcondition_ref": "postcondition-1"},
        "created_at": 100,
        "expires_at": 200,
    }


def make_receipt(intent, **overrides):
    receipt = {
        "protocol": "noryx7.pctf.v1",
        "kind": "receipt",
        "transition_id": intent["transition_id"],
        "intent_digest": canonical_sha256(intent),
        "status": "committed",
        "authorities": [],
        "observation": {"outcome": "applied", "evidence_digest": "e" * 64},
        "verification": {
            "verdict": "accepted",
            "verifier_id": "verifier-1",
            "verifier_version": "v1",
            "evidence_digest": "f" * 64,
            "policy_revision": 2,
            "attestation_ref": "attestation-1",
        },
        "commit": {
            "state": "committed",
            "journal_id": "journal-1",
            "sequence": 1,
            "commit_digest": "1" * 64,
            "memory_projection": "pending",
        },
        "issued_at": 150,
        "signer": {"authority_id": "receipt-authority", "revision": 1, "evidence_digest": "2" * 64},
        "signature": "opaque-signature-reference",
    }
    receipt.update(overrides)
    return receipt


def test_valid_intent_receipt_pair_is_bound_by_canonical_digest():
    intent = make_intent()
    receipt = make_receipt(intent)
    assert validate_intent(intent) is intent
    assert validate_receipt(receipt) is receipt
    assert validate_transition_pair(intent, receipt) == canonical_sha256(intent)


def test_pair_rejects_substituted_intent_even_when_transition_id_is_same():
    intent = make_intent()
    receipt = make_receipt(intent)
    changed = copy.deepcopy(intent)
    changed["action"]["parameters_digest"] = "9" * 64
    with pytest.raises(ValueError, match="pctf_intent_digest_mismatch"):
        validate_transition_pair(changed, receipt)


def test_pair_rejects_transition_id_mismatch():
    intent = make_intent()
    receipt = make_receipt(intent)
    receipt["transition_id"] = "other-transition"
    with pytest.raises(ValueError, match="pctf_transition_id_mismatch"):
        validate_transition_pair(intent, receipt)


@pytest.mark.parametrize(
    "status,outcome,verdict,commit_state,extra",
    [
        ("committed", "unknown", "accepted", "committed", {"sequence": 1, "commit_digest": "3" * 64}),
        ("committed", "applied", "not_run", "committed", {"sequence": 1, "commit_digest": "3" * 64}),
        ("indeterminate", "applied", "accepted", "not_committed", {}),
        ("denied", "not_dispatched", "not_run", "committed", {}),
        ("dispatched", "not_dispatched", "not_run", "not_committed", {}),
        ("verified", "applied", "accepted", "committed", {}),
    ],
)
def test_receipt_rejects_inconsistent_lifecycle(status, outcome, verdict, commit_state, extra):
    intent = make_intent()
    receipt = make_receipt(intent)
    receipt["status"] = status
    receipt["observation"]["outcome"] = outcome
    receipt["verification"]["verdict"] = verdict
    receipt["commit"]["state"] = commit_state
    receipt["commit"].pop("sequence", None)
    receipt["commit"].pop("commit_digest", None)
    receipt["commit"].update(extra)
    with pytest.raises(ValueError, match="pctf_"):
        validate_receipt(receipt)


def test_committed_receipt_requires_complete_journal_proof():
    intent = make_intent()
    receipt = make_receipt(intent)
    receipt["commit"].pop("commit_digest")
    with pytest.raises(ValueError, match="pctf_committed_receipt_proof_incomplete"):
        validate_receipt(receipt)


def test_indeterminate_receipt_cannot_claim_applied_effect_or_commit():
    intent = make_intent()
    receipt = make_receipt(intent)
    receipt["status"] = "indeterminate"
    receipt["observation"]["outcome"] = "unknown"
    receipt["commit"]["state"] = "unknown"
    assert validate_receipt(receipt) is receipt


def test_unknown_fields_fail_closed():
    intent = make_intent()
    intent["unrecognized"] = True
    with pytest.raises(ValueError, match="pctf_intent_unknown_field"):
        validate_intent(intent)


def test_boolean_is_not_accepted_as_revision_or_timestamp():
    intent = make_intent()
    intent["created_at"] = True
    with pytest.raises(ValueError, match="pctf_created_at_invalid"):
        validate_intent(intent)


def test_intent_expiry_must_follow_creation():
    intent = make_intent()
    intent["expires_at"] = intent["created_at"]
    with pytest.raises(ValueError, match="pctf_intent_expiry_not_after_creation"):
        validate_intent(intent)


def test_provider_receipt_reference_requires_digest():
    intent = make_intent()
    receipt = make_receipt(intent)
    receipt["observation"]["provider_receipt_ref"] = "provider-receipt-1"
    with pytest.raises(ValueError, match="pctf_provider_receipt_reference_incomplete"):
        validate_receipt(receipt)


def test_signature_accepts_schema_maximum_length():
    intent = make_intent()
    receipt = make_receipt(intent)
    receipt["signature"] = "s" * 2048
    assert validate_receipt(receipt) is receipt


def test_signature_rejects_value_over_schema_maximum_length():
    intent = make_intent()
    receipt = make_receipt(intent)
    receipt["signature"] = "s" * 2049
    with pytest.raises(ValueError, match="pctf_signature_invalid"):
        validate_receipt(receipt)


@pytest.mark.parametrize(
    "path",
    [
        ("action", "effect_class"),
        ("data", "classification"),
    ],
)
def test_intent_rejects_non_string_enum_values_as_validation_errors(path):
    intent = make_intent()
    intent[path[0]][path[1]] = []
    with pytest.raises(ValueError, match="pctf_"):
        validate_intent(intent)


@pytest.mark.parametrize(
    "path",
    [
        ("", "status"),
        ("observation", "outcome"),
        ("verification", "verdict"),
        ("commit", "state"),
        ("commit", "memory_projection"),
    ],
)
def test_receipt_rejects_non_string_enum_values_as_validation_errors(path):
    intent = make_intent()
    receipt = make_receipt(intent)
    target = receipt if not path[0] else receipt[path[0]]
    target[path[1]] = []
    with pytest.raises(ValueError, match="pctf_"):
        validate_receipt(receipt)


def test_published_valid_vectors_satisfy_semantic_validator():
    vector_path = (
        Path(__file__).resolve().parents[1]
        / "architecture" / "schemas" / "pctf-transition-v1-vectors.json"
    )
    vectors = json.loads(vector_path.read_text(encoding="utf-8"))
    assert validate_intent(vectors["valid_intent"]) is vectors["valid_intent"]
    assert validate_receipt(
        vectors["valid_indeterminate_receipt"]
    ) is vectors["valid_indeterminate_receipt"]

@pytest.mark.parametrize(
    "case_name,envelope_name,expected_error",
    [
        (
            "intent_expired_before_creation",
            "valid_intent",
            "pctf_intent_expiry_not_after_creation",
        ),
        (
            "committed_without_accepted_verdict",
            "valid_indeterminate_receipt",
            "pctf_committed_receipt_inconsistent",
        ),
        (
            "indeterminate_claims_applied",
            "valid_indeterminate_receipt",
            "pctf_indeterminate_receipt_inconsistent",
        ),
    ],
)
def test_published_negative_vectors_are_rejected_by_semantic_validator(
    case_name, envelope_name, expected_error
):
    vector_path = (
        Path(__file__).resolve().parents[1]
        / "architecture" / "schemas" / "pctf-transition-v1-vectors.json"
    )
    vectors = json.loads(vector_path.read_text(encoding="utf-8"))
    case = next(item for item in vectors["negative_cases"] if item["name"] == case_name)
    envelope = copy.deepcopy(vectors[envelope_name])
    for key, value in case["mutation"].items():
        if isinstance(value, dict) and isinstance(envelope.get(key), dict):
            envelope[key].update(value)
        else:
            envelope[key] = value

    validator = validate_intent if envelope_name == "valid_intent" else validate_receipt
    with pytest.raises(ValueError, match=expected_error):
        validator(envelope)

