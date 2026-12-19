from copy import deepcopy
from dataclasses import dataclass
from math import isfinite
from threading import RLock
from typing import Any


@dataclass(frozen=True)
class MemoryItem:
    memory_id: str
    content: Any
    kind: str = "working"
    source: str = ""
    importance: float = 0.0
    execution_id: str = ""


class MemoryStore:
    """Deterministic bounded store with explicit validation and execution isolation."""

    VALID_KINDS = {"working", "local", "edge", "cloud", "long_term", "suspended"}
    MAX_MEMORY_ID_BYTES = 256
    MAX_EXECUTION_ID_BYTES = 256

    def __init__(self, max_items: int = 10_000):
        if type(max_items) is not int or max_items < 1:
            raise ValueError("max_items must be a positive integer")
        self.max_items = max_items
        self._items: dict[str, MemoryItem] = {}
        self._lock = RLock()

    @classmethod
    def _valid_execution_id(cls, execution_id: str, *, allow_empty: bool = True) -> bool:
        if type(execution_id) is not str:
            return False
        if not allow_empty and not execution_id.strip():
            return False
        try:
            return len(execution_id.encode("utf-8", errors="strict")) <= cls.MAX_EXECUTION_ID_BYTES
        except UnicodeEncodeError:
            return False

    @classmethod
    def _valid_memory_id(cls, memory_id: str) -> bool:
        if type(memory_id) is not str or not memory_id:
            return False
        try:
            return len(memory_id.encode("utf-8", errors="strict")) <= cls.MAX_MEMORY_ID_BYTES
        except UnicodeEncodeError:
            return False

    def put(self, item: MemoryItem) -> None:
        if type(item) is not MemoryItem or not self._valid_memory_id(item.memory_id):
            raise ValueError("valid memory item with memory_id required")
        if type(item.kind) is not str or item.kind not in self.VALID_KINDS:
            raise ValueError("unsupported memory kind")
        if type(item.source) is not str:
            raise ValueError("memory source must be text")
        if not self._valid_execution_id(item.execution_id):
            raise ValueError("invalid memory execution identity")
        if type(item.importance) not in (int, float):
            raise ValueError("memory importance must be numeric")
        if not isfinite(float(item.importance)) or not 0.0 <= float(item.importance) <= 1.0:
            raise ValueError("memory importance must be between 0 and 1")
        try:
            isolated = deepcopy(item)
        except Exception as exc:
            raise ValueError("memory content must be copyable") from exc
        with self._lock:
            if item.memory_id not in self._items and len(self._items) >= self.max_items:
                raise MemoryError("memory_capacity_exceeded")
            self._items[item.memory_id] = isolated

    def put_many(self, items: tuple[MemoryItem, ...] | list[MemoryItem]) -> None:
        """Atomically publish a bounded batch of memory items."""
        if type(items) not in (tuple, list) or not items:
            raise ValueError("memory_batch_required")
        prepared: dict[str, MemoryItem] = {}
        for item in items:
            if not isinstance(item, MemoryItem) or not self._valid_memory_id(item.memory_id):
                raise ValueError("valid memory item with memory_id required")
            if item.kind not in self.VALID_KINDS:
                raise ValueError("unsupported memory kind")
            if not isinstance(item.source, str):
                raise ValueError("memory source must be text")
            if not self._valid_execution_id(item.execution_id):
                raise ValueError("invalid memory execution identity")
            if isinstance(item.importance, bool) or not isinstance(item.importance, (int, float)):
                raise ValueError("memory importance must be numeric")
            if not isfinite(float(item.importance)) or not 0.0 <= float(item.importance) <= 1.0:
                raise ValueError("memory importance must be between 0 and 1")
            if item.memory_id in prepared:
                raise ValueError("duplicate_memory_batch_id")
            try:
                prepared[item.memory_id] = deepcopy(item)
            except Exception as exc:
                raise ValueError("memory content must be copyable") from exc
        with self._lock:
            additions = sum(memory_id not in self._items for memory_id in prepared)
            if len(self._items) + additions > self.max_items:
                raise MemoryError("memory_capacity_exceeded")
            updated = dict(self._items)
            updated.update(prepared)
            self._items = updated

    def put_many_if_absent(self, items: tuple[MemoryItem, ...] | list[MemoryItem]) -> int:
        """Atomically insert missing records; exact replays are no-ops."""
        if type(items) not in (tuple, list) or not items:
            raise ValueError("memory_batch_required")
        prepared: dict[str, MemoryItem] = {}
        for item in items:
            if not isinstance(item, MemoryItem) or not self._valid_memory_id(item.memory_id):
                raise ValueError("valid memory item with memory_id required")
            if item.kind not in self.VALID_KINDS:
                raise ValueError("unsupported memory kind")
            if not isinstance(item.source, str):
                raise ValueError("memory source must be text")
            if not self._valid_execution_id(item.execution_id):
                raise ValueError("invalid memory execution identity")
            if isinstance(item.importance, bool) or not isinstance(item.importance, (int, float)):
                raise ValueError("memory importance must be numeric")
            if not isfinite(float(item.importance)) or not 0.0 <= float(item.importance) <= 1.0:
                raise ValueError("memory importance must be between 0 and 1")
            if item.memory_id in prepared:
                raise ValueError("duplicate_memory_batch_id")
            try:
                prepared[item.memory_id] = deepcopy(item)
            except Exception as exc:
                raise ValueError("memory content must be copyable") from exc
        with self._lock:
            missing = {}
            for memory_id, item in prepared.items():
                existing = self._items.get(memory_id)
                if existing is None:
                    missing[memory_id] = item
                elif existing != item:
                    raise ValueError("committed_memory_record_conflict")
            if len(self._items) + len(missing) > self.max_items:
                raise MemoryError("memory_capacity_exceeded")
            updated = dict(self._items)
            updated.update(missing)
            self._items = updated
            return len(missing)

    def get(self, memory_id: str, *, execution_id: str | None = None):
        if not self._valid_memory_id(memory_id):
            return None
        if execution_id is not None and not self._valid_execution_id(execution_id, allow_empty=False):
            return None
        with self._lock:
            item = self._items.get(memory_id)
            if item is None:
                return None
            if execution_id is not None and (not item.execution_id or item.execution_id != execution_id):
                return None
            try:
                return deepcopy(item)
            except Exception as exc:
                raise RuntimeError("memory isolation failure") from exc

    def list(self, kind: str | None = None, *, execution_id: str | None = None):
        if kind is not None and kind not in self.VALID_KINDS:
            return ()
        if execution_id is not None and not self._valid_execution_id(execution_id, allow_empty=False):
            return ()
        with self._lock:
            try:
                return tuple(
                    deepcopy(x)
                    for x in self._items.values()
                    if (kind is None or x.kind == kind)
                    and (execution_id is None or x.execution_id == execution_id)
                    and (execution_id is None or bool(x.execution_id))
                )
            except Exception as exc:
                raise RuntimeError("memory isolation failure") from exc

    def delete(self, memory_id: str) -> bool:
        if not self._valid_memory_id(memory_id):
            return False
        with self._lock:
            return self._items.pop(memory_id, None) is not None

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)
