"""Composite proof gate for independently verified provider effects.

The provider signs its effect receipt; a separately trusted verifier signs an
assessment that is cryptographically bound to that exact receipt. Neither
signature alone is treated as independent proof of settlement or finality.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib

from .canonical_digest import canonical_json_bytes
from .provider_receipt import ProviderEffectReceipt, ProviderReceiptTrustStore
from .verifier_attestation import VerifierAttestation, VerifierTrustStore


_ASSESSMENT_DOMAIN = "noryx7/provider-effect-independent-assessment/v1"


@dataclass(frozen=True, slots=True)
class ProviderEffectProofBundle:
    provider_receipt: ProviderEffectReceipt
    verifier_attestation: VerifierAttestation


def provider_effect_assessment_digest(receipt: ProviderEffectReceipt) -> str:
    """Digest the exact signed provider statement presented to the verifier."""
    if type(receipt) is not ProviderEffectReceipt or not receipt.is_well_formed():
        raise ValueError("invalid_provider_effect_receipt")
    statement = receipt.statement()
    payload = {
        "domain": _ASSESSMENT_DOMAIN,
        "provider_id": receipt.provider_id,
        "key_id": receipt.key_id,
        "key_version": receipt.key_version,
        "operation_id": receipt.operation_id,
        "request_sha256": receipt.request_sha256,
        "result_sha256": receipt.result_sha256,
        "execution_id": receipt.execution_id,
        "recovery_epoch": receipt.recovery_epoch,
        "outcome": receipt.outcome,
        "statement_sha256": hashlib.sha256(statement).hexdigest(),
        "signature_sha256": hashlib.sha256(receipt.signature).hexdigest(),
    }
    return hashlib.sha256(canonical_json_bytes(payload)).hexdigest()


def verify_provider_effect_proof(
    bundle: ProviderEffectProofBundle,
    *,
    provider_trust_store: ProviderReceiptTrustStore,
    verifier_trust_store: VerifierTrustStore,
    provider_id: str,
    operation_id: str,
    request_sha256: str,
    result_sha256: str,
    execution_id: str,
    recovery_epoch: int,
    task_sha256: str,
    expected_outcome: str = "applied",
) -> bool:
    """Require both trusted signatures over one exact provider outcome.

    The verifier's assessments digest is recomputed from the provider receipt,
    including its signature, so a valid verifier attestation cannot be replayed
    against a substituted provider receipt. The two trust stores must be
    provisioned independently by the caller.
    """
    if type(bundle) is not ProviderEffectProofBundle:
        return False
    if (
        type(provider_trust_store) is not ProviderReceiptTrustStore
        or type(verifier_trust_store) is not VerifierTrustStore
        or type(provider_id) is not str or not provider_id.strip()
        or type(operation_id) is not str or not operation_id.strip()
        or type(request_sha256) is not str
        or type(result_sha256) is not str
        or type(execution_id) is not str or not execution_id.strip()
        or type(recovery_epoch) is not int or recovery_epoch < 0
        or type(task_sha256) is not str
        or type(expected_outcome) is not str
        or expected_outcome not in {"applied", "not_applied"}
    ):
        return False
    receipt = bundle.provider_receipt
    attestation = bundle.verifier_attestation
    if (
        type(receipt) is not ProviderEffectReceipt
        or type(attestation) is not VerifierAttestation
        or not receipt.is_well_formed()
        or not attestation.is_well_formed()
        or receipt.outcome != expected_outcome
        or receipt.provider_id != provider_id
        or attestation.verifier_id == provider_id
    ):
        return False
    provider_fingerprint = provider_trust_store.key_fingerprint(
        receipt.provider_id, receipt.key_id, receipt.key_version,
    )
    verifier_fingerprint = verifier_trust_store.key_fingerprint(
        attestation.verifier_id, attestation.key_id, attestation.key_version,
    )
    # Distinct labels and trust-store objects are insufficient if the same
    # Ed25519 public key is provisioned for both supposedly independent roles.
    if (
        provider_fingerprint is None or verifier_fingerprint is None
        or provider_fingerprint == verifier_fingerprint
    ):
        return False
    try:
        assessment_digest = provider_effect_assessment_digest(receipt)
    except (TypeError, ValueError):
        return False
    return (
        provider_trust_store.verify(
            receipt,
            provider_id=provider_id,
            operation_id=operation_id,
            request_sha256=request_sha256,
            result_sha256=result_sha256,
            execution_id=execution_id,
            recovery_epoch=recovery_epoch,
            outcome=expected_outcome,
        )
        and verifier_trust_store.verify(
            attestation,
            task_sha256=task_sha256,
            assessments_sha256=assessment_digest,
            execution_id=execution_id,
            recovery_epoch=recovery_epoch,
        )
    )
