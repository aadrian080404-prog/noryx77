from hashlib import sha256
import sqlite3

import pytest

from core.offline import OfflineConflictError, OfflineDeniedError, OfflineExecution
from core.durable_offline_queue import DurableOfflineSyncQueue
from core.offline import _OFFLINE_RECONCILIATION_AUTHORITY, _OFFLINE_ACKNOWLEDGEMENT_AUTHORITY


class Cipher:
    def encrypt(self, plaintext: bytes, *, aad: bytes) -> bytes:
        return bytes(value ^ 0xA5 for value in (aad + b"\x00" + plaintext))

    def decrypt(self, ciphertext: bytes, *, aad: bytes) -> bytes:
        raw = bytes(value ^ 0xA5 for value in ciphertext)
        prefix = aad + b"\x00"
        if not raw.startswith(prefix):
            raise ValueError("aad_mismatch")
        return raw[len(prefix):]


def execution(execution_id="exec-1", payload=b"approved"):
    return OfflineExecution(
        execution_id, "principal-1", "local-op", "local.execute",
        sha256(payload).hexdigest(), "state-1",
    )


def test_prepared_record_survives_restart_but_is_not_sync_visible(tmp_path):
    path = tmp_path / "offline.db"
    queue = DurableOfflineSyncQueue(str(path), Cipher())
    envelope = queue.enqueue(execution(), b"approved")
    assert envelope.sequence == 1
    assert len(queue) == 1
    assert queue.snapshot() == ()
    queue.close()

    reopened = DurableOfflineSyncQueue(str(path), Cipher())
    assert len(reopened) == 1
    assert reopened.decrypt("exec-1") == b"approved"
    assert reopened.snapshot() == ()
    reopened.mark_committed("exec-1", _authority=_OFFLINE_RECONCILIATION_AUTHORITY)
    assert len(reopened.snapshot()) == 1
    reopened.close()


def test_committed_record_survives_restart_and_acknowledgement(tmp_path):
    path = tmp_path / "offline.db"
    queue = DurableOfflineSyncQueue(str(path), Cipher())
    queue.enqueue(execution(), b"approved")
    queue.mark_committed("exec-1", _authority=_OFFLINE_RECONCILIATION_AUTHORITY)
    queue.close()

    reopened = DurableOfflineSyncQueue(str(path), Cipher())
    assert [item.execution.execution_id for item in reopened.snapshot()] == ["exec-1"]
    with pytest.raises(PermissionError, match="runtime_authority"):
        reopened.acknowledge("exec-1")
    reopened.acknowledge("exec-1", _authority=_OFFLINE_ACKNOWLEDGEMENT_AUTHORITY)
    next_envelope = reopened.enqueue(execution("exec-2"), b"approved")
    assert next_envelope.sequence == 2
    reopened.close()

    final = DurableOfflineSyncQueue(str(path), Cipher())
    assert len(final) == 1
    assert final.snapshot() == ()
    final.reconcile(committed={"exec-2"}, not_committed=set(), _authority=_OFFLINE_RECONCILIATION_AUTHORITY)
    assert [item.execution.execution_id for item in final.snapshot()] == ["exec-2"]
    final.close()


def test_reconciliation_discards_only_explicitly_uncommitted_preparations(tmp_path):
    queue = DurableOfflineSyncQueue(str(tmp_path / "offline.db"), Cipher())
    queue.enqueue(execution("exec-1"), b"approved")
    queue.enqueue(execution("exec-2"), b"approved")
    result = queue.reconcile(committed={"exec-1"}, not_committed={"exec-2"}, _authority=_OFFLINE_RECONCILIATION_AUTHORITY)
    assert result == {"promoted": 1, "discarded": 1}
    assert [item.execution.execution_id for item in queue.snapshot()] == ["exec-1"]
    queue.close()


def test_prepared_records_cannot_be_acknowledged_or_promoted_twice(tmp_path):
    queue = DurableOfflineSyncQueue(str(tmp_path / "offline.db"), Cipher())
    queue.enqueue(execution(), b"approved")
    with pytest.raises(PermissionError, match="runtime_authority"):
        queue.acknowledge("exec-1", _authority=None)
    with pytest.raises(OfflineConflictError, match="prepared"):
        queue.acknowledge("exec-1", _authority=_OFFLINE_ACKNOWLEDGEMENT_AUTHORITY)
    queue.mark_committed("exec-1", _authority=_OFFLINE_RECONCILIATION_AUTHORITY)
    queue.mark_committed("exec-1", _authority=_OFFLINE_RECONCILIATION_AUTHORITY)
    queue.close()


def test_duplicate_identity_with_different_payload_is_rejected(tmp_path):
    queue = DurableOfflineSyncQueue(str(tmp_path / "offline.db"), Cipher())
    queue.enqueue(execution(), b"approved")
    changed = execution(payload=b"tampered")
    with pytest.raises(OfflineConflictError, match="identity_conflict"):
        queue.enqueue(changed, b"tampered")
    queue.close()


def test_durable_queue_requires_real_path_and_bounded_capacity(tmp_path):
    with pytest.raises(ValueError, match="path_required"):
        DurableOfflineSyncQueue(":memory:", Cipher())
    with pytest.raises(ValueError, match="max_items"):
        DurableOfflineSyncQueue(str(tmp_path / "offline.db"), Cipher(), max_items=0)


def test_queue_reconciliation_rejects_caller_supplied_authority_sets(tmp_path):
    queue = DurableOfflineSyncQueue(str(tmp_path / "offline.db"), Cipher())
    queue.enqueue(execution("exec-1"), b"approved")
    with pytest.raises(PermissionError, match="authoritative_runtime"):
        queue.reconcile(committed={"exec-1"}, not_committed=set())
    assert queue.snapshot() == ()
    assert queue.prepared_execution_ids() == ("exec-1",)
    queue.close()


def test_queue_commit_promotion_rejects_direct_caller(tmp_path):
    queue = DurableOfflineSyncQueue(str(tmp_path / "offline.db"), Cipher())
    queue.enqueue(execution("exec-1"), b"approved")
    with pytest.raises(PermissionError, match="authoritative_runtime"):
        queue.mark_committed("exec-1")
    assert queue.snapshot() == ()
    assert queue.prepared_execution_ids() == ("exec-1",)
    queue.close()


def test_startup_validation_runs_cipher_callback_without_queue_lock_or_transaction(tmp_path):
    import threading

    path = str(tmp_path / "offline-startup-validation-lock.db")
    queue = DurableOfflineSyncQueue(path, Cipher())
    queue.enqueue(execution(), b"approved")
    queue.close()

    class LockProbeQueue(DurableOfflineSyncQueue):
        def _deserialize(self, execution_id, sequence, ciphertext, record_digest):
            acquired = threading.Event()

            def inspect_lock():
                if self._lock.acquire(timeout=2):
                    self._lock.release()
                    acquired.set()

            worker = threading.Thread(target=inspect_lock, daemon=True)
            worker.start()
            assert acquired.wait(2), "queue_lock_held_during_startup_decrypt"
            worker.join(timeout=2)
            assert self._db.in_transaction is False
            return super()._deserialize(
                execution_id, sequence, ciphertext, record_digest,
            )

    reopened = LockProbeQueue(path, Cipher())
    assert reopened.prepared_execution_ids() == ("exec-1",)
    reopened.close()


def test_encrypt_runs_cipher_callback_without_queue_lock_or_transaction(tmp_path):
    import threading

    queue = DurableOfflineSyncQueue(str(tmp_path / "offline-encrypt-lock.db"), Cipher())
    delegate = queue._cipher

    class LockProbeCipher:
        def encrypt(self, plaintext: bytes, *, aad: bytes) -> bytes:
            completed = threading.Event()

            def inspect_queue():
                queue.prepared_execution_ids()
                assert queue._db.in_transaction is False
                len(queue)
                completed.set()

            worker = threading.Thread(target=inspect_queue, daemon=True)
            worker.start()
            assert completed.wait(2), "queue_lock_or_transaction_held_during_encrypt_callback"
            worker.join(timeout=2)
            return delegate.encrypt(plaintext, aad=aad)

        def decrypt(self, ciphertext: bytes, *, aad: bytes) -> bytes:
            return delegate.decrypt(ciphertext, aad=aad)

    queue._cipher = LockProbeCipher()
    envelope = queue.enqueue(execution(), b"approved")
    assert envelope.sequence == 1
    assert queue.decrypt("exec-1") == b"approved"
    queue.close()


def test_decrypt_runs_cipher_callback_without_queue_lock(tmp_path):
    import threading

    queue = DurableOfflineSyncQueue(str(tmp_path / "offline-decrypt-lock.db"), Cipher())
    queue.enqueue(execution(), b"approved")
    delegate = queue._cipher

    class LockProbeCipher:
        def encrypt(self, plaintext: bytes, *, aad: bytes) -> bytes:
            return delegate.encrypt(plaintext, aad=aad)

        def decrypt(self, ciphertext: bytes, *, aad: bytes) -> bytes:
            completed = threading.Event()

            def inspect_queue():
                queue.prepared_execution_ids()
                len(queue)
                completed.set()

            worker = threading.Thread(target=inspect_queue, daemon=True)
            worker.start()
            assert completed.wait(2), "queue_lock_held_during_decrypt_callback"
            worker.join(timeout=2)
            return delegate.decrypt(ciphertext, aad=aad)

    queue._cipher = LockProbeCipher()
    assert queue.decrypt("exec-1") == b"approved"
    queue.close()


def test_snapshot_runs_cipher_callback_without_queue_lock(tmp_path):
    import threading

    queue = DurableOfflineSyncQueue(str(tmp_path / "offline-snapshot-lock.db"), Cipher())
    queue.enqueue(execution(), b"approved")
    queue.mark_committed("exec-1", _authority=_OFFLINE_RECONCILIATION_AUTHORITY)
    delegate = queue._cipher

    class LockProbeCipher:
        def encrypt(self, plaintext: bytes, *, aad: bytes) -> bytes:
            return delegate.encrypt(plaintext, aad=aad)

        def decrypt(self, ciphertext: bytes, *, aad: bytes) -> bytes:
            completed = threading.Event()

            def inspect_queue():
                queue.prepared_execution_ids()
                len(queue)
                completed.set()

            worker = threading.Thread(target=inspect_queue, daemon=True)
            worker.start()
            assert completed.wait(2), "queue_lock_held_during_snapshot_decrypt"
            worker.join(timeout=2)
            return delegate.decrypt(ciphertext, aad=aad)

    queue._cipher = LockProbeCipher()
    snapshot = queue.snapshot()
    assert [item.execution.execution_id for item in snapshot] == ["exec-1"]
    queue.close()


def test_decrypt_revalidates_record_after_cipher_callback(tmp_path):
    import threading

    queue = DurableOfflineSyncQueue(str(tmp_path / "offline-decrypt-race.db"), Cipher())
    queue.enqueue(execution(), b"approved")
    queue.mark_committed("exec-1", _authority=_OFFLINE_RECONCILIATION_AUTHORITY)
    delegate = queue._cipher
    outcomes = []

    class AcknowledgeDuringDecrypt:
        def encrypt(self, plaintext: bytes, *, aad: bytes) -> bytes:
            return delegate.encrypt(plaintext, aad=aad)

        def decrypt(self, ciphertext: bytes, *, aad: bytes) -> bytes:
            completed = threading.Event()

            def acknowledge():
                try:
                    queue.acknowledge(
                        "exec-1", _authority=_OFFLINE_ACKNOWLEDGEMENT_AUTHORITY,
                    )
                except Exception as exc:
                    outcomes.append(exc)
                finally:
                    completed.set()

            worker = threading.Thread(target=acknowledge, daemon=True)
            worker.start()
            assert completed.wait(2), "queue_lock_held_during_concurrent_acknowledgement"
            worker.join(timeout=2)
            return delegate.decrypt(ciphertext, aad=aad)

    queue._cipher = AcknowledgeDuringDecrypt()
    with pytest.raises(OfflineConflictError, match="changed_during_decryption"):
        queue.decrypt("exec-1")
    assert outcomes == []
    queue.close()


def test_snapshot_revalidates_committed_rows_after_cipher_callback(tmp_path):
    import threading

    queue = DurableOfflineSyncQueue(str(tmp_path / "offline-snapshot-race.db"), Cipher())
    queue.enqueue(execution(), b"approved")
    queue.mark_committed("exec-1", _authority=_OFFLINE_RECONCILIATION_AUTHORITY)
    delegate = queue._cipher
    outcomes = []

    class AcknowledgeDuringDecrypt:
        def encrypt(self, plaintext: bytes, *, aad: bytes) -> bytes:
            return delegate.encrypt(plaintext, aad=aad)

        def decrypt(self, ciphertext: bytes, *, aad: bytes) -> bytes:
            completed = threading.Event()

            def acknowledge():
                try:
                    queue.acknowledge(
                        "exec-1", _authority=_OFFLINE_ACKNOWLEDGEMENT_AUTHORITY,
                    )
                except Exception as exc:
                    outcomes.append(exc)
                finally:
                    completed.set()

            worker = threading.Thread(target=acknowledge, daemon=True)
            worker.start()
            assert completed.wait(2), "queue_lock_held_during_concurrent_acknowledgement"
            worker.join(timeout=2)
            return delegate.decrypt(ciphertext, aad=aad)

    queue._cipher = AcknowledgeDuringDecrypt()
    with pytest.raises(OfflineConflictError, match="snapshot_changed_during_decryption"):
        queue.snapshot()
    assert outcomes == []
    queue.close()


def test_two_queue_instances_serialize_sequence_allocation(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    path = str(tmp_path / "multi-node-outbox.sqlite")
    bootstrap = DurableOfflineSyncQueue(path, Cipher())
    bootstrap.close()
    barrier = Barrier(2)

    def enqueue(execution_id):
        queue = DurableOfflineSyncQueue(path, Cipher())
        try:
            barrier.wait(timeout=5)
            envelope = queue.enqueue(execution(execution_id), b"approved")
            queue.mark_committed(
                execution_id, _authority=_OFFLINE_RECONCILIATION_AUTHORITY,
            )
            return envelope.sequence
        finally:
            queue.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        sequences = list(pool.map(enqueue, ("node-a-exec", "node-b-exec")))

    assert sorted(sequences) == [1, 2]
    reopened = DurableOfflineSyncQueue(path, Cipher())
    snapshot = reopened.snapshot()
    assert [item.sequence for item in snapshot] == [1, 2]
    assert {item.execution.execution_id for item in snapshot} == {
        "node-a-exec", "node-b-exec",
    }
    reopened.close()


def test_two_queue_instances_cannot_commit_conflicting_same_execution_identity(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    path = str(tmp_path / "multi-node-idempotency.sqlite")
    bootstrap = DurableOfflineSyncQueue(path, Cipher())
    bootstrap.close()
    barrier = Barrier(2)

    def enqueue(payload):
        queue = DurableOfflineSyncQueue(path, Cipher())
        try:
            barrier.wait(timeout=5)
            try:
                return queue.enqueue(execution("shared-exec", payload), payload)
            except OfflineConflictError as error:
                return error
        finally:
            queue.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(enqueue, (b"payload-a", b"payload-b")))

    accepted = [item for item in results if not isinstance(item, Exception)]
    rejected = [item for item in results if isinstance(item, OfflineConflictError)]
    assert len(accepted) == 1
    assert len(rejected) == 1

    reopened = DurableOfflineSyncQueue(path, Cipher())
    assert reopened.prepared_execution_ids() == ("shared-exec",)
    stored = reopened.decrypt("shared-exec")
    assert stored in {b"payload-a", b"payload-b"}
    reopened.close()

def test_reconciliation_rolls_back_all_rows_when_one_promotion_fails(tmp_path):
    queue = DurableOfflineSyncQueue(str(tmp_path / "offline-reconcile-atomic.db"), Cipher())
    queue.enqueue(execution("exec-1"), b"approved")
    queue.enqueue(execution("exec-2"), b"approved")
    queue._db.execute(
        """
        CREATE TRIGGER reject_second_promotion
        BEFORE UPDATE OF status ON offline_outbox
        WHEN OLD.execution_id = 'exec-2' AND NEW.status = 'committed'
        BEGIN
            SELECT RAISE(ABORT, 'injected_promotion_failure');
        END
        """
    )

    with pytest.raises(sqlite3.IntegrityError, match="injected_promotion_failure"):
        queue.reconcile(
            committed={"exec-1", "exec-2"},
            not_committed=set(),
            _authority=_OFFLINE_RECONCILIATION_AUTHORITY,
        )

    assert queue.prepared_execution_ids() == ("exec-1", "exec-2")
    assert queue.snapshot() == ()
    assert queue._db.in_transaction is False
    queue.close()

