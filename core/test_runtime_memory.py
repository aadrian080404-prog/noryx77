import os
import tempfile
import unittest

from .crypto import AuthenticatedCipher, InMemoryKeyProvider
from .memory import MemoryItem
from .runtime import NORYXRuntime


class RuntimeEncryptedMemoryTests(unittest.TestCase):
    def _cipher(self):
        return AuthenticatedCipher(
            InMemoryKeyProvider({"runtime-memory-key": b"r" * 32})
        )

    def test_runtime_uses_durable_encrypted_memory_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            database = os.path.join(directory, "memory.sqlite")
            first = NORYXRuntime(
                memory_store_path=database,
                memory_store_cipher=self._cipher(),
                memory_store_key_id="runtime-memory-key",
            )
            item = MemoryItem(
                "execution:exec-1:final",
                {"answer": "classified payload"},
                kind="working",
                source="task-1",
                importance=0.7,
                execution_id="exec-1",
            )
            first.memory.put(item)
            self.assertEqual(first.memory.get(item.memory_id, execution_id="exec-1"), item)
            self.assertEqual(first.memory.list(execution_id="exec-1"), (item,))
            self.assertIsNone(first.memory.get(item.memory_id, execution_id="exec-2"))
            first.close()

            with open(database, "rb") as handle:
                database_bytes = handle.read()
            self.assertNotIn(b"classified payload", database_bytes)

            second = NORYXRuntime(
                memory_store_path=database,
                memory_store_cipher=self._cipher(),
                memory_store_key_id="runtime-memory-key",
            )
            self.assertEqual(second.memory.get(item.memory_id, execution_id="exec-1"), item)
            second.close()

    def test_runtime_requires_cipher_and_key_for_durable_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(TypeError):
                NORYXRuntime(memory_store_path=os.path.join(directory, "memory.sqlite"))


if __name__ == "__main__":
    unittest.main()
