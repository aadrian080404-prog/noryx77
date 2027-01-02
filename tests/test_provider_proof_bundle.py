import pytest
from dataclasses import replace
import hashlib

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.provider_operation_ledger import ProviderOperationLedger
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


from core.provider_resilience import ProviderOutcomeIndeterminate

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
        EXECUTION, EPOCH, provider_outcome, NOW - 2, NOW + 60, b"\x00" * 64,
    )
    receipt = replace(
        unsigned_receipt,
        signature=provider_private.sign(unsigned_receipt.statement()),
    )
    unsigned_attestation = VerifierAttestation(
        VERIFIER, "verifier-key", 3, TASK,
        provider_effect_assessment_digest(receipt), EXECUTION, EPOCH,
        NOW - 2, NOW + 60, True, b"\x00" * 64,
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
    substituted = replace(bundle.provider_receipt, signature=b"\x01" * 64)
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


def _ledger_proof(tmp_path, *, corrupt_verifier_signature=False):
    provider_private = Ed25519PrivateKey.generate()
    verifier_private = Ed25519PrivateKey.generate()
    provider_store = ProviderReceiptTrustStore(
        (ProviderReceiptKey(PROVIDER, "provider-key", 2, _public(provider_private)),),
        clock=lambda: NOW,
    )
    verifier_store = VerifierTrustStore(
        (VerifierKey(VERIFIER, "verifier-key", 3, _public(verifier_private)),),
        clock=lambda: NOW,
    )
    ledger = ProviderOperationLedger(
        str(tmp_path / "provider-ledger.sqlite"),
        provider_receipt_trust_store=provider_store,
        provider_execution_context=lambda _operation_id: (EXECUTION, EPOCH),
        require_provider_receipts=True,
        verifier_attestation_trust_store=verifier_store,
        verifier_task_digest=lambda _operation_id: TASK,
        require_independent_verifier_attestations=True,
    )
    operation = ledger.prepare(
        OPERATION, principal_id="principal-1", capability="payment",
        logical_target="merchant-1", payload={"amount": 42},
    )
    ledger.begin_attempt(OPERATION, PROVIDER)
    receipt = ProviderEffectReceipt(
        PROVIDER, "provider-key", 2, OPERATION, operation.request_digest,
        RESULT, EXECUTION, EPOCH, "applied", NOW - 2, NOW + 60, b"\x00" * 64,
    )
    receipt = replace(receipt, signature=provider_private.sign(receipt.statement()))
    attestation = VerifierAttestation(
        VERIFIER, "verifier-key", 3, TASK,
        provider_effect_assessment_digest(receipt), EXECUTION, EPOCH,
        NOW - 2, NOW + 60, True, b"\x00" * 64,
    )
    signature = verifier_private.sign(attestation.statement())
    if corrupt_verifier_signature:
        signature = b"\x01" * 64
    attestation = replace(attestation, signature=signature)
    return ledger, receipt, attestation


def test_ledger_atomically_persists_provider_receipt_and_independent_attestation(tmp_path):
    ledger, receipt, attestation = _ledger_proof(tmp_path)
    try:
        completed = ledger.finish_with_provider_receipt(
            OPERATION, receipt, expected_result_sha256=RESULT,
            verifier_attestation=attestation,
        )
        assert completed.status == "succeeded"
        provider_envelope = ledger.get_provider_receipt_envelope(OPERATION)
        verifier_envelope = ledger.get_provider_independent_attestation_envelope(OPERATION)
        assert provider_envelope["signature_hex"] == receipt.signature.hex()
        assert verifier_envelope["signature_hex"] == attestation.signature.hex()
        assert ledger.history(OPERATION)[-1]["status"] == "succeeded"
    finally:
        ledger.close()


def test_verifier_envelope_read_rechecks_append_only_receipt_event(tmp_path):
    ledger, receipt, attestation = _ledger_proof(tmp_path)
    try:
        ledger.finish_with_provider_receipt(
            OPERATION, receipt, expected_result_sha256=RESULT,
            verifier_attestation=attestation,
        )
        ledger._db.execute(
            "UPDATE provider_operation_events SET event_digest=? WHERE operation_id=?",
            ("0" * 64, OPERATION),
        )
        with pytest.raises(RuntimeError, match="provider_operation_event_chain_integrity_failure"):
            ledger.get_provider_independent_attestation_envelope(OPERATION)
    finally:
        ledger.close()


def test_invalid_independent_attestation_leaves_no_partial_receipt_commit(tmp_path):
    ledger, receipt, attestation = _ledger_proof(
        tmp_path, corrupt_verifier_signature=True,
    )
    try:
        with pytest.raises(PermissionError, match="independent_provider_effect_verification_failed"):
            ledger.finish_with_provider_receipt(
                OPERATION, receipt, expected_result_sha256=RESULT,
                verifier_attestation=attestation,
            )
        assert ledger.get(OPERATION).status == "dispatched"
        assert ledger.get_provider_receipt_envelope(OPERATION) is None
        assert ledger.get_provider_independent_attestation_envelope(OPERATION) is None
    finally:
        ledger.close()


def _strict_executor(tmp_path, *, invalid_verifier=False):
    from core.canonical_digest import canonical_json_bytes
    from core.provider_resilience import (
        ProviderOutcomeIndeterminate, ProviderReceiptExecutionResult,
        ResilientProviderExecutor,
    )
    from core.provider_router import Provider

    provider_private = Ed25519PrivateKey.generate()
    verifier_private = Ed25519PrivateKey.generate()
    execution_id = "executor-execution-1"
    recovery_epoch = 22
    task_digest = hashlib.sha256(b"executor-task").hexdigest()
    provider_store = ProviderReceiptTrustStore(
        (ProviderReceiptKey(PROVIDER, "provider-key", 4, _public(provider_private)),),
        clock=lambda: NOW,
    )
    verifier_store = VerifierTrustStore(
        (VerifierKey(VERIFIER, "verifier-key", 5, _public(verifier_private)),),
        clock=lambda: NOW,
    )
    ledger = ProviderOperationLedger(
        str(tmp_path / "strict-executor.sqlite"),
        provider_receipt_trust_store=provider_store,
        provider_execution_context=lambda _operation_id: (execution_id, recovery_epoch),
        require_provider_receipts=True,
        verifier_attestation_trust_store=verifier_store,
        verifier_task_digest=lambda _operation_id: task_digest,
        require_independent_verifier_attestations=True,
    )

    def handler(parameters):
        operation_id = parameters["operation_id"]
        payload = parameters["payload"]
        request_digest = hashlib.sha256(canonical_json_bytes({
            "principal_id": "principal-1",
            "capability": "payment",
            "logical_target": "merchant-1",
            "payload": payload,
        })).hexdigest()
        output = {"accepted": True, "amount": payload["amount"]}
        result_digest = hashlib.sha256(canonical_json_bytes(output)).hexdigest()
        unsigned_receipt = ProviderEffectReceipt(
            PROVIDER, "provider-key", 4, operation_id, request_digest,
            result_digest, execution_id, recovery_epoch, "applied",
            NOW - 1, NOW + 60, b"\x00" * 64,
        )
        receipt = replace(
            unsigned_receipt,
            signature=provider_private.sign(unsigned_receipt.statement()),
        )
        unsigned_attestation = VerifierAttestation(
            VERIFIER, "verifier-key", 5, task_digest,
            provider_effect_assessment_digest(receipt), execution_id,
            recovery_epoch, NOW - 1, NOW + 60, True, b"\x00" * 64,
        )
        signature = verifier_private.sign(unsigned_attestation.statement())
        if invalid_verifier:
            signature = b"\x01" * 64
        attestation = replace(unsigned_attestation, signature=signature)
        return ProviderReceiptExecutionResult(output, receipt, attestation)

    executor = ResilientProviderExecutor(operation_ledger=ledger)
    executor.register(Provider(
        PROVIDER, frozenset({"payment"}), handler,
        supports_idempotency_key=True,
    ))
    return executor, ledger


def test_resilient_executor_commits_only_provider_and_independent_verifier_proofs(tmp_path):
    executor, ledger = _strict_executor(tmp_path)
    try:
        result = executor.execute(
            "payment", {"amount": 42}, principal_id="principal-1",
            logical_target="merchant-1", authorize=lambda *_: True,
            operation_id="executor-operation-1",
        )
        assert result.output == {"accepted": True, "amount": 42}
        assert ledger.get("executor-operation-1").status == "succeeded"
        assert ledger.get_provider_receipt_envelope("executor-operation-1") is not None
        assert ledger.get_provider_independent_attestation_envelope(
            "executor-operation-1"
        ) is not None
    finally:
        ledger.close()


def test_resilient_executor_fences_effect_when_independent_proof_is_invalid(tmp_path):
    executor, ledger = _strict_executor(tmp_path, invalid_verifier=True)
    try:
        with pytest.raises(ProviderOutcomeIndeterminate):
            executor.execute(
                "payment", {"amount": 42}, principal_id="principal-1",
                logical_target="merchant-1", authorize=lambda *_: True,
                operation_id="executor-invalid-proof-1",
            )
        assert ledger.get("executor-invalid-proof-1").status == "indeterminate"
        assert ledger.get_provider_receipt_envelope(
            "executor-invalid-proof-1"
        ) is None
        assert ledger.get_provider_independent_attestation_envelope(
            "executor-invalid-proof-1"
        ) is None
    finally:
        ledger.close()
