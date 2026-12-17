"""Fail-closed tests for strict provider-operation reconciliation."""
from __future__ import annotations

import unittest
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .provider_operation_ledger import ProviderOperationLedger
from .provider_receipt import ProviderReceiptKey, ProviderReceiptTrustStore
from .verifier_attestation import VerifierKey, VerifierTrustStore


def _raw_public_key(private_key: Ed25519PrivateKey) -> bytes:
    return private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )


class StrictProviderReconciliationTests(unittest.TestCase):
    def test_manual_digest_cannot_resolve_indeterminate_strict_effect(self) -> None:
        provider_key = Ed25519PrivateKey.generate()
        verifier_key = Ed25519PrivateKey.generate()
        provider_store = ProviderReceiptTrustStore((
            ProviderReceiptKey("provider-a", "provider-key", 1, _raw_public_key(provider_key)),
        ))
        verifier_store = VerifierTrustStore((
            VerifierKey("verifier-a", "verifier-key", 1, _raw_public_key(verifier_key)),
        ))

        with TemporaryDirectory() as directory:
            ledger = ProviderOperationLedger(
                directory + "/operations.sqlite",
                authorize_reconciler=lambda actor, operation: actor == "reviewer",
                provider_receipt_trust_store=provider_store,
                provider_execution_context=lambda _operation: ("execution-1", 0),
                require_provider_receipts=True,
                verifier_attestation_trust_store=verifier_store,
                verifier_task_digest=lambda _operation: "a" * 64,
                require_independent_verifier_attestations=True,
            )
            try:
                ledger.prepare(
                    "operation-1",
                    principal_id="principal-1",
                    capability="external_effect",
                    logical_target="target-1",
                    payload={"amount": 1},
                )
                ledger.begin_attempt("operation-1", "provider-a")
                ledger.finish("operation-1", "indeterminate", provider="provider-a")

                with self.assertRaisesRegex(
                    PermissionError,
                    "strict_provider_effect_reconciliation_requires_verified_proof",
                ):
                    ledger.reconcile(
                        "operation-1",
                        actor_id="reviewer",
                        outcome="applied",
                        receipt_digest="b" * 64,
                    )

                current = ledger.get("operation-1")
                self.assertIsNotNone(current)
                self.assertEqual(current.status, "indeterminate")
            finally:
                ledger.close()


if __name__ == "__main__":
    unittest.main()
