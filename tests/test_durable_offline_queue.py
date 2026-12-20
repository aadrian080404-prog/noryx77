from hashlib import sha256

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
