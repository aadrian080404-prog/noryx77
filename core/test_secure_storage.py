import unittest
import sqlite3
import tempfile

from core.crypto import AuthenticatedCipher, InMemoryKeyProvider, KEY_SIZE
from core.secure_storage import EncryptedRecordStore


class EncryptedRecordStoreTests(unittest.TestCase):
    def setUp(self):
        provider = InMemoryKeyProvider({"k1": b"K" * KEY_SIZE})
        self.store = EncryptedRecordStore(
            AuthenticatedCipher(provider), namespace="memory", max_records=2
        )

    def test_round_trip_and_ciphertext_only_snapshot(self):
        self.store.put("item-1", b"top-secret", key_id="k1")
        self.assertEqual(self.store.get("item-1"), b"top-secret")
        snapshot = self.store.snapshot_ciphertext()
        self.assertEqual(len(snapshot), 1)
        self.assertNotIn(b"top-secret", snapshot[0].envelope.ciphertext)

    def test_record_identity_is_authenticated(self):
        self.store.put("item-1", b"top-secret", key_id="k1")
        original = self.store._records["item-1"]
        self.store._records["item-2"] = type(original)("item-2", original.envelope)
        with self.assertRaises(ValueError):
            self.store.get("item-2")


    def test_storage_identifiers_reject_surrogates_and_string_subclasses(self):
        class DerivedString(str):
            pass

        self.assertFalse(EncryptedRecordStore._valid_id("bad" + chr(0xD800), 256))
        self.assertFalse(EncryptedRecordStore._valid_id(DerivedString("item"), 256))
        with self.assertRaises(ValueError):
            self.store.put("bad" + chr(0xD800), b"x", key_id="k1")

    def test_missing_and_invalid_records_fail_closed(self):
        self.assertIsNone(self.store.get("missing"))
        self.assertIsNone(self.store.get(""))
        with self.assertRaises(ValueError):
            self.store.put("", b"x", key_id="k1")


    def test_sqlite_rejects_malformed_persisted_envelope_without_coercion(self):
        with tempfile.TemporaryDirectory() as directory:
            path = f"{directory}/encrypted-records.sqlite3"
            provider = InMemoryKeyProvider({"k1": b"K" * KEY_SIZE})
            store = EncryptedRecordStore(
                AuthenticatedCipher(provider), namespace="memory",
                max_records=2, sqlite_path=path,
            )
            store.put("item-1", b"secret", key_id="k1")
            with sqlite3.connect(path) as db:
                db.execute(
                    "UPDATE encrypted_records SET nonce=? WHERE record_id=?",
                    ("not-binary-nonce", "item-1"),
                )
            with self.assertRaisesRegex(RuntimeError, "persisted_encrypted_record_malformed"):
                store.get("item-1")
            with self.assertRaisesRegex(RuntimeError, "persisted_encrypted_record_malformed"):
                store.snapshot_ciphertext()
            store.close()

    def test_put_many_if_absent_is_idempotent_and_rejects_conflicts(self):
        records = (("same", b"canonical", "k1"), ("new", b"new-value", "k1"))
        self.assertEqual(self.store.put_many_if_absent(records), 2)
        self.assertEqual(self.store.put_many_if_absent(records), 0)
        self.assertEqual(self.store.get("same"), b"canonical")
        with self.assertRaisesRegex(ValueError, "encrypted_record_conflict"):
            self.store.put_many_if_absent((
                ("same", b"replacement", "k1"),
                ("third", b"must-not-publish", "k1"),
            ))
        self.assertIsNone(self.store.get("third"))
        self.assertEqual(self.store.get("same"), b"canonical")

    def test_sqlite_put_many_if_absent_is_atomic_across_connections(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            database = os.path.join(directory, "insert-if-absent.sqlite")
            provider = InMemoryKeyProvider({"k1": b"K" * KEY_SIZE})
            cipher = AuthenticatedCipher(provider)
            first = EncryptedRecordStore(cipher, namespace="shared", sqlite_path=database)
            second = EncryptedRecordStore(cipher, namespace="shared", sqlite_path=database)
            from threading import Barrier, Thread
            batch = (("shared-id", b"canonical", "k1"), ("second-id", b"second", "k1"))
            barrier = Barrier(2)
            results = []
            failures = []

            def publish(store):
                try:
                    barrier.wait()
                    results.append(store.put_many_if_absent(batch))
                except BaseException as exc:
                    failures.append(exc)

            threads = [Thread(target=publish, args=(store,)) for store in (first, second)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=10)
            self.assertFalse(any(thread.is_alive() for thread in threads))
            self.assertEqual(failures, [])
            self.assertEqual(sorted(results), [0, 2])
            with self.assertRaisesRegex(ValueError, "encrypted_record_conflict"):
                second.put_many_if_absent((
                    ("shared-id", b"conflicting", "k1"),
                    ("third-id", b"must-not-appear", "k1"),
                ))
            self.assertIsNone(first.get("third-id"))
            self.assertEqual(first.get("shared-id"), b"canonical")
            first.close()
            second.close()

    def test_capacity_is_enforced(self):
        self.store.put("one", b"1", key_id="k1")
        self.store.put("two", b"2", key_id="k1")
        with self.assertRaises(MemoryError):
            self.store.put("three", b"3", key_id="k1")

    def test_ciphertext_tampering_is_detected(self):
        self.store.put("item-1", b"top-secret", key_id="k1")
        stored = self.store._records["item-1"]
        altered = bytearray(stored.envelope.ciphertext)
        altered[-1] ^= 1
        tampered = type(stored.envelope)(
            stored.envelope.key_id,
            stored.envelope.nonce,
            bytes(altered),
            stored.envelope.aad,
        )
        self.store._records["item-1"] = type(stored)("item-1", tampered)
        with self.assertRaises(ValueError):
            self.store.get("item-1")


if __name__ == "__main__":
    unittest.main()
