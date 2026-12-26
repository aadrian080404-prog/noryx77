import unittest
import math

from .crypto import AuthenticatedCipher, InMemoryKeyProvider
from .memory import MemoryItem
from .secure_memory import EncryptedMemoryStore
from .key_lifecycle import KeyLifecycle


class EncryptedMemoryStoreTests(unittest.TestCase):
    def setUp(self):
        provider = InMemoryKeyProvider({"memory-key": b"m" * 32, "other-key": b"o" * 32})
        self.store = EncryptedMemoryStore(
            AuthenticatedCipher(provider),
            namespace="long-term",
            max_items=2,
        )

    def test_explicit_empty_key_id_does_not_fall_back_to_default(self):
        store = EncryptedMemoryStore(
            AuthenticatedCipher(InMemoryKeyProvider({"memory-key": b"m" * 32})),
            namespace="key-selection",
            key_id="memory-key",
        )
        with self.assertRaisesRegex(ValueError, "memory_key_id_required"):
            store.put(MemoryItem("empty-key", {"value": 1}), key_id="")
        self.assertEqual(len(store), 0)
        store.put(MemoryItem("default-key", {"value": 2}))
        self.assertEqual(store.get("default-key").content, {"value": 2})

    def test_round_trip_preserves_record(self):
        item = MemoryItem("m1", {"nested": [1, 2]}, kind="long_term", source="test", importance=0.8)
        self.store.put(item, key_id="memory-key")
        self.assertEqual(self.store.get("m1"), item)

    def test_bound_round_trip_preserves_execution(self):
        item = MemoryItem("m1", {"secret": "value"}, execution_id="exec-A")
        self.store.put(item, key_id="memory-key")
        self.assertEqual(self.store.get("m1", execution_id="exec-A"), item)
        self.assertIsNone(self.store.get("m1", execution_id="exec-B"))

    def test_snapshot_contains_ciphertext_only(self):
        item = MemoryItem("m1", {"secret": "value"}, kind="suspended")
        self.store.put(item, key_id="memory-key")
        stored = self.store.snapshot_ciphertext()[0]
        self.assertNotIn(b"secret", stored.envelope.ciphertext)
        self.assertNotIn(b"value", stored.envelope.ciphertext)

    def test_record_id_swap_is_rejected(self):
        item = MemoryItem("m1", {"value": 1})
        self.store.put(item, key_id="memory-key")
        stored = self.store.snapshot_ciphertext()[0]
        with self.assertRaises(ValueError):
            self.store._store._records["m2"] = type(stored)("m2", stored.envelope)
            self.store.get("m2")

    def test_namespace_swap_is_rejected(self):
        item = MemoryItem("m1", {"value": 1})
        self.store.put(item, key_id="memory-key")
        other = EncryptedMemoryStore(
            self.store._store.cipher,
            namespace="other-domain",
            max_items=2,
        )
        other._store._records["m1"] = self.store.snapshot_ciphertext()[0]
        with self.assertRaises(ValueError):
            other.get("m1")

    def test_wrong_key_epoch_is_rejected(self):
        item = MemoryItem("m1", {"value": 1})
        self.store.put(item, key_id="memory-key")
        provider = InMemoryKeyProvider({"memory-key": b"x" * 32})
        other = EncryptedMemoryStore(AuthenticatedCipher(provider), namespace="long-term")
        other._store._records["m1"] = self.store.snapshot_ciphertext()[0]
        with self.assertRaises(ValueError):
            other.get("m1")

    def test_non_json_content_is_rejected_before_persistence(self):
        item = MemoryItem("m1", object())
        with self.assertRaises(ValueError):
            self.store.put(item, key_id="memory-key")
        self.assertEqual(len(self.store), 0)


    def test_exact_memory_item_and_metadata_types_are_required(self):
        class DerivedMemoryItem(MemoryItem):
            pass

        with self.assertRaisesRegex(ValueError, "memory_item_required"):
            self.store.put(DerivedMemoryItem("derived", {"x": 1}), key_id="memory-key")
        with self.assertRaisesRegex(ValueError, "invalid_memory_importance"):
            self.store.put(MemoryItem("bool-importance", 1, importance=True), key_id="memory-key")
        with self.assertRaisesRegex(ValueError, "invalid_memory_importance"):
            self.store.put(MemoryItem("nan-importance", 1, importance=math.nan), key_id="memory-key")
        self.assertEqual(len(self.store), 0)

    def test_memory_key_id_subclasses_are_rejected_without_coercion(self):
        class HostileString(str):
            def strip(self, *args, **kwargs):
                raise AssertionError("untrusted_string_method_called")

        with self.assertRaisesRegex(ValueError, "memory_key_id_required"):
            self.store.put(MemoryItem("hostile-key", 1), key_id=HostileString("memory-key"))
        with self.assertRaisesRegex(ValueError, "invalid_default_memory_key_id"):
            EncryptedMemoryStore(
                AuthenticatedCipher(InMemoryKeyProvider({"memory-key": b"m" * 32})),
                key_id=HostileString("memory-key"),
            )
        self.assertEqual(len(self.store), 0)

    def test_persisted_non_finite_json_numbers_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid_persisted_memory"):
            EncryptedMemoryStore._deserialize(
                "memory-id",
                b'{"schema_version":1,"memory_id":"memory-id","content":{"n":NaN},"kind":"working","source":"","importance":0.0,"execution_id":""}',
            )

    def test_duplicate_json_keys_are_rejected_at_every_nesting_level(self):
        duplicate_root = (
            b'{"schema_version":1,"schema_version":1,"memory_id":"memory-id",'
            b'"content":{},"kind":"working","source":"","importance":0.0,"execution_id":""}'
        )
        duplicate_nested = (
            b'{"schema_version":1,"memory_id":"memory-id","content":{"x":1,"x":2},'
            b'"kind":"working","source":"","importance":0.0,"execution_id":""}'
        )
        for payload in (duplicate_root, duplicate_nested):
            with self.subTest(payload=payload):
                with self.assertRaisesRegex(ValueError, "invalid_persisted_memory"):
                    EncryptedMemoryStore._deserialize("memory-id", payload)

    def test_persisted_memory_requires_exact_root_schema(self):
        valid = (
            b'{"schema_version":1,"memory_id":"memory-id","content":{},'
            b'"kind":"working","source":"","importance":0.0,"execution_id":""}'
        )
        unknown_field = valid[:-1] + b',"unexpected":true}'
        missing_content = (
            b'{"schema_version":1,"memory_id":"memory-id",'
            b'"kind":"working","source":"","importance":0.0,"execution_id":""}'
        )
        oversized_id = (
            b'{"schema_version":1,"memory_id":"' + (b"x" * 257)
            + b'","content":{},"kind":"working","source":"","importance":0.0,"execution_id":""}'
        )
        for payload in (unknown_field, missing_content, oversized_id):
            with self.subTest(payload=payload):
                with self.assertRaisesRegex(ValueError, "invalid_persisted_memory"):
                    EncryptedMemoryStore._deserialize("memory-id", payload)

        # Schema v1 records predating execution_id remain readable.
        legacy = (
            b'{"schema_version":1,"memory_id":"memory-id","content":{},'
            b'"kind":"working","source":"","importance":0.0}'
        )
        self.assertEqual(
            EncryptedMemoryStore._deserialize("memory-id", legacy).execution_id,
            "",
        )

    def test_read_and_filter_identifiers_require_exact_bounded_utf8_strings(self):
        class HostileString(str):
            def strip(self, *args, **kwargs):
                raise AssertionError("untrusted_string_method_called")

        self.store.put(MemoryItem("valid-id", {"value": 1}, execution_id="exec-1"), key_id="memory-key")
        for invalid_id in (HostileString("valid-id"), "bad-\ud800", "x" * 257, ""):
            with self.subTest(invalid_id=repr(invalid_id)):
                with self.assertRaisesRegex(ValueError, "invalid_memory_id"):
                    self.store.get(invalid_id)
                with self.assertRaisesRegex(ValueError, "invalid_memory_id"):
                    self.store.delete(invalid_id)

        for invalid_execution in (HostileString("exec-1"), "bad-\ud800", "x" * 257, ""):
            with self.subTest(invalid_execution=repr(invalid_execution)):
                with self.assertRaisesRegex(ValueError, "invalid_memory_execution_id"):
                    self.store.get("valid-id", execution_id=invalid_execution)

        with self.assertRaisesRegex(ValueError, "invalid_memory_kind_filter"):
            self.store.list(kind=HostileString("working"))
        with self.assertRaisesRegex(ValueError, "invalid_memory_execution_filter"):
            self.store.list(execution_id="x" * 257)
        self.assertEqual(self.store.list(execution_id="exec-1")[0].memory_id, "valid-id")

    def test_put_many_if_absent_is_idempotent_and_conflict_safe(self):
        first = MemoryItem("same", {"value": "canonical"}, execution_id="exec-1")
        second = MemoryItem("new", {"value": "new"}, execution_id="exec-1")
        self.assertEqual(self.store.put_many_if_absent((first, second), key_id="memory-key"), 2)
        self.assertEqual(self.store.put_many_if_absent((first, second), key_id="memory-key"), 0)
        conflicting = MemoryItem("same", {"value": "replacement"}, execution_id="exec-1")
        with self.assertRaisesRegex(ValueError, "committed_memory_record_conflict"):
            self.store.put_many_if_absent((conflicting,), key_id="memory-key")
        self.assertEqual(self.store.get("same"), first)

    def test_capacity_is_enforced(self):
        self.store.put(MemoryItem("m1", 1), key_id="memory-key")
        self.store.put(MemoryItem("m2", 2), key_id="memory-key")
        with self.assertRaises(MemoryError):
            self.store.put(MemoryItem("m3", 3), key_id="memory-key")


    def test_memory_store_rejects_noncanonical_key_lifecycle(self):
        class LifecycleSubclass(KeyLifecycle):
            pass

        with self.assertRaisesRegex(TypeError, "invalid_memory_key_lifecycle"):
            EncryptedMemoryStore(
                AuthenticatedCipher(InMemoryKeyProvider({"memory-key": b"m" * 32})),
                key_id="memory-key",
                key_lifecycle=object.__new__(LifecycleSubclass),
            )

        with self.assertRaisesRegex(ValueError, "memory_key_lifecycle_requires_default_key_id"):
            EncryptedMemoryStore(
                AuthenticatedCipher(InMemoryKeyProvider({"memory-key": b"m" * 32})),
                key_lifecycle=KeyLifecycle(),
            )

    def test_key_lifecycle_blocks_all_memory_write_shapes_after_retirement(self):
        lifecycle = KeyLifecycle()
        lifecycle.register("managed-memory-key")
        store = EncryptedMemoryStore(
            AuthenticatedCipher(InMemoryKeyProvider({"managed-memory-key": b"z" * 32})),
            key_id="managed-memory-key",
            key_lifecycle=lifecycle,
        )
        try:
            store.put(MemoryItem("before-retirement", {"value": 1}))
            lifecycle.retire("managed-memory-key")
            with self.assertRaisesRegex(PermissionError, "key_not_active"):
                store.put(MemoryItem("single-after-retirement", {"value": 2}))
            with self.assertRaisesRegex(PermissionError, "key_not_active"):
                store.put_many([MemoryItem("batch-after-retirement", {"value": 3})])
            with self.assertRaisesRegex(PermissionError, "key_not_active"):
                store.put_many_if_absent([MemoryItem("batch-absent-after-retirement", {"value": 4})])
            self.assertEqual(len(store), 1)
            self.assertIsNotNone(store.get("before-retirement"))
            self.assertIsNone(store.get("single-after-retirement"))
            self.assertIsNone(store.get("batch-after-retirement"))
            self.assertIsNone(store.get("batch-absent-after-retirement"))
        finally:
            store.close()
            lifecycle.close()




    def test_sqlite_backend_survives_store_restart_with_external_key(self):
        import os
        import tempfile

        key = b"p" * 32
        item = MemoryItem("durable-1", {"secret": "persisted"}, execution_id="exec-durable")
        with tempfile.TemporaryDirectory() as directory:
            database = os.path.join(directory, "encrypted-memory.sqlite3")
            first = EncryptedMemoryStore(
                AuthenticatedCipher(InMemoryKeyProvider({"memory-key": key})),
                namespace="durable-memory",
                sqlite_path=database,
            )
            first.put(item, key_id="memory-key")
            first.close()

            reopened = EncryptedMemoryStore(
                AuthenticatedCipher(InMemoryKeyProvider({"memory-key": key})),
                namespace="durable-memory",
                sqlite_path=database,
            )
            self.assertEqual(
                reopened.get("durable-1", execution_id="exec-durable"),
                item,
            )
            self.assertEqual(len(reopened), 1)
            reopened.close()

    def test_sqlite_backend_never_persists_plaintext(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            database = os.path.join(directory, "encrypted-memory.sqlite3")
            store = EncryptedMemoryStore(
                AuthenticatedCipher(InMemoryKeyProvider({"memory-key": b"q" * 32})),
                namespace="durable-memory",
                sqlite_path=database,
            )
            store.put(MemoryItem("secret-id", {"secret": "plaintext-marker"}), key_id="memory-key")
            store.close()
            with open(database, "rb") as handle:
                raw = handle.read()
            self.assertNotIn(b"plaintext-marker", raw)

    def test_sqlite_backend_requires_file_backed_database(self):
        with self.assertRaises(ValueError):
            EncryptedMemoryStore(
                AuthenticatedCipher(InMemoryKeyProvider({"memory-key": b"r" * 32})),
                sqlite_path=":memory:",
            )


if __name__ == "__main__":
    unittest.main()


def test_protected_memory_profile_requires_durable_backend_and_default_key_id(tmp_path):
    cipher = AuthenticatedCipher(InMemoryKeyProvider({"memory-key": b"m" * 32}))
    with unittest.TestCase().assertRaisesRegex(
        ValueError, "persistent_encrypted_memory_configuration_required",
    ):
        EncryptedMemoryStore(cipher, require_persistent=True)
    with unittest.TestCase().assertRaisesRegex(
        ValueError, "persistent_encrypted_memory_configuration_required",
    ):
        EncryptedMemoryStore(cipher, sqlite_path=str(tmp_path / "memory.sqlite3"), require_persistent=True)
    store = EncryptedMemoryStore(
        cipher, sqlite_path=str(tmp_path / "memory.sqlite3"), key_id="memory-key",
        require_persistent=True,
    )
    try:
        assert store.persistent
        store.put(MemoryItem("protected-memory", {"committed": True}))
        assert store.get("protected-memory").content == {"committed": True}
    finally:
        store.close()
