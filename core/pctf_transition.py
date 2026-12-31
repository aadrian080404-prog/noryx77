"""Fail-closed semantic validation for PCTF v1 transition envelopes.

This module validates the relationship between an intent and a receipt. It is
not a signature verifier, authority resolver, provider adapter, or journal.
Those checks remain mandatory at the composition boundary.
"""
from __future__ import annotations

import re
from typing import Any

from .canonical_digest import canonical_sha256


_PROTOCOL = "noryx7.pctf.v1"
_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_IDENTIFIER = re.compile(r"^[^\x00-\x1f]{1,256}$")
_INTENT_REQUIRED = {
    "protocol", "kind", "transition_id", "idempotency_key", "principal",
    "task", "action", "policy", "recovery", "data", "expected",
    "created_at", "expires_at",
}
_RECEIPT_REQUIRED = {
    "protocol", "kind", "transition_id", "intent_digest", "status",
    "authorities", "observation", "verification", "commit", "issued_at",
    "signer", "signature",
}
_STATUSES = {
    "denied", "expired", "cancelled", "dispatched", "observed", "verified",
    "committed", "indeterminate", "conflict", "quarantined",
    "compensation_required",
}
_OBSERVATIONS = {"not_dispatched", "applied", "not_applied", "unknown"}
_VERDICTS = {"not_run", "accepted", "rejected", "inconclusive"}
_COMMIT_STATES = {"not_committed", "committed", "unknown"}


def _object(value: Any, name: str) -> dict:
    if type(value) is not dict:
        raise ValueError(f"pctf_{name}_object_required")
    return value


def _keys(value: dict, required: set[str], allowed: set[str], name: str) -> None:
    if not required.issubset(value):
        raise ValueError(f"pctf_{name}_required_field_missing")
    if not set(value).issubset(allowed):
        raise ValueError(f"pctf_{name}_unknown_field")


def _identifier(value: Any, name: str) -> None:
    if type(value) is not str or _IDENTIFIER.fullmatch(value) is None:
        raise ValueError(f"pctf_{name}_invalid")


def _digest(value: Any, name: str) -> None:
    if type(value) is not str or _DIGEST.fullmatch(value) is None:
        raise ValueError(f"pctf_{name}_invalid")


def _revision(value: Any, name: str, *, minimum: int = 0) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"pctf_{name}_invalid")


def _authority(value: Any, name: str) -> None:
    item = _object(value, name)
    _keys(
        item,
        {"authority_id", "revision", "evidence_digest"},
        {"authority_id", "revision", "evidence_digest", "key_id", "key_version"},
        name,
    )
    _identifier(item["authority_id"], f"{name}_id")
    _revision(item["revision"], f"{name}_revision")
    _digest(item["evidence_digest"], f"{name}_evidence_digest")
    if "key_id" in item:
        _identifier(item["key_id"], f"{name}_key_id")
    if "key_version" in item:
        _revision(item["key_version"], f"{name}_key_version", minimum=1)


def validate_intent(intent: Any) -> dict:
    """Validate the PCTF intent envelope's security-relevant structure."""
    item = _object(intent, "intent")
    _keys(item, _INTENT_REQUIRED, _INTENT_REQUIRED, "intent")
    if item["protocol"] != _PROTOCOL or item["kind"] != "intent":
        raise ValueError("pctf_intent_protocol_or_kind_invalid")
    for field in ("transition_id", "idempotency_key"):
        _identifier(item[field], field)

    principal = _object(item["principal"], "principal")
    _keys(principal, {"principal_id", "proof_ref", "proof_digest"},
          {"principal_id", "proof_ref", "proof_digest", "key_id", "key_version"}, "principal")
    _identifier(principal["principal_id"], "principal_id")
    _identifier(principal["proof_ref"], "principal_proof_ref")
    _digest(principal["proof_digest"], "principal_proof_digest")
    if "key_id" in principal:
        _identifier(principal["key_id"], "principal_key_id")
    if "key_version" in principal:
        _revision(principal["key_version"], "principal_key_version", minimum=1)

    task = _object(item["task"], "task")
    _keys(task, {"task_id", "execution_id", "step_id"},
          {"task_id", "execution_id", "step_id", "worker_id", "worker_envelope_digest"}, "task")
    for field in ("task_id", "execution_id", "step_id"):
        _identifier(task[field], field)
    if "worker_id" in task:
        _identifier(task["worker_id"], "worker_id")
    if "worker_envelope_digest" in task:
        _digest(task["worker_envelope_digest"], "worker_envelope_digest")

    action = _object(item["action"], "action")
    _keys(action, {"capability_id", "capability_version", "effect_class", "parameters_digest"},
          {"capability_id", "capability_version", "effect_class", "parameters_digest",
           "provider_operation_id"}, "action")
    for field in ("capability_id", "capability_version"):
        _identifier(action[field], field)
    if action["effect_class"] not in {"pure", "idempotent", "non_idempotent", "unknown"}:
        raise ValueError("pctf_effect_class_invalid")
    _digest(action["parameters_digest"], "parameters_digest")
    if "provider_operation_id" in action:
        _identifier(action["provider_operation_id"], "provider_operation_id")

    policy = _object(item["policy"], "policy")
    _keys(policy, {"policy_id", "revision", "decision_ref", "decision_digest"},
          {"policy_id", "revision", "decision_ref", "decision_digest"}, "policy")
    _identifier(policy["policy_id"], "policy_id")
    _revision(policy["revision"], "policy_revision")
    _identifier(policy["decision_ref"], "policy_decision_ref")
    _digest(policy["decision_digest"], "policy_decision_digest")

    recovery = _object(item["recovery"], "recovery")
    _keys(recovery, {"controller_id", "epoch"}, {"controller_id", "epoch", "fencing_token"}, "recovery")
    _identifier(recovery["controller_id"], "recovery_controller_id")
    _revision(recovery["epoch"], "recovery_epoch")
    if "fencing_token" in recovery:
        _identifier(recovery["fencing_token"], "fencing_token")

    data = _object(item["data"], "data")
    _keys(data, {"classification", "residency", "retention_class"},
          {"classification", "residency", "retention_class", "payload_ref"}, "data")
    if data["classification"] not in {"public", "internal", "confidential", "restricted"}:
        raise ValueError("pctf_data_classification_invalid")
    for field in ("residency", "retention_class"):
        _identifier(data[field], f"data_{field}")
    if "payload_ref" in data:
        _identifier(data["payload_ref"], "data_payload_ref")

    expected = _object(item["expected"], "expected")
    _keys(expected, {"pre_state_digest", "postcondition_ref"},
          {"pre_state_digest", "postcondition_ref"}, "expected")
    _digest(expected["pre_state_digest"], "pre_state_digest")
    _identifier(expected["postcondition_ref"], "postcondition_ref")

    _revision(item["created_at"], "created_at")
    _revision(item["expires_at"], "expires_at")
    if item["expires_at"] <= item["created_at"]:
        raise ValueError("pctf_intent_expiry_not_after_creation")
    return item


def _signature(value: Any) -> None:
    """Validate the opaque signature field against the PCTF schema bound."""
    if type(value) is not str or not 1 <= len(value) <= 2048:
        raise ValueError("pctf_signature_invalid")


def validate_receipt(receipt: Any) -> dict:
    """Validate receipt structure and status-local invariants."""
    item = _object(receipt, "receipt")
    _keys(item, _RECEIPT_REQUIRED, _RECEIPT_REQUIRED, "receipt")
    if item["protocol"] != _PROTOCOL or item["kind"] != "receipt":
        raise ValueError("pctf_receipt_protocol_or_kind_invalid")
    _identifier(item["transition_id"], "transition_id")
    _digest(item["intent_digest"], "intent_digest")
    if item["status"] not in _STATUSES:
        raise ValueError("pctf_receipt_status_invalid")
    if type(item["authorities"]) is not list or len(item["authorities"]) > 64:
        raise ValueError("pctf_receipt_authorities_invalid")
    for authority in item["authorities"]:
        _authority(authority, "receipt_authority")

    observation = _object(item["observation"], "observation")
    _keys(observation, {"outcome", "evidence_digest"},
          {"outcome", "evidence_digest", "provider_receipt_ref", "provider_receipt_digest"},
          "observation")
    if observation["outcome"] not in _OBSERVATIONS:
        raise ValueError("pctf_observation_outcome_invalid")
    _digest(observation["evidence_digest"], "observation_evidence_digest")
    if "provider_receipt_ref" in observation:
        _identifier(observation["provider_receipt_ref"], "provider_receipt_ref")
    if "provider_receipt_digest" in observation:
        _digest(observation["provider_receipt_digest"], "provider_receipt_digest")
    if ("provider_receipt_ref" in observation) != ("provider_receipt_digest" in observation):
        raise ValueError("pctf_provider_receipt_reference_incomplete")

    verification = _object(item["verification"], "verification")
    _keys(verification, {"verdict", "verifier_id", "verifier_version", "evidence_digest", "policy_revision"},
          {"verdict", "verifier_id", "verifier_version", "evidence_digest", "policy_revision",
           "attestation_ref"}, "verification")
    if verification["verdict"] not in _VERDICTS:
        raise ValueError("pctf_verification_verdict_invalid")
    for field in ("verifier_id", "verifier_version"):
        _identifier(verification[field], field)
    _digest(verification["evidence_digest"], "verification_evidence_digest")
    _revision(verification["policy_revision"], "verification_policy_revision")
    if "attestation_ref" in verification:
        _identifier(verification["attestation_ref"], "verification_attestation_ref")

    commit = _object(item["commit"], "commit")
    _keys(commit, {"state", "journal_id"},
          {"state", "journal_id", "sequence", "commit_digest", "memory_projection"}, "commit")
    if commit["state"] not in _COMMIT_STATES:
        raise ValueError("pctf_commit_state_invalid")
    _identifier(commit["journal_id"], "journal_id")
    if "sequence" in commit:
        _revision(commit["sequence"], "commit_sequence", minimum=1)
    if "commit_digest" in commit:
        _digest(commit["commit_digest"], "commit_digest")
    if "memory_projection" in commit and commit["memory_projection"] not in {
        "not_applicable", "pending", "projected", "failed"
    }:
        raise ValueError("pctf_memory_projection_invalid")

    _revision(item["issued_at"], "issued_at")
    _authority(item["signer"], "signer")
    _signature(item["signature"])

    status = item["status"]
    outcome = observation["outcome"]
    verdict = verification["verdict"]
    commit_state = commit["state"]

    if status == "committed":
        if outcome != "applied" or verdict != "accepted" or commit_state != "committed":
            raise ValueError("pctf_committed_receipt_inconsistent")
        if "sequence" not in commit or "commit_digest" not in commit:
            raise ValueError("pctf_committed_receipt_proof_incomplete")
    elif status == "verified":
        if verdict != "accepted" or commit_state == "committed":
            raise ValueError("pctf_verified_receipt_inconsistent")
    elif status == "indeterminate":
        if outcome != "unknown" or commit_state == "committed":
            raise ValueError("pctf_indeterminate_receipt_inconsistent")
    elif status in {"denied", "expired", "cancelled"}:
        if outcome != "not_dispatched" or commit_state != "not_committed":
            raise ValueError("pctf_pre_dispatch_receipt_inconsistent")
    elif status == "dispatched":
        if outcome == "not_dispatched" or commit_state == "committed":
            raise ValueError("pctf_dispatched_receipt_inconsistent")
    elif status == "observed":
        if outcome == "not_dispatched" or commit_state == "committed":
            raise ValueError("pctf_observed_receipt_inconsistent")
    elif status in {"conflict", "quarantined", "compensation_required"}:
        if commit_state == "committed":
            raise ValueError("pctf_exception_receipt_must_not_commit")
    return item


def validate_transition_pair(intent: Any, receipt: Any) -> str:
    """Validate intent/receipt binding and return the canonical intent digest.

    Cryptographic signature verification and authority resolution are purposely
    not implied by this function; callers must perform them separately.
    """
    checked_intent = validate_intent(intent)
    checked_receipt = validate_receipt(receipt)
    if checked_intent["transition_id"] != checked_receipt["transition_id"]:
        raise ValueError("pctf_transition_id_mismatch")
    digest = canonical_sha256(checked_intent)
    if checked_receipt["intent_digest"] != digest:
        raise ValueError("pctf_intent_digest_mismatch")
    return digest
