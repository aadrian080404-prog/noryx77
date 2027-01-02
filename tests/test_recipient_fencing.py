from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
import hashlib
import sqlite3

import pytest

from core.recovery_leases import DurableExecutionLease
from core.recipient_fencing import RecipientFenceRejected, SQLiteFencedTestRecipient


def _lease(*, operation="op-1", resource="account-1", payload=b"first", token=1, epoch=4, expiry=500):
    return DurableExecutionLease(
        execution_id=f"exec-{operation}", resource_id=resource,
        action_digest=hashlib.sha256(payload).hexdigest(),
        provider_operation_id=operation, recovery_epoch=epoch,
        fencing_token=token, owner_id="node-A", expires_at=expiry, status="active",
    )


def _recipient(path, lease_by_proof, *, now=100):
    return SQLiteFencedTestRecipient(
        str(path), recipient_id="test-resource",
        lease_verifier=lambda proof: lease_by_proof[proof],
        clock=lambda: now,
    )


def test_recipient_commits_effect_and_fence_atomically_and_replay_returns_same_receipt(tmp_path):
    payload = b"first"
    lease = _lease(payload=payload)
    recipient = _recipient(tmp_path / "recipient.db", {b"proof-1": lease})
    first = recipient.apply_fenced(
        lease_proof=b"proof-1", operation_id="op-1",
        resource_id="account-1", canonical_payload=payload,
    )
    replay = recipient.apply_fenced(
        lease_proof=b"proof-1", operation_id="op-1",
        resource_id="account-1", canonical_payload=payload,
    )
    assert first == replay
    assert recipient.read_resource("account-1") == (payload, 1)
    assert recipient.highest_fence("account-1") == 1
    recipient.close()


def test_recipient_rejects_corrupted_stored_receipt_on_idempotent_replay(tmp_path):
    lease = _lease()
    path = tmp_path / "recipient.db"
    recipient = _recipient(path, {b"proof": lease})
    receipt = recipient.apply_fenced(
        lease_proof=b"proof", operation_id="op-1",
        resource_id="account-1", canonical_payload=b"first",
    )
    assert receipt.outcome == "committed"
    recipient.close()

    # Simulate storage corruption. The receipt digest is an integrity checksum,
    # not a cryptographic signature or proof against a malicious DB writer.
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE recipient_operations SET receipt_digest=? WHERE operation_id=?",
            ("0" * 64, "op-1"),
        )

    reopened = _recipient(path, {b"proof": lease})
    with pytest.raises(RecipientFenceRejected, match="stored_receipt_integrity_failed"):
        reopened.apply_fenced(
            lease_proof=b"proof", operation_id="op-1",
            resource_id="account-1", canonical_payload=b"first",
        )
    assert reopened.read_resource("account-1") == (b"first", 1)
    reopened.close()


def test_recipient_rejects_stale_executor_after_newer_fence_wins(tmp_path):
    old_payload, new_payload = b"old", b"new"
    old = _lease(operation="old-op", payload=old_payload, token=1)
    new = _lease(operation="new-op", payload=new_payload, token=2)
    recipient = _recipient(tmp_path / "recipient.db", {b"old": old, b"new": new})
    recipient.apply_fenced(
        lease_proof=b"new", operation_id="new-op",
        resource_id="account-1", canonical_payload=new_payload,
    )
    with pytest.raises(RecipientFenceRejected, match="stale_fencing_token"):
        recipient.apply_fenced(
            lease_proof=b"old", operation_id="old-op",
            resource_id="account-1", canonical_payload=old_payload,
        )
    assert recipient.read_resource("account-1") == (new_payload, 1)
    recipient.close()


@pytest.mark.parametrize("operation,payload,proof", [
    ("different-op", b"same", b"proof"),
    ("op-1", b"changed", b"proof"),
])
def test_recipient_rejects_same_fence_with_different_operation_or_payload(tmp_path, operation, payload, proof):
    original = _lease(payload=b"same")
    conflicting = _lease(operation=operation, payload=payload, token=1)
    recipient = _recipient(tmp_path / "recipient.db", {b"proof": original, b"conflict": conflicting})
    recipient.apply_fenced(
        lease_proof=b"proof", operation_id="op-1",
        resource_id="account-1", canonical_payload=b"same",
    )
    with pytest.raises(RecipientFenceRejected):
        recipient.apply_fenced(
            lease_proof=b"conflict", operation_id=operation,
            resource_id="account-1", canonical_payload=payload,
        )
    assert recipient.read_resource("account-1") == (b"same", 1)
    recipient.close()


def test_recipient_rejects_wrong_resource_or_digest_binding(tmp_path):
    lease = _lease()
    recipient = _recipient(tmp_path / "recipient.db", {b"proof": lease})
    with pytest.raises(RecipientFenceRejected, match="lease_request_binding_invalid"):
        recipient.apply_fenced(
            lease_proof=b"proof", operation_id="op-1",
            resource_id="other-account", canonical_payload=b"first",
        )
    with pytest.raises(RecipientFenceRejected, match="lease_request_binding_invalid"):
        recipient.apply_fenced(
            lease_proof=b"proof", operation_id="op-1",
            resource_id="account-1", canonical_payload=b"tampered",
        )
    assert recipient.read_resource("account-1") is None
    recipient.close()


def test_recipient_rejects_invalid_or_expired_proof_without_effect(tmp_path):
    lease = _lease(expiry=100)
    recipient = _recipient(tmp_path / "recipient.db", {b"expired": lease}, now=100)
    with pytest.raises(RecipientFenceRejected, match="lease_expired_or_inactive_before_effect_commit"):
        recipient.apply_fenced(
            lease_proof=b"expired", operation_id="op-1",
            resource_id="account-1", canonical_payload=b"first",
        )
    assert recipient.read_resource("account-1") is None
    recipient.close()


def test_recipient_fence_and_idempotency_survive_restart(tmp_path):
    lease = _lease()
    path = tmp_path / "recipient.db"
    first = _recipient(path, {b"proof": lease})
    receipt = first.apply_fenced(
        lease_proof=b"proof", operation_id="op-1",
        resource_id="account-1", canonical_payload=b"first",
    )
    first.close()
    second = _recipient(path, {b"proof": lease})
    replay = second.apply_fenced(
        lease_proof=b"proof", operation_id="op-1",
        resource_id="account-1", canonical_payload=b"first",
    )
    assert replay == receipt
    assert second.highest_fence("account-1") == 1
    assert second.read_resource("account-1") == (b"first", 1)
    second.close()



def test_two_recipient_instances_serialize_conflicting_same_fence_race(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    path = tmp_path / "shared-recipient.db"
    first_lease = _lease(operation="race-a", resource="shared", payload=b"alpha", token=7)
    second_lease = _lease(operation="race-b", resource="shared", payload=b"beta", token=7)
    barrier = Barrier(2)

    def apply(proof, operation, payload, lease):
        # Each SQLite connection is created, used and closed in its own thread.
        recipient = _recipient(path, {proof: lease})
        try:
            barrier.wait(timeout=5)
            return recipient.apply_fenced(
                lease_proof=proof,
                operation_id=operation,
                resource_id="shared",
                canonical_payload=payload,
            )
        except RecipientFenceRejected as error:
            return error
        finally:
            recipient.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [
            pool.submit(apply, b"first", "race-a", b"alpha", first_lease),
            pool.submit(apply, b"second", "race-b", b"beta", second_lease),
        ]
        results = [future.result(timeout=10) for future in outcomes]

    accepted = [result for result in results if not isinstance(result, Exception)]
    rejected = [result for result in results if isinstance(result, RecipientFenceRejected)]
    assert len(accepted) == 1
    assert len(rejected) == 1
    assert str(rejected[0]) == "fencing_token_conflict"

    reader = _recipient(path, {b"read-only-proof": first_lease})
    try:
        stored = reader.read_resource("shared")
        assert stored in {(b"alpha", 1), (b"beta", 1)}
        assert reader.highest_fence("shared") == 7
    finally:
        reader.close()

def test_recipient_rechecks_lease_expiry_after_waiting_for_resource_transaction(tmp_path):
    import sqlite3
    import threading

    path = tmp_path / "expiry-race.db"
    now = [100]
    verified = threading.Event()
    lease = _lease(expiry=101)
    recipient = SQLiteFencedTestRecipient(
        str(path), recipient_id="test-resource",
        lease_verifier=lambda proof: (verified.set() or lease),
        clock=lambda: now[0],
    )
    blocker = sqlite3.connect(str(path), timeout=2, isolation_level=None)
    blocker.execute("BEGIN IMMEDIATE")
    outcome = {}

    def apply():
        try:
            recipient.apply_fenced(
                lease_proof=b"proof", operation_id="op-1",
                resource_id="account-1", canonical_payload=b"first",
            )
            outcome["result"] = "committed"
        except RecipientFenceRejected as error:
            outcome["result"] = str(error)

    worker = threading.Thread(target=apply, daemon=True)
    try:
        worker.start()
        assert verified.wait(2)
        # The proof has been verified while the SQLite writer lock is held.
        # Release the queued writer only after the lease has expired at t=101.
        now[0] = 101
        blocker.execute("ROLLBACK")
        worker.join(timeout=5)
        assert not worker.is_alive()
        assert outcome["result"] == "lease_expired_or_inactive_before_effect_commit"
        assert recipient.read_resource("account-1") is None
        assert recipient.highest_fence("account-1") is None
    finally:
        if worker.is_alive():
            blocker.execute("ROLLBACK")
            worker.join(timeout=5)
        blocker.close()
        recipient.close()

def test_recipient_returns_existing_receipt_after_lease_expiry_or_settlement(tmp_path):
    payload = b"durable-effect"
    lease = _lease(payload=payload, expiry=101)
    leases = {b"proof": lease}
    now = [100]
    recipient = SQLiteFencedTestRecipient(
        str(tmp_path / "idempotent-expiry.db"), recipient_id="test-resource",
        lease_verifier=lambda proof: leases[proof], clock=lambda: now[0],
    )
    try:
        first = recipient.apply_fenced(
            lease_proof=b"proof", operation_id="op-1",
            resource_id="account-1", canonical_payload=payload,
        )
        now[0] = 500
        leases[b"proof"] = replace(lease, status="committed")
        replay = recipient.apply_fenced(
            lease_proof=b"proof", operation_id="op-1",
            resource_id="account-1", canonical_payload=payload,
        )
        assert replay == first
        leases[b"new-proof"] = replace(
            lease, execution_id="exec-op-2", provider_operation_id="op-2",
        )
        with pytest.raises(RecipientFenceRejected, match="lease_expired_or_inactive_before_effect_commit"):
            recipient.apply_fenced(
                lease_proof=b"new-proof", operation_id="op-2",
                resource_id="account-1", canonical_payload=payload,
            )
        assert recipient.read_resource("account-1") == (payload, 1)
    finally:
        recipient.close()

def test_same_recipient_instance_serializes_concurrent_effects_on_one_connection(tmp_path):
    first_payload, second_payload = b"alpha", b"beta"
    first = _lease(operation="parallel-a", payload=first_payload, token=9)
    second = _lease(operation="parallel-b", payload=second_payload, token=9)
    recipient = _recipient(
        tmp_path / "same-instance-concurrency.db",
        {b"first": first, b"second": second},
    )
    barrier = Barrier(2)

    def apply(proof, operation, payload):
        barrier.wait(timeout=5)
        try:
            return recipient.apply_fenced(
                lease_proof=proof, operation_id=operation,
                resource_id="account-1", canonical_payload=payload,
            )
        except RecipientFenceRejected as error:
            return error

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(apply, b"first", "parallel-a", first_payload),
                pool.submit(apply, b"second", "parallel-b", second_payload),
            ]
            results = [future.result(timeout=10) for future in futures]
        accepted = [item for item in results if not isinstance(item, Exception)]
        rejected = [item for item in results if isinstance(item, RecipientFenceRejected)]
        assert len(accepted) == 1
        assert len(rejected) == 1
        assert str(rejected[0]) == "fencing_token_conflict"
        stored = recipient.read_resource("account-1")
        assert stored in {(first_payload, 1), (second_payload, 1)}
        assert recipient.highest_fence("account-1") == 9
    finally:
        recipient.close()


@pytest.mark.parametrize(
    "operation,resource,error",
    [
        ("", "account-1", "operation_id_required"),
        ("x" * 257, "account-1", "operation_id_invalid"),
        ("\ud800", "account-1", "operation_id_invalid_unicode"),
        ("op-1", "x" * 257, "resource_id_invalid"),
        ("op-1", "\ud800", "resource_id_invalid_unicode"),
    ],
)
def test_recipient_rejects_malformed_or_oversized_identifiers(
    tmp_path, operation, resource, error,
):
    lease = _lease()
    recipient = _recipient(tmp_path / "identifier-boundary.db", {b"proof": lease})
    try:
        with pytest.raises(RecipientFenceRejected, match=error):
            recipient.apply_fenced(
                lease_proof=b"proof", operation_id=operation,
                resource_id=resource, canonical_payload=b"first",
            )
        assert recipient.read_resource("account-1") is None
    finally:
        recipient.close()


@pytest.mark.parametrize(
    "clock,error",
    [
        (lambda: True, "recipient_clock_invalid"),
        (lambda: 100.5, "recipient_clock_invalid"),
        (lambda: -1, "recipient_clock_invalid"),
        (lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable")),
         "recipient_clock_unavailable"),
    ],
)
def test_recipient_fails_closed_for_invalid_or_unavailable_clock(
    tmp_path, clock, error,
):
    lease = _lease()
    recipient = SQLiteFencedTestRecipient(
        str(tmp_path / "clock-boundary.db"), recipient_id="test-resource",
        lease_verifier=lambda proof: lease, clock=clock,
    )
    try:
        with pytest.raises(RecipientFenceRejected, match=error):
            recipient.apply_fenced(
                lease_proof=b"proof", operation_id="op-1",
                resource_id="account-1", canonical_payload=b"first",
            )
        assert recipient.read_resource("account-1") is None
        assert recipient.highest_fence("account-1") is None
    finally:
        recipient.close()


def test_recipient_rejects_non_callable_clock_configuration(tmp_path):
    with pytest.raises(ValueError, match="clock_required"):
        SQLiteFencedTestRecipient(
            str(tmp_path / "invalid-clock-config.db"),
            recipient_id="test-resource",
            lease_verifier=lambda proof: _lease(),
            clock=False,
        )


def test_recipient_revalidates_lease_after_waiting_for_resource_transaction(tmp_path):
    import sqlite3
    import threading
    from dataclasses import replace

    path = tmp_path / "revocation-race.db"
    active = _lease()
    revoked = replace(active, status="revoked")
    calls = []

    def verify(proof):
        calls.append(proof)
        # First read authenticates the submitted proof. The second read occurs
        # after the recipient has acquired its write transaction and observes
        # the authoritative revocation that happened while it was waiting.
        return active if len(calls) == 1 else revoked

    recipient = SQLiteFencedTestRecipient(
        str(path), recipient_id="test-resource",
        lease_verifier=verify, clock=lambda: 100,
    )
    blocker = sqlite3.connect(str(path), timeout=2, isolation_level=None)
    blocker.execute("BEGIN IMMEDIATE")
    outcome = {}

    def apply():
        try:
            recipient.apply_fenced(
                lease_proof=b"proof", operation_id="op-1",
                resource_id="account-1", canonical_payload=b"first",
            )
            outcome["result"] = "committed"
        except RecipientFenceRejected as error:
            outcome["result"] = str(error)

    worker = threading.Thread(target=apply, daemon=True)
    try:
        worker.start()
        # The first verifier call is made before BEGIN IMMEDIATE can proceed.
        for _ in range(200):
            if calls:
                break
            threading.Event().wait(0.01)
        assert calls == [b"proof"]
        blocker.execute("ROLLBACK")
        worker.join(timeout=5)
        assert not worker.is_alive()
        assert outcome["result"] == "lease_changed_before_effect_commit"
        assert len(calls) == 2
        assert recipient.read_resource("account-1") is None
        assert recipient.highest_fence("account-1") is None
    finally:
        if worker.is_alive():
            blocker.execute("ROLLBACK")
            worker.join(timeout=5)
        blocker.close()
        recipient.close()
