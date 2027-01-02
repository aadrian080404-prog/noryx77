import os

import pytest

from .crypto import AuthenticatedCipher, InMemoryKeyProvider
from .memory import MemoryItem, MemoryStore
from .secure_memory import EncryptedMemoryStore


def _items():
    return (
        MemoryItem(
            "task:batch:one", {"answer": "one"}, source="task",
            importance=0.5, execution_id="batch",
        ),
        MemoryItem(
            "execution:batch:final", {"answer": "two"}, source="task",
            importance=0.7, execution_id="batch",
        ),
    )


def _cipher():
    return AuthenticatedCipher(
        InMemoryKeyProvider({"batch-key": b"b" * 32})
    )


def test_memory_store_put_many_publishes_all_items_or_none():
    store = MemoryStore(max_items=1)
    items = _items()
    with pytest.raises(MemoryError, match="memory_capacity_exceeded"):
        store.put_many(items)
    assert len(store) == 0
    assert store.get(items[0].memory_id) is None

    one_slot = MemoryStore(max_items=2)
    one_slot.put_many(items)
    assert one_slot.list(execution_id="batch") == items


def test_memory_store_put_many_rejects_duplicate_ids_without_mutation():
    store = MemoryStore()
    first, second = _items()
    duplicate = MemoryItem(
        first.memory_id, "replacement", source="task",
        importance=0.5, execution_id="batch",
    )
    with pytest.raises(ValueError, match="duplicate_memory_batch_id"):
        store.put_many((first, duplicate))
    assert len(store) == 0


def test_encrypted_memory_batch_rolls_back_sqlite_failure(tmp_path):
    database = os.path.join(tmp_path, "memory-batch.sqlite")
    store = EncryptedMemoryStore(
        _cipher(), sqlite_path=database, key_id="batch-key",
    )
    store._store._db.execute(
        """
        CREATE TRIGGER reject_second_batch_item
        BEFORE INSERT ON encrypted_records
        WHEN NEW.record_id = 'execution:batch:final'
        BEGIN
            SELECT RAISE(ABORT, 'injected_batch_failure');
        END;
        """
    )
    first, second = _items()
    with pytest.raises(Exception, match="injected_batch_failure"):
        store.put_many((first, second))
    assert len(store) == 0
    assert store.get(first.memory_id) is None
    store.close()


def test_encrypted_memory_batch_persists_all_records(tmp_path):
    database = os.path.join(tmp_path, "memory-batch-success.sqlite")
    store = EncryptedMemoryStore(
        _cipher(), sqlite_path=database, key_id="batch-key",
    )
    items = _items()
    store.put_many(items)
    actual = store.list(execution_id="batch")
    assert tuple(sorted(actual, key=lambda item: item.memory_id)) == tuple(
        sorted(items, key=lambda item: item.memory_id)
    )
    store.close()



def test_memory_store_put_many_if_absent_is_idempotent_and_conflict_atomic():
    store = MemoryStore(max_items=2)
    first, second = _items()
    assert store.put_many_if_absent((first, second)) == 2
    assert store.put_many_if_absent((first, second)) == 0
    conflicting = MemoryItem(
        first.memory_id, {"answer": "different"}, source="task",
        importance=0.5, execution_id="batch",
    )
    with pytest.raises(ValueError, match="committed_memory_record_conflict"):
        store.put_many_if_absent((conflicting, MemoryItem(
            "must-not-appear", "x", execution_id="batch",
        )))
    assert store.get(first.memory_id) == first
    assert store.get("must-not-appear") is None


def test_encrypted_memory_put_many_if_absent_replays_and_conflicts_atomically(tmp_path):
    database = os.path.join(tmp_path, "memory-insert-if-absent.sqlite")
    store = EncryptedMemoryStore(
        _cipher(), sqlite_path=database, key_id="batch-key",
    )
    first, second = _items()
    assert store.put_many_if_absent((first, second)) == 2
    assert store.put_many_if_absent((first, second)) == 0
    conflicting = MemoryItem(
        first.memory_id, {"answer": "different"}, source="task",
        importance=0.5, execution_id="batch",
    )
    with pytest.raises(ValueError, match="committed_memory_record_conflict"):
        store.put_many_if_absent((conflicting, MemoryItem(
            "must-not-appear", "x", execution_id="batch",
        )))
    assert store.get(first.memory_id) == first
    assert store.get("must-not-appear") is None
    store.close()



def test_encrypted_memory_put_many_if_absent_serializes_two_runtime_connections(tmp_path):
    from threading import Barrier, Thread

    database = os.path.join(tmp_path, "shared-runtime-memory.sqlite")
    first = EncryptedMemoryStore(
        _cipher(), sqlite_path=database, key_id="batch-key",
    )
    second = EncryptedMemoryStore(
        _cipher(), sqlite_path=database, key_id="batch-key",
    )
    items = _items()
    barrier = Barrier(2)
    results = []
    failures = []

    def reconcile(store):
        try:
            barrier.wait(timeout=5)
            results.append(store.put_many_if_absent(items))
        except BaseException as exc:
            failures.append(exc)

    threads = [
        Thread(target=reconcile, args=(first,)),
        Thread(target=reconcile, args=(second,)),
    ]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        assert not any(thread.is_alive() for thread in threads)
        assert failures == []
        assert sorted(results) == [0, 2]
        assert tuple(sorted(first.list(execution_id="batch"), key=lambda x: x.memory_id)) == tuple(
            sorted(items, key=lambda x: x.memory_id)
        )
    finally:
        first.close()
        second.close()


def test_memory_batch_paths_reject_malformed_unicode_and_derived_records_atomically():
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class DerivedMemoryItem(MemoryItem):
        pass

    store = MemoryStore()
    valid = MemoryItem("valid", "value", execution_id="batch")
    malformed = MemoryItem("bad-\ud800", "value", execution_id="batch")
    with pytest.raises(ValueError, match="valid memory item"):
        store.put_many((valid, malformed))
    assert len(store) == 0
    with pytest.raises(ValueError, match="valid memory item"):
        store.put_many_if_absent((valid, malformed))
    assert len(store) == 0
    with pytest.raises(ValueError, match="valid memory item"):
        store.put_many((valid, DerivedMemoryItem("derived", "value")))
    assert len(store) == 0
    with pytest.raises(ValueError, match="valid memory item"):
        store.put_many_if_absent((valid, DerivedMemoryItem("derived", "value")))
    assert len(store) == 0


def test_memory_list_rejects_noncanonical_kind_filter_without_type_error():
    store = MemoryStore()
    store.put(MemoryItem("item", "value"))
    assert store.list(kind=[]) == ()
