from dataclasses import replace
import hashlib

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.provider_receipt import (
    ProviderEffectReceipt, ProviderReceiptKey, ProviderReceiptTrustStore,
)
from core.provider_proof_bundle import (
    ProviderEffectProofBundle, provider_effect_assessment_digest,
    verify_provider_effect_proof,
)
from core.verifier_attestation import (
    VerifierAttestation, VerifierKey, VerifierTrustStore,
)


NOW = 1_800_000_000
PROVIDER = "payments-east"
VERIFIER = "independent-audit-west"
OPERATION = "operation-991"
EXECUTION = "execution-991"
EPOCH = 14
TASK = hashlib.sha256(b"task").hexdigest()
REQUEST = hashlib.sha256(b"request").hexdigest()
RESULT = hashlib.sha256(b"result").hexdigest()


def _public(private):
    return private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )


def _bundle(*, provider_outcome="applied"):
    provider_private = Ed25519PrivateKey.generate()
    verifier_private = Ed25519PrivateKey.generate()
    unsigned_receipt = ProviderEffectReceipt(
        PROVIDER, "provider-key", 2, OPERATION, REQUEST, RESULT,
        EXECUTION, EPOCH, provider_outcome, NOW - 2, NOW + 60, b"\\x00" * 64,
    )
    receipt = replace(
        unsigned_receipt,
        signature=provider_private.sign(unsigned_receipt.statement()),
    )
    unsigned_attestation = VerifierAttestation(
        VERIFIER, "verifier-key", 3, TASK,
        provider_effect_assessment_digest(receipt), EXECUTION, EPOCH,
        NOW - 2, NOW + 60, True, b"\\x00" * 64,
    )
    attestation = replace(
        unsigned_attestation,
        signature=verifier_private.sign(unsigned_attestation.statement()),
    )
    provider_store = ProviderReceiptTrustStore(
        (ProviderReceiptKey(PROVIDER, "provider-key", 2, _public(provider_private)),),
        clock=lambda: NOW,
    )
    verifier_store = VerifierTrustStore(
        (VerifierKey(VERIFIER, "verifier-key", 3, _public(verifier_private)),),
        clock=lambda: NOW,
    )
    return ProviderEffectProofBundle(receipt, attestation), provider_store, verifier_store


def _verify(bundle, provider_store, verifier_store, **overrides):
    expected = {
        "provider_id": PROVIDER,
        "operation_id": OPERATION,
        "request_sha256": REQUEST,
        "result_sha256": RESULT,
        "execution_id": EXECUTION,
        "recovery_epoch": EPOCH,
        "task_sha256": TASK,
    }
    expected.update(overrides)
    return verify_provider_effect_proof(
        bundle, provider_trust_store=provider_store,
        verifier_trust_store=verifier_store, **expected,
    )


def test_composite_proof_requires_both_independent_signatures():
    bundle, provider_store, verifier_store = _bundle()
    assert _verify(bundle, provider_store, verifier_store)


def test_verifier_attestation_is_bound_to_exact_provider_receipt_signature():
    bundle, provider_store, verifier_store = _bundle()
    substituted = replace(bundle.provider_receipt, signature=b"\\x01" * 64)
    assert not _verify(
        replace(bundle, provider_receipt=substituted),
        provider_store, verifier_store,
    )


def test_composite_proof_rejects_context_substitution_and_provider_identity_reuse():
    bundle, provider_store, verifier_store = _bundle()
    assert not _verify(bundle, provider_store, verifier_store, execution_id="other-execution")
    assert not _verify(bundle, provider_store, verifier_store, task_sha256="a" * 64)
    assert not _verify(bundle, provider_store, verifier_store, provider_id=VERIFIER)


def test_independent_assessment_cannot_certify_provider_not_applied_receipt():
    bundle, provider_store, verifier_store = _bundle(provider_outcome="not_applied")
    assert not _verify(bundle, provider_store, verifier_store)


def test_composite_proof_rejects_wrong_result_digest():
    bundle, provider_store, verifier_store = _bundle()
    assert not _verify(
        bundle, provider_store, verifier_store,
        result_sha256=hashlib.sha256(b"substituted").hexdigest(),
    )
