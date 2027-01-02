import threading

import pytest

from core.recovery import RecoveryController
from core.recovery_leases import DurableExecutionLeaseStore


DIGEST = "a" * 64
PROOF = "b" * 64


def setup_store(tmp_path):
    path = str(tmp_path / "recovery-leases.sqlite")
    recovery = RecoveryController(sqlite_path=path)
    store = DurableExecutionLeaseStore(
        path,
        reconciliation_verifier=lambda lease, outcome, digest:
            type(lease).__name__ == "DurableExecutionLease"
            and outcome in {"committed", "not_applied"}
            and digest == PROOF,
    )
    return path, recovery, store


def acquire(store, *, execution="exec-1", resource="provider:account-1", owner="node-1", now=100):
    return store.acquire(
        execution_id=execution,
        resource_id=resource,
        action_digest=DIGEST,
        provider_operation_id=f"provider-op-{execution}",
        recovery_epoch=0,
        owner_id=owner,
        ttl_seconds=20,
        now=now,
    )


def test_durable_lease_binds_identity_epoch_and_action(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store)
        assert lease.fencing_token == 1
        assert lease.status == "active"
        store.assert_current(lease, now=101)
        with pytest.raises(PermissionError, match="recovery_execution_already_claimed"):
            acquire(store)
        settled = store.settle(lease, outcome="committed", proof_digest=PROOF, now=102)
        assert settled.status == "committed"
        with pytest.raises(PermissionError, match="recovery_lease_not_active"):
            store.assert_current(lease, now=103)
    finally:
        store.close()
        recovery.close()


def test_new_lease_increments_resource_fence_and_rejects_stale_lease(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    try:
        first = acquire(store, execution="exec-1")
        store.settle(first, outcome="not_applied", proof_digest=PROOF, now=101)
        second = acquire(store, execution="exec-2", now=102)
        assert second.fencing_token == first.fencing_token + 1
        with pytest.raises(PermissionError, match="recovery_lease_not_active"):
            store.assert_current(first, now=103)
        store.assert_current(second, now=103)
    finally:
        store.close()
        recovery.close()


def test_expired_lease_blocks_reacquisition_until_independent_reconciliation(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store, now=100)
        with pytest.raises(PermissionError, match="recovery_lease_expired_requires_reconciliation"):
            store.assert_current(lease, now=120)
        with pytest.raises(PermissionError, match="recovery_resource_lease_held"):
            acquire(store, execution="exec-2", now=121)
        # Expiry does not silently release an operation that may have had an effect.
        with pytest.raises(PermissionError, match="recovery_lease_expired_requires_reconciliation"):
            store.settle(lease, outcome="committed", proof_digest=PROOF, now=121)
        # The store created by setup_store has a test verifier; explicitly use
        # an unconfigured instance to prove reconciliation fails closed without one.
        unverified = DurableExecutionLeaseStore(str(tmp_path / "recovery-leases.sqlite"))
        try:
            with pytest.raises(PermissionError, match="independent_reconciliation_verifier_required"):
                unverified.reconcile(lease, outcome="not_applied", proof_digest=PROOF)
        finally:
            unverified.close()

        reviewer = DurableExecutionLeaseStore(
            str(tmp_path / "recovery-leases.sqlite"),
            reconciliation_verifier=lambda item, outcome, digest: item.execution_id == "exec-1" and outcome == "not_applied" and digest == PROOF,
        )
        try:
            reconciled = reviewer.reconcile(lease, outcome="not_applied", proof_digest=PROOF)
            assert reconciled.status == "not_applied"
            next_lease = acquire(reviewer, execution="exec-2", now=122)
            assert next_lease.fencing_token == lease.fencing_token + 1
        finally:
            reviewer.close()
    finally:
        store.close()
        recovery.close()


def test_indeterminate_lease_remains_a_resource_fence(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store)
        indeterminate = store.mark_indeterminate(lease)
        assert indeterminate.status == "indeterminate"
        with pytest.raises(PermissionError, match="recovery_resource_lease_held"):
            acquire(store, execution="exec-2", now=101)
        with pytest.raises(PermissionError, match="recovery_lease_not_active"):
            store.assert_current(lease, now=101)
    finally:
        store.close()
        recovery.close()


def test_recovery_transition_invalidates_existing_lease_and_denies_new_admission(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store)
        recovery.incident()
        with pytest.raises(PermissionError, match="recovery_epoch_changed"):
            store.assert_current(lease, now=101)
        with pytest.raises(PermissionError, match="recovery_state_denies_lease"):
            store.acquire(
                execution_id="exec-2", resource_id="provider:account-2",
                action_digest=DIGEST, provider_operation_id="provider-op-exec-2",
                recovery_epoch=1, owner_id="node-2", now=102,
            )
    finally:
        store.close()
        recovery.close()


def test_two_sqlite_instances_cannot_claim_same_resource_concurrently(tmp_path):
    path, recovery, first_store = setup_store(tmp_path)
    second_store = DurableExecutionLeaseStore(path)
    barrier = threading.Barrier(2)
    outcomes = []
    lock = threading.Lock()

    def claim(store, execution, owner):
        barrier.wait(timeout=5)
        try:
            result = store.acquire(
                execution_id=execution, resource_id="provider:shared",
                action_digest=DIGEST, provider_operation_id=f"op-{execution}",
                recovery_epoch=0, owner_id=owner, now=100,
            )
            value = ("acquired", result.fencing_token)
        except PermissionError as error:
            value = ("denied", str(error))
        with lock:
            outcomes.append(value)

    threads = [
        threading.Thread(target=claim, args=(first_store, "exec-a", "node-a")),
        threading.Thread(target=claim, args=(second_store, "exec-b", "node-b")),
    ]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        assert all(not thread.is_alive() for thread in threads)
        assert sum(item[0] == "acquired" for item in outcomes) == 1
        assert sum(item[0] == "denied" for item in outcomes) == 1
    finally:
        second_store.close()
        first_store.close()
        recovery.close()


@pytest.mark.parametrize("bad_digest", ["", "A" * 64, "g" * 64, "a" * 63])
def test_lease_rejects_noncanonical_action_digest(tmp_path, bad_digest):
    _, recovery, store = setup_store(tmp_path)
    try:
        with pytest.raises(ValueError, match="action_digest_invalid_digest"):
            store.acquire(
                execution_id="exec-bad", resource_id="resource",
                action_digest=bad_digest, provider_operation_id="provider-op",
                recovery_epoch=0, owner_id="node",
            )
    finally:
        store.close()
        recovery.close()

def test_lease_settlement_requires_independent_verifier(tmp_path):
    path = str(tmp_path / "recovery-leases.sqlite")
    recovery = RecoveryController(sqlite_path=path)
    store = DurableExecutionLeaseStore(path)
    try:
        lease = acquire(store)
        with pytest.raises(PermissionError, match="independent_settlement_verifier_required"):
            store.settle(lease, outcome="committed", proof_digest=PROOF, now=101)
        rejected = DurableExecutionLeaseStore(
            path, reconciliation_verifier=lambda item, outcome, digest: False,
        )
        try:
            with pytest.raises(PermissionError, match="independent_settlement_proof_rejected"):
                rejected.settle(lease, outcome="committed", proof_digest=PROOF, now=101)
        finally:
            rejected.close()
        # A failed proof review must leave the lease active and fenced.
        store.assert_current(lease, now=102)
    finally:
        store.close()
        recovery.close()

def test_lease_fence_survives_store_restart(tmp_path):
    path = str(tmp_path / "recovery-leases.sqlite")
    recovery = RecoveryController(sqlite_path=path)
    store = DurableExecutionLeaseStore(
        path,
        reconciliation_verifier=lambda item, outcome, digest:
            item.execution_id == "exec-restart" and outcome == "not_applied" and digest == PROOF,
    )
    try:
        lease = store.acquire(
            execution_id="exec-restart", resource_id="provider:restart",
            action_digest=DIGEST, provider_operation_id="provider-op-restart",
            recovery_epoch=0, owner_id="node-before-restart", now=100,
        )
        store.close()
        reopened = DurableExecutionLeaseStore(
            path,
            reconciliation_verifier=lambda item, outcome, digest:
                item.execution_id == "exec-restart" and outcome == "not_applied" and digest == PROOF,
        )
        try:
            reopened.assert_current(lease, now=101)
            with pytest.raises(PermissionError, match="recovery_resource_lease_held"):
                acquire(reopened, execution="exec-after-restart", resource="provider:restart", now=102)
            reconciled = reopened.reconcile(
                lease, outcome="not_applied", proof_digest=PROOF,
            )
            assert reconciled.status == "not_applied"
            next_lease = acquire(
                reopened, execution="exec-after-restart",
                resource="provider:restart", now=103,
            )
            assert next_lease.fencing_token == lease.fencing_token + 1
        finally:
            reopened.close()
    finally:
        recovery.close()

def test_lease_epoch_fence_observes_transition_from_second_recovery_instance(tmp_path):
    path, recovery, store = setup_store(tmp_path)
    second_recovery = RecoveryController(sqlite_path=path)
    try:
        lease = acquire(store)
        second_recovery.incident()

        with pytest.raises(PermissionError, match="recovery_epoch_changed"):
            store.assert_current(lease, now=101)

        with pytest.raises(PermissionError, match="recovery_state_denies_lease"):
            acquire(store, execution="exec-after-incident", now=102)
    finally:
        second_recovery.close()
        store.close()
        recovery.close()


def test_settlement_rechecks_recovery_after_independent_verifier_callback(tmp_path):
    path = str(tmp_path / "recovery-leases.sqlite")
    recovery = RecoveryController(sqlite_path=path)
    store = None
    try:
        lease_holder = {}

        def verifier(item, outcome, digest):
            # The callback is outside the lease transaction. Simulate an
            # independently committed incident transition during proof review.
            recovery.incident()
            return (
                item == lease_holder["lease"]
                and outcome == "committed"
                and digest == PROOF
            )

        store = DurableExecutionLeaseStore(
            path, reconciliation_verifier=verifier,
        )
        lease = acquire(store)
        lease_holder["lease"] = lease

        with pytest.raises(PermissionError, match="recovery_epoch_changed"):
            store.settle(
                lease, outcome="committed", proof_digest=PROOF, now=101,
            )

        with pytest.raises(PermissionError, match="recovery_epoch_changed"):
            store.assert_current(lease, now=102)
    finally:
        if store is not None:
            store.close()
        recovery.close()

def test_settlement_rechecks_recovery_after_preflight_before_commit(tmp_path):
    path = str(tmp_path / "recovery-leases.sqlite")
    recovery = RecoveryController(sqlite_path=path)
    store = DurableExecutionLeaseStore(
        path,
        reconciliation_verifier=lambda item, outcome, digest:
            outcome == "committed" and digest == PROOF,
    )
    try:
        lease = acquire(store)
        original_assert_current = store.assert_current

        def transition_after_preflight(candidate, *, now=None):
            result = original_assert_current(candidate, now=now)
            # Deterministically place an independently committed Recovery
            # transition in the gap between preflight and settlement BEGIN.
            recovery.incident()
            return result

        store.assert_current = transition_after_preflight

        with pytest.raises(PermissionError, match="recovery_epoch_changed"):
            store.settle(
                lease, outcome="committed", proof_digest=PROOF, now=101,
            )
    finally:
        store.close()
        recovery.close()

def test_invalid_lease_is_rejected_before_independent_verifier_is_invoked(tmp_path):
    from dataclasses import replace

    calls = []
    path = str(tmp_path / "recovery-leases.sqlite")
    recovery = RecoveryController(sqlite_path=path)
    store = DurableExecutionLeaseStore(
        path,
        reconciliation_verifier=lambda item, outcome, digest:
            calls.append((item, outcome, digest)) or True,
    )
    try:
        lease = acquire(store)
        forged = replace(lease, owner_id="attacker-node")

        with pytest.raises(PermissionError, match="recovery_lease_fence_mismatch"):
            store.settle(
                forged, outcome="committed", proof_digest=PROOF, now=101,
            )

        assert calls == []
        store.assert_current(lease, now=102)
    finally:
        store.close()
        recovery.close()

def test_invalid_reconciliation_lease_is_rejected_before_verifier_invocation(tmp_path):
    from dataclasses import replace

    calls = []
    path = str(tmp_path / "recovery-leases.sqlite")
    recovery = RecoveryController(sqlite_path=path)
    store = DurableExecutionLeaseStore(
        path,
        reconciliation_verifier=lambda item, outcome, digest:
            calls.append((item, outcome, digest)) or True,
    )
    try:
        lease = acquire(store)
        forged = replace(lease, owner_id="attacker-node")

        with pytest.raises(PermissionError, match="recovery_lease_settlement_conflict"):
            store.reconcile(
                forged, outcome="not_applied", proof_digest=PROOF,
            )

        assert calls == []
        store.assert_current(lease, now=101)
    finally:
        store.close()
        recovery.close()

def test_reconciliation_cannot_release_a_lease_before_its_expiry(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store, now=100)
        with pytest.raises(PermissionError, match="recovery_lease_not_expired"):
            store.reconcile(
                lease, outcome="not_applied", proof_digest=PROOF, now=119,
            )
        store.assert_current(lease, now=119)
        reconciled = store.reconcile(
            lease, outcome="not_applied", proof_digest=PROOF, now=120,
        )
        assert reconciled.status == "not_applied"
    finally:
        store.close()
        recovery.close()


def test_indeterminate_lease_cannot_be_reconciled_before_expiry(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store, now=100)
        indeterminate = store.mark_indeterminate(lease)
        with pytest.raises(PermissionError, match="recovery_lease_not_expired"):
            store.reconcile(
                indeterminate, outcome="not_applied", proof_digest=PROOF, now=119,
            )
        reconciled = store.reconcile(
            indeterminate, outcome="not_applied", proof_digest=PROOF, now=120,
        )
        assert reconciled.status == "not_applied"
    finally:
        store.close()
        recovery.close()

def test_settlement_rechecks_expiry_after_verifier_returns(tmp_path, monkeypatch):
    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store, now=100)
        clock = iter((119, 120))
        monkeypatch.setattr("core.recovery_leases.time.time", lambda: next(clock))

        with pytest.raises(PermissionError, match="recovery_lease_expired_requires_reconciliation"):
            store.settle(
                lease, outcome="committed", proof_digest=PROOF,
            )
        assert store._db.execute(
            "SELECT status FROM recovery_execution_leases WHERE execution_id=?",
            (lease.execution_id,),
        ).fetchone() == ("active",)
    finally:
        store.close()
        recovery.close()

def test_independent_lease_store_instances_serialize_resource_claims(tmp_path):
    path, recovery, first_store = setup_store(tmp_path)
    second_store = DurableExecutionLeaseStore(
        path,
        reconciliation_verifier=lambda lease, outcome, digest:
            type(lease).__name__ == "DurableExecutionLease"
            and outcome in {"committed", "not_applied"}
            and digest == PROOF,
    )
    barrier = threading.Barrier(2)
    outcomes = []
    outcomes_lock = threading.Lock()

    def claim(store, execution, owner):
        barrier.wait(timeout=5)
        try:
            lease = store.acquire(
                execution_id=execution, resource_id="provider:multi-instance",
                action_digest=DIGEST, provider_operation_id=f"op-{execution}",
                recovery_epoch=0, owner_id=owner, now=100,
            )
            outcome = ("acquired", lease.fencing_token)
        except PermissionError as error:
            outcome = ("denied", str(error))
        with outcomes_lock:
            outcomes.append(outcome)

    threads = [
        threading.Thread(target=claim, args=(first_store, "multi-a", "node-a")),
        threading.Thread(target=claim, args=(second_store, "multi-b", "node-b")),
    ]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        assert all(not thread.is_alive() for thread in threads)
        assert sum(item[0] == "acquired" for item in outcomes) == 1
        assert sum(item[0] == "denied" for item in outcomes) == 1
        assert ("denied", "recovery_resource_lease_held") in outcomes
        assert first_store._db.execute(
            "SELECT COUNT(*) FROM recovery_execution_leases "
            "WHERE resource_id=? AND status IN ('active','indeterminate')",
            ("provider:multi-instance",),
        ).fetchone() == (1,)
    finally:
        first_store.close()
        second_store.close()
        recovery.close()


def test_same_lease_store_serializes_concurrent_threads_on_one_sqlite_connection(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    barrier = threading.Barrier(2)
    outcomes = []
    outcomes_lock = threading.Lock()

    def claim(execution, owner):
        barrier.wait(timeout=5)
        try:
            lease = store.acquire(
                execution_id=execution, resource_id="provider:one-connection",
                action_digest=DIGEST, provider_operation_id=f"op-{execution}",
                recovery_epoch=0, owner_id=owner, now=100,
            )
            outcome = ("acquired", lease.fencing_token)
        except PermissionError as error:
            outcome = ("denied", str(error))
        with outcomes_lock:
            outcomes.append(outcome)

    threads = [
        threading.Thread(target=claim, args=("same-db-a", "node-a")),
        threading.Thread(target=claim, args=("same-db-b", "node-b")),
    ]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        assert all(not thread.is_alive() for thread in threads)
        assert sum(item[0] == "acquired" for item in outcomes) == 1
        assert sum(item[0] == "denied" for item in outcomes) == 1
        assert ("denied", "recovery_resource_lease_held") in outcomes
    finally:
        store.close()
        recovery.close()


def test_lease_settlement_rechecks_recovery_epoch_after_external_verifier(tmp_path):
    path = str(tmp_path / "settlement-recovery-race.sqlite")
    recovery = RecoveryController(sqlite_path=path)
    verifier_calls = []

    def verifier(lease, outcome, digest):
        verifier_calls.append((lease.execution_id, outcome, digest))
        # Simulate an incident transition while the independent proof adapter
        # is running outside the lease-store write transaction.
        recovery.incident()
        return True

    store = DurableExecutionLeaseStore(path, reconciliation_verifier=verifier)
    try:
        lease = store.acquire(
            execution_id="settlement-race",
            resource_id="provider:account-race",
            action_digest=DIGEST,
            provider_operation_id="provider-op-settlement-race",
            recovery_epoch=0,
            owner_id="node-race",
            ttl_seconds=20,
            now=100,
        )

        with pytest.raises(PermissionError, match="recovery_epoch_changed"):
            store.settle(
                lease, outcome="committed", proof_digest=PROOF, now=101,
            )

        assert verifier_calls == [("settlement-race", "committed", PROOF)]
        with pytest.raises(PermissionError, match="recovery_epoch_changed"):
            store.assert_current(lease, now=102)
        # Recovery mode blocks all new admission before resource lookup.
        with pytest.raises(PermissionError, match="recovery_state_denies_lease"):
            store.acquire(
                execution_id="settlement-race-next",
                resource_id="provider:account-race",
                action_digest=DIGEST,
                provider_operation_id="provider-op-settlement-race-next",
                recovery_epoch=1,
                owner_id="node-next",
                now=103,
            )

        # After the explicit recovery state machine returns to NORMAL, the
        # original unsettled lease must still fence the resource. No implicit
        # release is allowed merely because settlement was rejected.
        recovery.lockdown()
        recovery.trusted_only()
        recovery.recover()
        recovery.verify(True)
        recovery.resume()
        with pytest.raises(PermissionError, match="recovery_resource_lease_held"):
            store.acquire(
                execution_id="settlement-race-next",
                resource_id="provider:account-race",
                action_digest=DIGEST,
                provider_operation_id="provider-op-settlement-race-next",
                recovery_epoch=recovery.epoch,
                owner_id="node-next",
                now=104,
            )
    finally:
        store.close()
        recovery.close()



def test_settlement_verifier_exception_is_sanitized_and_preserves_active_lease(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store)

        def unavailable(_lease, _outcome, _digest):
            raise RuntimeError("private verifier adapter details")

        store._reconciliation_verifier = unavailable
        with pytest.raises(
            PermissionError, match="independent_settlement_verifier_failed",
        ) as error:
            store.settle(
                lease, outcome="committed", proof_digest=PROOF, now=101,
            )

        assert "private verifier adapter details" not in str(error.value)
        assert store._db.in_transaction is False
        assert store._db.execute(
            "SELECT status FROM recovery_execution_leases WHERE execution_id=?",
            (lease.execution_id,),
        ).fetchone() == ("active",)
        store.assert_current(lease, now=102)
    finally:
        store.close()
        recovery.close()


def test_reconciliation_verifier_exception_preserves_indeterminate_resource_fence(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store, now=100)
        indeterminate = store.mark_indeterminate(lease)

        def unavailable(_lease, _outcome, _digest):
            raise RuntimeError("private reconciliation adapter details")

        store._reconciliation_verifier = unavailable
        with pytest.raises(
            PermissionError, match="independent_reconciliation_verifier_failed",
        ) as error:
            store.reconcile(
                indeterminate, outcome="not_applied", proof_digest=PROOF, now=120,
            )

        assert "private reconciliation adapter details" not in str(error.value)
        assert store._db.in_transaction is False
        assert store._db.execute(
            "SELECT status FROM recovery_execution_leases WHERE execution_id=?",
            (lease.execution_id,),
        ).fetchone() == ("indeterminate",)
        with pytest.raises(PermissionError, match="recovery_resource_lease_held"):
            acquire(store, execution="exec-after-verifier-failure", now=121)
    finally:
        store.close()
        recovery.close()



def test_assert_binding_rejects_each_mismatched_dispatch_field(tmp_path):
    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store)
        expected = {
            "execution_id": lease.execution_id,
            "resource_id": lease.resource_id,
            "action_digest": lease.action_digest,
            "provider_operation_id": lease.provider_operation_id,
            "recovery_epoch": lease.recovery_epoch,
            "owner_id": lease.owner_id,
        }
        store.assert_binding(lease, **expected, now=101)
        mismatches = {
            "execution_id": "other-execution",
            "resource_id": "other-resource",
            "action_digest": "c" * 64,
            "provider_operation_id": "other-operation",
            "recovery_epoch": lease.recovery_epoch + 1,
            "owner_id": "other-owner",
        }
        for field, value in mismatches.items():
            candidate = dict(expected)
            candidate[field] = value
            with pytest.raises(PermissionError, match="recovery_lease_binding_mismatch"):
                store.assert_binding(lease, **candidate, now=101)
        # Binding failures must not mutate or release the durable lease.
        store.assert_current(lease, now=102)
    finally:
        store.close()
        recovery.close()


def test_assert_binding_rejects_forged_lease_and_expired_fence(tmp_path):
    from dataclasses import replace

    _, recovery, store = setup_store(tmp_path)
    try:
        lease = acquire(store, now=100)
        expected = {
            "execution_id": lease.execution_id,
            "resource_id": lease.resource_id,
            "action_digest": lease.action_digest,
            "provider_operation_id": lease.provider_operation_id,
            "recovery_epoch": lease.recovery_epoch,
            "owner_id": lease.owner_id,
        }
        forged = replace(lease, fencing_token=lease.fencing_token + 1)
        with pytest.raises(PermissionError, match="recovery_lease_fence_mismatch"):
            store.assert_binding(forged, **expected, now=101)
        with pytest.raises(PermissionError, match="recovery_lease_expired_requires_reconciliation"):
            store.assert_binding(lease, **expected, now=120)
    finally:
        store.close()
        recovery.close()
