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
