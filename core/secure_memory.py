"""Encrypted persistence adapter for NORYX7 memory records.

Working memory remains in trusted process memory for efficiency. This adapter is
for long-term/suspended persistence: plaintext is serialized only at the API
boundary and the backing store retains authenticated ciphertext only.
"""

from __future__ import annotations

import json
from contextlib import nullcontext
from math import isfinite
from typing import Any

from .crypto import AuthenticatedCipher, EncryptedEnvelope
from .memory import MemoryItem
from .secure_storage import EncryptedRecordStore, StoredCiphertext
from .key_lifecycle import KeyLifecycle


SCHEMA_VERSION = 1
_MEMORY_KINDS = {"working", "local", "edge", "cloud", "long_term", "suspended"}


def _unique_json_object(pairs):
    """Reject duplicate JSON object keys at every nesting level."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def _valid_utf8_identifier(value: object, *, allow_empty: bool = False) -> bool:
    if type(value) is not str:
        return False
    if not allow_empty and not value.strip():
        return False
    try:
        return len(value.encode("utf-8")) <= 256
    except UnicodeEncodeError:
        return False


class EncryptedMemoryStore:
    """Persist JSON-compatible MemoryItems through the encrypted record store."""

    def __init__(
        self,
        cipher: AuthenticatedCipher,
        *,
        namespace: str = "memory",
        max_items: int = 10_000,
        sqlite_path: str | None = None,
        key_id: str | None = None,
        require_persistent: bool = False,
        key_lifecycle: KeyLifecycle | None = None,
    ):
        if key_lifecycle is not None and type(key_lifecycle) is not KeyLifecycle:
            raise TypeError("invalid_memory_key_lifecycle")
        if key_lifecycle is not None and key_id is None:
            raise ValueError("memory_key_lifecycle_requires_default_key_id")
        if key_id is not None and (type(key_id) is not str or not key_id.strip()):
            raise ValueError("invalid_default_memory_key_id")
        if type(require_persistent) is not bool:
            raise ValueError("invalid_persistent_memory_policy")
        if require_persistent and (sqlite_path is None or key_id is None):
            raise ValueError("persistent_encrypted_memory_configuration_required")
        self._default_key_id = key_id
        self._key_lifecycle = key_lifecycle
        self._store = EncryptedRecordStore(
            cipher,
            namespace=namespace,
            max_records=max_items,
            sqlite_path=sqlite_path,
        )

    @property
    def key_lifecycle_configured(self) -> bool:
        """Whether writes are gated by the configured key lifecycle."""
        return self._key_lifecycle is not None

    def _require_active_key(self, key_id: str) -> None:
        if self._key_lifecycle is not None:
            self._key_lifecycle.require_active(key_id)

    @property
    def persistent(self) -> bool:
        """Whether encrypted memory uses durable ciphertext backing."""
        return self._store.persistent

    @staticmethod
    def _serialize(item: MemoryItem) -> bytes:
        if type(item) is not MemoryItem:
            raise ValueError("memory_item_required")
        if (
            not _valid_utf8_identifier(item.memory_id)
            or type(item.kind) is not str
            or item.kind not in _MEMORY_KINDS
            or type(item.source) is not str
            or not _valid_utf8_identifier(item.execution_id, allow_empty=True)
        ):
            raise ValueError("invalid_memory_metadata")
        if (
            type(item.importance) not in (int, float)
            or not isfinite(float(item.importance))
            or not 0.0 <= float(item.importance) <= 1.0
        ):
            raise ValueError("invalid_memory_importance")
        payload = {
            "schema_version": SCHEMA_VERSION,
            "memory_id": item.memory_id,
            "content": item.content,
            "kind": item.kind,
            "source": item.source,
            "importance": float(item.importance),
            "execution_id": item.execution_id,
        }
        try:
            return json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError, UnicodeEncodeError) as exc:
            raise ValueError("memory_content_not_persistable") from exc

    @staticmethod
    def _deserialize(record_id: str, plaintext: bytes) -> MemoryItem:
        try:
            payload: Any = json.loads(
                plaintext.decode("utf-8"),
                object_pairs_hook=_unique_json_object,
                parse_constant=lambda _value: (_ for _ in ()).throw(ValueError("non_finite_json_number")),
            )
        except (UnicodeDecodeError, ValueError) as exc:
            raise ValueError("invalid_persisted_memory") from exc
        required_fields = {
            "schema_version", "memory_id", "content", "kind", "source", "importance",
        }
        allowed_fields = required_fields | {"execution_id"}
        if type(payload) is not dict or set(payload) not in (required_fields, allowed_fields):
            raise ValueError("invalid_persisted_memory")
        if type(payload.get("schema_version")) is not int or payload.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("invalid_persisted_memory_schema")

        memory_id = payload["memory_id"]
        if not _valid_utf8_identifier(memory_id) or not _valid_utf8_identifier(record_id):
            raise ValueError("invalid_persisted_memory")
        if memory_id != record_id:
            raise ValueError("memory_identity_mismatch")

        execution_id = payload.get("execution_id", "")
        if not _valid_utf8_identifier(execution_id, allow_empty=True):
            raise ValueError("invalid_persisted_memory")
        if type(payload.get("kind")) is not str or payload["kind"] not in _MEMORY_KINDS:
            raise ValueError("invalid_persisted_memory")
        if type(payload.get("source")) is not str:
            raise ValueError("invalid_persisted_memory")
        importance = payload["importance"]
        if (
            type(importance) not in (int, float)
            or not isfinite(float(importance))
            or not 0.0 <= float(importance) <= 1.0
        ):
            raise ValueError("invalid_persisted_memory")
        return MemoryItem(
            memory_id=memory_id,
            content=payload["content"],
            kind=payload["kind"],
            source=payload["source"],
            importance=importance,
            execution_id=execution_id,
        )

    def put(self, item: MemoryItem, *, key_id: str | None = None) -> None:
        selected_key_id = self._default_key_id if key_id is None else key_id
        if type(selected_key_id) is not str or not selected_key_id.strip():
            raise ValueError("memory_key_id_required")
        guard = (
            self._key_lifecycle.active_key_guard(selected_key_id)
            if self._key_lifecycle is not None else nullcontext()
        )
        with guard:
            serialized = self._serialize(item)
            self._store.put(item.memory_id, serialized, key_id=selected_key_id)

    def put_many(
        self, items: tuple[MemoryItem, ...] | list[MemoryItem],
        *, key_id: str | None = None,
    ) -> None:
        """Validate, encrypt and publish a memory batch as one storage transaction."""
        selected_key_id = self._default_key_id if key_id is None else key_id
        if type(selected_key_id) is not str or not selected_key_id.strip():
            raise ValueError("memory_key_id_required")
        if type(items) not in (tuple, list) or not items:
            raise ValueError("memory_batch_required")
        guard = (
            self._key_lifecycle.active_key_guard(selected_key_id)
            if self._key_lifecycle is not None else nullcontext()
        )
        with guard:
            records = []
            seen = set()
            for item in items:
                if type(item) is not MemoryItem:
                    raise ValueError("memory_item_required")
                if item.memory_id in seen:
                    raise ValueError("duplicate_memory_batch_id")
                seen.add(item.memory_id)
                records.append((item.memory_id, self._serialize(item), selected_key_id))
            self._store.put_many(tuple(records))

    def put_many_if_absent(
        self, items: tuple[MemoryItem, ...] | list[MemoryItem],
        *, key_id: str | None = None,
    ) -> int:
        """Insert missing committed records without overwriting existing memory."""
        selected_key_id = self._default_key_id if key_id is None else key_id
        if type(selected_key_id) is not str or not selected_key_id.strip():
            raise ValueError("memory_key_id_required")
        if type(items) not in (tuple, list) or not items:
            raise ValueError("memory_batch_required")
        guard = (
            self._key_lifecycle.active_key_guard(selected_key_id)
            if self._key_lifecycle is not None else nullcontext()
        )
        with guard:
            records = []
            seen = set()
            for item in items:
                if type(item) is not MemoryItem:
                    raise ValueError("memory_item_required")
                if item.memory_id in seen:
                    raise ValueError("duplicate_memory_batch_id")
                seen.add(item.memory_id)
                records.append((item.memory_id, self._serialize(item), selected_key_id))
            try:
                return self._store.put_many_if_absent(tuple(records))
            except ValueError as exc:
                if str(exc) == "encrypted_record_conflict":
                    raise ValueError("committed_memory_record_conflict") from None
                raise

    def list(self, kind: str | None = None, *, execution_id: str | None = None) -> tuple[MemoryItem, ...]:
        """Return decrypted records using the MemoryStore read contract."""
        if kind is not None and (type(kind) is not str or kind not in _MEMORY_KINDS):
            raise ValueError("invalid_memory_kind_filter")
        if execution_id is not None and not _valid_utf8_identifier(execution_id):
            raise ValueError("invalid_memory_execution_filter")
        items = []
        for record in self._store.snapshot_ciphertext():
            item = self.get(record.record_id, execution_id=execution_id)
            if item is not None and (kind is None or item.kind == kind):
                items.append(item)
        return tuple(items)

    def get(self, memory_id: str, *, execution_id: str | None = None) -> MemoryItem | None:
        if not _valid_utf8_identifier(memory_id):
            raise ValueError("invalid_memory_id")
        if execution_id is not None and not _valid_utf8_identifier(execution_id):
            raise ValueError("invalid_memory_execution_id")
        plaintext = self._store.get(memory_id)
        if plaintext is None:
            return None
        item = self._deserialize(memory_id, plaintext)
        if execution_id is not None and (
            not item.execution_id or item.execution_id != execution_id
        ):
            return None
        return item

    def delete(self, memory_id: str) -> bool:
        if not _valid_utf8_identifier(memory_id):
            raise ValueError("invalid_memory_id")
        return self._store.delete(memory_id)

    def __len__(self) -> int:
        return len(self._store)

    def snapshot_ciphertext(self) -> tuple[StoredCiphertext, ...]:
        return self._store.snapshot_ciphertext()

    def close(self) -> None:
        """Close the optional durable backend connection."""
        self._store.close()
