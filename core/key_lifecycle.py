"""Explicit key lifecycle state machine for production key boundaries.

Key material remains outside NORYX7. The lifecycle manager tracks identity and
policy metadata only; an external KMS/HSM is responsible for key material.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from threading import RLock


class KeyState(str, Enum):
    ACTIVE = "active"
    RETIRING = "retiring"
    REVOKED = "revoked"


@dataclass(frozen=True)
class KeyRecord:
    key_id: str
    version: int
    state: KeyState


class ExternalKeyBoundary:
    """Interface implemented by a KMS/HSM adapter; never stores raw keys here."""

    def get_key(self, key_id: str, version: int) -> bytes:
        raise NotImplementedError


class KeyLifecycle:
    """Fail-closed lifecycle for rotation and revocation metadata."""

    def __init__(self) -> None:
        self._records: dict[str, KeyRecord] = {}
        self._history: dict[tuple[str, int], KeyRecord] = {}
        self._lock = RLock()

    @staticmethod
    def _validate_key_id(key_id: str) -> None:
        if type(key_id) is not str or not key_id.strip():
            raise ValueError("invalid_key_id")

    def register(self, key_id: str, *, version: int = 1) -> KeyRecord:
        self._validate_key_id(key_id)
        if type(version) is not int or version < 1:
            raise ValueError("invalid_key_version")
        with self._lock:
            if key_id in self._records:
                raise ValueError("key_id_already_registered")
            record = KeyRecord(key_id, version, KeyState.ACTIVE)
            self._records[key_id] = record
            self._history[(key_id, version)] = record
            return record

    def rotate(self, key_id: str) -> KeyRecord:
        self._validate_key_id(key_id)
        with self._lock:
            current = self._records.get(key_id)
            if current is None:
                raise KeyError("unknown_key_id")
            if current.state is KeyState.REVOKED:
                raise PermissionError("revoked_key_cannot_rotate")
            if current.state is KeyState.RETIRING:
                raise PermissionError("retiring_key_cannot_reactivate")
            retiring = KeyRecord(key_id, current.version, KeyState.RETIRING)
            record = KeyRecord(key_id, current.version + 1, KeyState.ACTIVE)
            self._history[(key_id, current.version)] = retiring
            self._history[(key_id, record.version)] = record
            self._records[key_id] = record
            return record

    def retire(self, key_id: str) -> KeyRecord:
        self._validate_key_id(key_id)
        with self._lock:
            current = self._records.get(key_id)
            if current is None:
                raise KeyError("unknown_key_id")
            if current.state is KeyState.REVOKED:
                raise PermissionError("revoked_key_cannot_retire")
            record = KeyRecord(key_id, current.version, KeyState.RETIRING)
            self._records[key_id] = record
            self._history[(key_id, current.version)] = record
            return record

    def revoke(self, key_id: str) -> KeyRecord:
        self._validate_key_id(key_id)
        with self._lock:
            current = self._records.get(key_id)
            if current is None:
                raise KeyError("unknown_key_id")
            record = KeyRecord(key_id, current.version, KeyState.REVOKED)
            self._records[key_id] = record
            self._history[(key_id, current.version)] = record
            return record

    def require_active(self, key_id: str) -> KeyRecord:
        self._validate_key_id(key_id)
        with self._lock:
            record = self._records.get(key_id)
            if record is None:
                raise KeyError("unknown_key_id")
            if record.state is not KeyState.ACTIVE:
                raise PermissionError("key_not_active")
            return record

    def get_version(self, key_id: str, version: int) -> KeyRecord:
        self._validate_key_id(key_id)
        if type(version) is not int or version < 1:
            raise ValueError("invalid_key_version")
        with self._lock:
            record = self._history.get((key_id, version))
            if record is None:
                raise KeyError("unknown_key_version")
            return record

    def snapshot(self) -> tuple[KeyRecord, ...]:
        """Return the current version of each logical key identifier."""
        with self._lock:
            return tuple(self._records[key] for key in sorted(self._records))

    def history(self) -> tuple[KeyRecord, ...]:
        """Return every tracked version, including retired and revoked versions."""
        with self._lock:
            return tuple(self._history[key] for key in sorted(self._history, key=lambda item: (item[0], item[1])))
