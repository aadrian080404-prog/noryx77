from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.hypersynth import Hypersynth
from core.provider_operation_ledger import ProviderOperationLedger
from core.provider_receipt import ProviderReceiptKey, ProviderReceiptTrustStore
from core.verifier_attestation import VerifierKey, VerifierTrustStore


def _provider_trust_store():
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return ProviderReceiptTrustStore((
        ProviderReceiptKey("provider-a", "provider-key", 1, public_key),
    ))


def _verifier_trust_store():
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return VerifierTrustStore((
        VerifierKey("verifier-a", "verifier-key", 1, public_key),
    ))


def _tool_executor(ledger):
    return SimpleNamespace(
        provider_executor=SimpleNamespace(operation_ledger=ledger),
    )


def test_protected_provider_evidence_gate_exempts_pure_capabilities():
    Hypersynth._require_strict_worker_provider_evidence(None, "pure")


def test_protected_provider_evidence_gate_rejects_missing_ledger():
    with pytest.raises(ValueError, match="worker_provider_operation_ledger_required"):
        Hypersynth._require_strict_worker_provider_evidence(
            SimpleNamespace(provider_executor=None), "non_idempotent",
        )


def test_protected_provider_evidence_gate_rejects_receipt_policy_disabled(tmp_path):
    ledger = ProviderOperationLedger(str(tmp_path / "plain.sqlite"))
    try:
        with pytest.raises(ValueError, match="worker_provider_receipts_required"):
            Hypersynth._require_strict_worker_provider_evidence(
                _tool_executor(ledger), "non_idempotent",
            )
    finally:
        ledger.close()


def test_protected_provider_evidence_gate_rejects_missing_independent_verifier(tmp_path):
    ledger = ProviderOperationLedger(
        str(tmp_path / "receipt-only.sqlite"),
        provider_receipt_trust_store=_provider_trust_store(),
        provider_execution_context=lambda _operation_id: ("execution-1", 1),
        require_provider_receipts=True,
    )
    try:
        with pytest.raises(
            ValueError,
            match="worker_independent_verifier_attestations_required",
        ):
            Hypersynth._require_strict_worker_provider_evidence(
                _tool_executor(ledger), "non_idempotent",
            )
    finally:
        ledger.close()


def test_protected_provider_evidence_gate_accepts_receipt_and_distinct_verifier_policies(tmp_path):
    ledger = ProviderOperationLedger(
        str(tmp_path / "strict.sqlite"),
        provider_receipt_trust_store=_provider_trust_store(),
        provider_execution_context=lambda _operation_id: ("execution-1", 1),
        require_provider_receipts=True,
        verifier_attestation_trust_store=_verifier_trust_store(),
        verifier_task_digest=lambda _execution_id: "a" * 64,
        require_independent_verifier_attestations=True,
    )
    try:
        Hypersynth._require_strict_worker_provider_evidence(
            _tool_executor(ledger), "non_idempotent",
        )
    finally:
        ledger.close()
