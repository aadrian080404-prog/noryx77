import unittest

from .memory import MemoryItem, MemoryStore


class MemoryBoundaryTests(unittest.TestCase):
    def test_bound_record_cannot_cross_execution(self):
        store = MemoryStore()
        store.put(MemoryItem("same-task", "A", execution_id="exec-A"))
        self.assertEqual(store.get("same-task", execution_id="exec-A").content, "A")
        self.assertIsNone(store.get("same-task", execution_id="exec-B"))

    def test_bound_lookup_cannot_fall_back_to_unbound_record(self):
        store = MemoryStore()
        store.put(MemoryItem("task", "legacy"))
        self.assertIsNone(store.get("task", execution_id="exec-A"))

    def test_bound_list_is_execution_scoped(self):
        store = MemoryStore()
        store.put(MemoryItem("a", "A", execution_id="exec-A"))
        store.put(MemoryItem("b", "B", execution_id="exec-B"))
        store.put(MemoryItem("legacy", "L"))
        self.assertEqual([x.memory_id for x in store.list(execution_id="exec-A")], ["a"])
        self.assertEqual([x.memory_id for x in store.list(execution_id="exec-B")], ["b"])

    def test_invalid_execution_context_is_denied(self):
        store = MemoryStore()
        store.put(MemoryItem("a", "A", execution_id="exec-A"))
        self.assertIsNone(store.get("a", execution_id=""))
        self.assertEqual(store.list(execution_id=""), ())

    def test_execution_identity_is_validated_on_write(self):
        store = MemoryStore()
        with self.assertRaises(ValueError):
            store.put(MemoryItem("a", "A", execution_id="x" * 257))

    def test_memory_store_rejects_malformed_unicode_without_leaking_encoding_error(self):
        store = MemoryStore()
        with self.assertRaisesRegex(ValueError, "valid memory item"):
            store.put(MemoryItem("bad-\ud800", "A"))
        with self.assertRaisesRegex(ValueError, "invalid memory execution identity"):
            store.put(MemoryItem("ok", "A", execution_id="bad-\ud800"))
        self.assertEqual(len(store), 0)

    def test_memory_store_rejects_derived_records_and_noncanonical_metadata(self):
        from dataclasses import dataclass

        @dataclass(frozen=True)
        class DerivedMemoryItem(MemoryItem):
            pass

        store = MemoryStore()
        with self.assertRaisesRegex(ValueError, "valid memory item"):
            store.put(DerivedMemoryItem("derived", "A"))
        with self.assertRaisesRegex(ValueError, "unsupported memory kind"):
            store.put(MemoryItem("kind", "A", kind=object()))
        with self.assertRaisesRegex(ValueError, "memory source must be text"):
            store.put(MemoryItem("source", "A", source=object()))
        self.assertEqual(len(store), 0)

    def test_memory_store_requires_exact_positive_capacity(self):
        for capacity in (True, 1.0, "10"):
            with self.assertRaisesRegex(ValueError, "max_items"):
                MemoryStore(max_items=capacity)


if __name__ == "__main__":
    unittest.main()
