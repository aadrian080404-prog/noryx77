import hashlib
from dataclasses import replace

import pytest

from core.recovery import RecoveryController
from core.recovery_leases import DurableExecutionLeaseStore
from core.recipient_fencing import (
    RecipientFenceRejected,
    SQLiteFencedTestRecipient,
)


def _lease_environment(tmp_path, *, verifier=None):
    path = str(tmp_path / "recipient-fence.sqlite")
    recovery = RecoveryController(sqlite_path=path)
    store = DurableExecutionLeaseStore(
        path,
        reconciliation_verifier=verifier or (lambda lease, outcome, digest: True),
    )
    return path, recovery, store


def _acquire(store, *, execution, operation, resource, payload, now):
    return store.acquire(
        execution_id=execution,
        resource_id=resource,
        action_digest=hashlib.sha256(payload).hexdigest(),
        provider_operation_id=operation,
        recovery_epoch=0,
        owner_id="runtime-node",
        ttl_seconds=30,
        now=now,
    )


def test_recipient_commits_effect_fence_and_receipt_as_one_idempotent_operation(tmp_path):
    path, recovery, store = _lease_environment(tmp_path)
    payload = b'{"amount":17,"currency":"EUR"}'
    lease = _acquire(
        store, execution="exec-1", operation="op-1",
        resource="account:1", payload=payload, now=100,
    )
    proofs = {b"proof-1": lease}
    recipient = SQLiteFencedTestRecipient(
        path, recipient_id="test-recipient",
        lease_verifier=lambda proof: proofs[proof],
        clock=lambda: 101,
    )
    try:
        receipt = recipient.apply_fenced(
            lease_proof=b"proof-1", operation_id="op-1",
            resource_id="account:1", canonical_payload=payload,
        )
        replay = recipient.apply_fenced(
            lease_proof=b"proof-1", operation_id="op-1",
            resource_id="account:1", canonical_payload=payload,
        )
        assert receipt == replay
        assert receipt.outcome == "committed"
        assert receipt.fencing_token == lease.fencing_token
        assert recipient.read_resource("account:1") == (payload, 1)
        assert recipient.highest_fence("account:1") == lease.fencing_token
    finally:
        recipient.close()
        store.close()
        recovery.close()


def test_recipient_rejects_old_fencing_token_after_newer_effect_commit(tmp_path):
    path, recovery, store = _lease_environment(tmp_path)
    first_payload = b'{"version":1}'
    second_payload = b'{"version":2}'
    first = _acquire(
        store, execution="exec-1", operation="op-1",
        resource="account:1", payload=first_payload, now=100,
    )
    proofs = {b"proof-1": first}
    recipient = SQLiteFencedTestRecipient(
        path, recipient_id="test-recipient",
        lease_verifier=lambda proof: proofs[proof],
        clock=lambda: 105,
    )
    try:
        recipient.apply_fenced(
            lease_proof=b"proof-1", operation_id="op-1",
            resource_id="account:1", canonical_payload=first_payload,
        )
        store.settle(
            first, outcome="committed",
            proof_digest="a" * 64, now=106,
        )
        second = _acquire(
            store, execution="exec-2", operation="op-2",
            resource="account:1", payload=second_payload, now=107,
        )
        proofs[b"proof-2"] = second
        recipient.apply_fenced(
            lease_proof=b"proof-2", operation_id="op-2",
            resource_id="account:1", canonical_payload=second_payload,
        )

        stale_claim = replace(
            first,
            provider_operation_id="op-stale",
            action_digest=hashlib.sha256(b'{"stale":true}').hexdigest(),
        )
        proofs[b"proof-stale"] = stale_claim
        with pytest.raises(RecipientFenceRejected, match="stale_fencing_token"):
            recipient.apply_fenced(
                lease_proof=b"proof-stale", operation_id="op-stale",
                resource_id="account:1", canonical_payload=b'{"stale":true}',
            )
        assert recipient.read_resource("account:1") == (second_payload, 2)
        assert recipient.highest_fence("account:1") == second.fencing_token
    finally:
        recipient.close()
        store.close()
        recovery.close()


def test_recipient_revalidates_lease_after_transaction_wait_before_effect(tmp_path):
    path, recovery, store = _lease_environment(tmp_path)
    payload = b'{"operation":"must-not-commit"}'
    lease = _acquire(
        store, execution="exec-1", operation="op-1",
        resource="account:1", payload=payload, now=100,
    )
    calls = []

    def verifier(proof):
        calls.append(proof)
        if len(calls) == 1:
            return lease
        raise RuntimeError("lease revoked while waiting")

    recipient = SQLiteFencedTestRecipient(
        path, recipient_id="test-recipient",
        lease_verifier=verifier,
        clock=lambda: 101,
    )
    try:
        with pytest.raises(RecipientFenceRejected, match="lease_revalidation_failed"):
            recipient.apply_fenced(
                lease_proof=b"proof-1", operation_id="op-1",
                resource_id="account:1", canonical_payload=payload,
            )
        assert calls == [b"proof-1", b"proof-1"]
        assert recipient.read_resource("account:1") is None
        assert recipient.highest_fence("account:1") is None
    finally:
        recipient.close()
        store.close()
        recovery.close()
