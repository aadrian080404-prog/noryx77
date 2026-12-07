"""Evidence-gated qualification lifecycle for NORYX7 agent skills.

Qualification is deliberately separate from authorization: an approved skill
may be considered for dispatch, but every request still passes principal,
identity and ActionGate policy checks.
"""
from __future__ import annotations

from dataclasses import dataclass
import sqlite3
from threading import RLock
from typing import Callable
import re

_VALID_STATES = frozenset({
    "proposed", "sandboxed", "tested", "approved", "monitored",
    "suspended", "revoked",
})
_HEX_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_TERMINAL = frozenset({"revoked"})


@dataclass(frozen=True)
class SkillQualification:
    agent_id: str
    skill_name: str
    version: str
    status: str
    evidence_digest: str
    actor_id: str
    revision: int


class SkillQualificationRegistry:
    """Thread-safe qualification ledger; no transition grants execution authority."""

    def __init__(
        self,
        *,
        authorize_approver: Callable[[str, str, str, str], bool] | None = None,
        sqlite_path: str | None = None,
    ) -> None:
        if sqlite_path is not None and (
            type(sqlite_path) is not str or not sqlite_path.strip() or sqlite_path == ":memory:"
        ):
            raise ValueError("durable_skill_qualification_path_required")
        self._authorize_approver = authorize_approver
        self._records: dict[tuple[str, str, str], SkillQualification] = {}
        self._lock = RLock()
        self._closed = False
        self._db = None
        if sqlite_path is not None:
            self._db = sqlite3.connect(sqlite_path, timeout=30, isolation_level=None, check_same_thread=False)
            self._db.execute("PRAGMA journal_mode=WAL")
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS skill_qualifications ("
                "agent_id TEXT NOT NULL, skill_name TEXT NOT NULL, version TEXT NOT NULL, "
                "status TEXT NOT NULL, evidence_digest TEXT NOT NULL, actor_id TEXT NOT NULL, "
                "revision INTEGER NOT NULL, PRIMARY KEY(agent_id, skill_name, version))"
            )
            for row in self._db.execute(
                "SELECT agent_id, skill_name, version, status, evidence_digest, actor_id, revision "
                "FROM skill_qualifications"
            ):
                record = self._record_from_row(row)
                self._records[(record.agent_id, record.skill_name, record.version)] = record

    @classmethod
    def _record_from_row(cls, row) -> SkillQualification:
        """Validate durable qualification evidence without SQLite coercion."""
        try:
            if type(row) is not tuple or len(row) != 7:
                raise ValueError
            agent_id, skill_name, version, status, evidence_digest, actor_id, revision = row
            if (
                not all(cls._valid_text(value) for value in (agent_id, skill_name, version, actor_id))
                or type(status) is not str or status not in _VALID_STATES
                or type(evidence_digest) is not str
                or (evidence_digest and not cls._valid_digest(evidence_digest))
                or type(revision) is not int or revision < 1
            ):
                raise ValueError
            if status == "proposed" and evidence_digest:
                raise ValueError
            if status != "proposed" and not evidence_digest:
                raise ValueError
            return SkillQualification(
                agent_id, skill_name, version, status, evidence_digest, actor_id, revision,
            )
        except (TypeError, ValueError, UnicodeError):
            raise RuntimeError("persisted_skill_qualification_malformed") from None

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("skill_qualification_registry_closed")

    @staticmethod
    def _valid_text(value: str, limit: int = 256) -> bool:
        if type(value) is not str or not value.strip():
            return False
        try:
            return len(value.encode("utf-8")) <= limit
        except UnicodeEncodeError:
            return False

    @staticmethod
    def _valid_digest(value: str) -> bool:
        return type(value) is str and bool(_HEX_DIGEST.fullmatch(value))

    def propose(self, agent_id: str, skill_name: str, version: str, *, proposer_id: str) -> SkillQualification:
        if not all(self._valid_text(v) for v in (agent_id, skill_name, version, proposer_id)):
            raise ValueError("invalid_skill_qualification_identity")
        key = (agent_id, skill_name, version)
        with self._lock:
            self._ensure_open()
            if key in self._records:
                raise ValueError("skill_qualification_already_exists")
            record = SkillQualification(agent_id, skill_name, version, "proposed", "", proposer_id, 1)
            if self._db is not None:
                try:
                    self._db.execute(
                        "INSERT INTO skill_qualifications VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (record.agent_id, record.skill_name, record.version, record.status,
                         record.evidence_digest, record.actor_id, record.revision),
                    )
                except sqlite3.IntegrityError as exc:
                    raise ValueError("skill_qualification_already_exists") from exc
            self._records[key] = record
            return record

    def transition(
        self,
        agent_id: str,
        skill_name: str,
        version: str,
        *,
        expected_status: str,
        new_status: str,
        actor_id: str,
        evidence_digest: str,
        tests_passed: bool | None = None,
    ) -> SkillQualification:
        if not all(self._valid_text(v) for v in (agent_id, skill_name, version, actor_id)):
            raise ValueError("invalid_skill_qualification_identity")
        if (
            type(expected_status) is not str or expected_status not in _VALID_STATES
            or type(new_status) is not str or new_status not in _VALID_STATES
        ):
            raise ValueError("invalid_skill_qualification_status")
        if not self._valid_digest(evidence_digest):
            raise ValueError("qualification_evidence_digest_required")

        allowed = {
            "proposed": {"sandboxed", "suspended", "revoked"},
            "sandboxed": {"tested", "suspended", "revoked"},
            "tested": {"approved", "suspended", "revoked"},
            "approved": {"monitored", "suspended", "revoked"},
            "monitored": {"suspended", "revoked"},
            "suspended": {"sandboxed", "revoked"},
            "revoked": set(),
        }
        if new_status not in allowed[expected_status]:
            raise PermissionError("invalid_skill_qualification_transition")
        if new_status == "tested" and tests_passed is not True:
            raise PermissionError("passing_test_evidence_required")
        key = (agent_id, skill_name, version)
        with self._lock:
            self._ensure_open()
            current = self._records.get(key)
            if current is None:
                raise KeyError("skill_qualification_not_found")
            if current.status != expected_status:
                raise RuntimeError("skill_qualification_state_conflict")
            # Do not consult the approver for a stale or nonexistent transition.
            # Approval remains an additional gate, never a dispatch capability.
            if new_status == "approved":
                if actor_id == agent_id or self._authorize_approver is None:
                    raise PermissionError("independent_approver_required")
                try:
                    authorized = self._authorize_approver(
                        actor_id, agent_id, skill_name, evidence_digest
                    )
                except Exception:
                    authorized = False
                if authorized is not True:
                    raise PermissionError("skill_approval_not_authorized")
            updated = SkillQualification(
                agent_id, skill_name, version, new_status,
                evidence_digest, actor_id, current.revision + 1,
            )
            if self._db is not None:
                self._db.execute("BEGIN IMMEDIATE")
                try:
                    cursor = self._db.execute(
                        "UPDATE skill_qualifications SET status=?, evidence_digest=?, actor_id=?, revision=? "
                        "WHERE agent_id=? AND skill_name=? AND version=? AND status=? AND revision=?",
                        (updated.status, updated.evidence_digest, updated.actor_id, updated.revision,
                         agent_id, skill_name, version, expected_status, current.revision),
                    )
                    if cursor.rowcount != 1:
                        raise RuntimeError("skill_qualification_persistent_state_conflict")
                    self._db.execute("COMMIT")
                except Exception:
                    self._db.execute("ROLLBACK")
                    raise
            self._records[key] = updated
            return updated

    def get(self, agent_id: str, skill_name: str, version: str) -> SkillQualification | None:
        if not all(self._valid_text(value) for value in (agent_id, skill_name, version)):
            return None
        with self._lock:
            self._ensure_open()
            key = (agent_id, skill_name, version)
            if self._db is not None:
                row = self._db.execute(
                    "SELECT agent_id, skill_name, version, status, evidence_digest, actor_id, revision "
                    "FROM skill_qualifications WHERE agent_id=? AND skill_name=? AND version=?",
                    key,
                ).fetchone()
                if row is None:
                    self._records.pop(key, None)
                    return None
                record = self._record_from_row(row)
                self._records[key] = record
                return record
            return self._records.get(key)

    def is_eligible(self, agent_id: str, skill_name: str, version: str = "1") -> bool:
        if not all(self._valid_text(value) for value in (agent_id, skill_name, version)):
            return False
        record = self.get(agent_id, skill_name, version)
        return record is not None and record.status in {"approved", "monitored"}


    def close(self) -> None:
        """Close the optional durable qualification registry."""
        with self._lock:
            if self._db is not None and not self._closed:
                self._db.close()
            self._closed = True

    def __enter__(self) -> "SkillQualificationRegistry":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
