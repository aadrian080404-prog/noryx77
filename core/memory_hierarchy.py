"""Bounded L0-L5 memory hierarchy with explicit promotion."""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from threading import RLock


class MemoryLevel(IntEnum):
    L0 = 0
    L1 = 1
    L2 = 2
    L3 = 3
    L4 = 4
    L5 = 5


@dataclass(frozen=True)
class MemoryRecord:
    key: str
    value: str
    level: MemoryLevel


class MemoryHierarchy:
    """In-process bounded tier index; persistence is provided by other stores."""

    MAX_KEY_BYTES = 256
    MAX_VALUE_BYTES = 1_000_000

    def __init__(self, max_records: int = 100_000):
        if type(max_records) is not int or not 1 <= max_records <= 1_000_000:
            raise ValueError("invalid_memory_capacity")
        self._max = max_records
        self._data: dict[str, MemoryRecord] = {}
        self._lock = RLock()

    @classmethod
    def _validate_record(cls, record: MemoryRecord) -> None:
        if type(record) is not MemoryRecord:
            raise TypeError("memory_record_required")
        if type(record.key) is not str or not record.key:
            raise ValueError("invalid_memory_key")
        if type(record.value) is not str:
            raise ValueError("invalid_memory_value")
        if type(record.level) is not MemoryLevel:
            raise ValueError("invalid_memory_level")
        try:
            key_size = len(record.key.encode("utf-8", errors="strict"))
            value_size = len(record.value.encode("utf-8", errors="strict"))
        except UnicodeEncodeError:
            raise ValueError("invalid_memory_record_unicode") from None
        if key_size > cls.MAX_KEY_BYTES or value_size > cls.MAX_VALUE_BYTES:
            raise ValueError("invalid_memory_record_size")

    def put(self, record: MemoryRecord) -> None:
        self._validate_record(record)
        with self._lock:
            if record.key not in self._data and len(self._data) >= self._max:
                raise MemoryError("memory_capacity_reached")
            self._data[record.key] = record

    def get(self, key: str) -> MemoryRecord | None:
        if type(key) is not str:
            return None
        try:
            if not key or len(key.encode("utf-8", errors="strict")) > self.MAX_KEY_BYTES:
                return None
        except UnicodeEncodeError:
            return None
        with self._lock:
            return self._data.get(key)

    def promote(self, key: str, level: MemoryLevel) -> MemoryRecord:
        if type(key) is not str or not key:
            raise ValueError("invalid_memory_key")
        if type(level) is not MemoryLevel:
            raise ValueError("invalid_memory_level")
        with self._lock:
            old = self._data[key]
            promoted = MemoryRecord(old.key, old.value, level)
            self._data[key] = promoted
            return promoted
