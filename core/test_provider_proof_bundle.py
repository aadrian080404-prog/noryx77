"""Adversarial tests for provider-effect proof composition."""
from __future__ import annotations

import unittest
from dataclasses import replace

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .provider_proof_bundle import (
    ProviderEffectProofBundle,
    provider_effect_assessment_digest,
    verify_provider_effect_proof,
)
from .provider_receipt import (
    ProviderEffectReceipt,
    ProviderReceiptKey,
    ProviderReceiptTrustStore,
)
from .verifier_attestation import (
    VerifierAttestation,
    VerifierKey,
    VerifierTrustStore,
)


def _public_bytes(key: Ed25519PrivateKey) -> bytes:
    return key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )


class ProviderEffectProofBundleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.provider_key = Ed25519PrivateKey.generate()
        self.verifier_key = Ed25519PrivateKey.generate()
        self.provider_id = "provider-a"
        self.verifier_id = "verifier-independent"
        self.operation_id = "operation-001"
        self.execution_id = "execution-001"
        self.recovery_epoch = 7
        self.request_digest = "1" * 64
        self.result_digest = "2" * 64
        self.task_digest = "3" * 64
        self.now = 1_000

        self.provider_store = ProviderReceiptTrustStore(
            (ProviderReceiptKey(
                self.provider_id, "provider-key", 1, _public_bytes(self.provider_key),
            ),),
            clock=lambda: self.now,
        )
        self.verifier_store = VerifierTrustStore(
            (VerifierKey(
                self.verifier_id, "verifier-key", 1, _public_bytes(self.verifier_key),
            ),),
            clock=lambda: self.now,
        )

        unsigned_receipt = ProviderEffectReceipt(
            provider_id=self.provider_id,
            key_id="provider-key",
            key_version=1,
            operation_id=self.operation_id,
            request_sha256=self.request_digest,
            result_sha256=self.result_digest,
            execution_id=self.execution_id,
            recovery_epoch=self.recovery_epoch,
            outcome="applied",
            issued_at=990,
            expires_at=1_010,
            signature=b"\x00" * 64,
        )
        self.receipt = replace(
            unsigned_receipt,
            signature=self.provider_key.sign(unsigned_receipt.statement()),
        )

        assessment_digest = provider_effect_assessment_digest(self.receipt)
        unsigned_attestation = VerifierAttestation(
            verifier_id=self.verifier_id,
            key_id="verifier-key",
            key_version=1,
            task_sha256=self.task_digest,
            assessments_sha256=assessment_digest,
            execution_id=self.execution_id,
            recovery_epoch=self.recovery_epoch,
            issued_at=990,
            expires_at=1_010,
            verdict=True,
            signature=b"\x00" * 64,
        )
        self.attestation = replace(
            unsigned_attestation,
            signature=self.verifier_key.sign(unsigned_attestation.statement()),
        )
        self.bundle = ProviderEffectProofBundle(self.receipt, self.attestation)

    def _verify(self, bundle: ProviderEffectProofBundle | None = None, **overrides) -> bool:
        arguments = {
            "provider_trust_store": self.provider_store,
            "verifier_trust_store": self.verifier_store,
            "provider_id": self.provider_id,
            "operation_id": self.operation_id,
            "request_sha256": self.request_digest,
            "result_sha256": self.result_digest,
            "execution_id": self.execution_id,
            "recovery_epoch": self.recovery_epoch,
            "task_sha256": self.task_digest,
        }
        arguments.update(overrides)
        return verify_provider_effect_proof(
            self.bundle if bundle is None else bundle,
            **arguments,
        )

    def test_accepts_two_independently_signed_bound_proofs(self) -> None:
        self.assertTrue(self._verify())

    def test_rejects_receipt_substitution_after_verifier_attestation(self) -> None:
        substituted = replace(self.receipt, result_sha256="4" * 64)
        self.assertFalse(self._verify(ProviderEffectProofBundle(substituted, self.attestation)))

    def test_rejects_wrong_task_digest(self) -> None:
        self.assertFalse(self._verify(task_sha256="5" * 64))

    def test_rejects_wrong_recovery_epoch(self) -> None:
        self.assertFalse(self._verify(recovery_epoch=self.recovery_epoch + 1))

    def test_rejects_provider_reused_as_independent_verifier(self) -> None:
        same_identity = replace(self.attestation, verifier_id=self.provider_id)
        self.assertFalse(self._verify(ProviderEffectProofBundle(self.receipt, same_identity)))

    def test_rejects_same_public_key_under_distinct_provider_and_verifier_ids(self) -> None:
        shared_key = Ed25519PrivateKey.generate()
        shared_public = _public_bytes(shared_key)
        provider_store = ProviderReceiptTrustStore(
            (ProviderReceiptKey(self.provider_id, "provider-key", 1, shared_public),),
            clock=lambda: self.now,
        )
        verifier_store = VerifierTrustStore(
            (VerifierKey(self.verifier_id, "verifier-key", 1, shared_public),),
            clock=lambda: self.now,
        )
        receipt = replace(
            self.receipt,
            signature=shared_key.sign(self.receipt.statement()),
        )
        unsigned_attestation = replace(
            self.attestation,
            assessments_sha256=provider_effect_assessment_digest(receipt),
            signature=b"\\x00" * 64,
        )
        attestation = replace(
            unsigned_attestation,
            signature=shared_key.sign(unsigned_attestation.statement()),
        )
        self.assertFalse(self._verify(
            ProviderEffectProofBundle(receipt, attestation),
            provider_trust_store=provider_store,
            verifier_trust_store=verifier_store,
        ))


if __name__ == "__main__":
    unittest.main()
