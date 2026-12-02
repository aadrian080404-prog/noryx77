"""Evidence-gated qualification lifecycle for NORYX7 agent skills.

Qualification is deliberately separate from authorization: an approved skill
may be considered for dispatch, but every request still passes principal,
identity and ActionGate policy checks.
"""
from __future__ import annotations

from dataclasses import dataclass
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
    ) -> None:
        self._authorize_approver = authorize_approver
        self._records: dict[tuple[str, str, str], SkillQualification] = {}
        self._lock = RLock()

    @staticmethod
    def _valid_text(value: str, limit: int = 256) -> bool:
        return isinstance(value, str) and bool(value.strip()) and len(value.encode("utf-8")) <= limit

    @staticmethod
    def _valid_digest(value: str) -> bool:
        return isinstance(value, str) and bool(_HEX_DIGEST.fullmatch(value))

    def propose(self, agent_id: str, skill_name: str, version: str, *, proposer_id: str) -> SkillQualification:
        if not all(self._valid_text(v) for v in (agent_id, skill_name, version, proposer_id)):
            raise ValueError("invalid_skill_qualification_identity")
        key = (agent_id, skill_name, version)
        with self._lock:
            if key in self._records:
                raise ValueError("skill_qualification_already_exists")
            record = SkillQualification(agent_id, skill_name, version, "proposed", "", proposer_id, 1)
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
        if expected_status not in _VALID_STATES or new_status not in _VALID_STATES:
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

        key = (agent_id, skill_name, version)
        with self._lock:
            current = self._records.get(key)
            if current is None:
                raise KeyError("skill_qualification_not_found")
            if current.status != expected_status:
                raise RuntimeError("skill_qualification_state_conflict")
            updated = SkillQualification(
                agent_id, skill_name, version, new_status,
                evidence_digest, actor_id, current.revision + 1,
            )
            self._records[key] = updated
            return updated

    def get(self, agent_id: str, skill_name: str, version: str) -> SkillQualification | None:
        with self._lock:
            return self._records.get((agent_id, skill_name, version))

    def is_eligible(self, agent_id: str, skill_name: str, version: str = "1") -> bool:
        record = self.get(agent_id, skill_name, version)
        return record is not None and record.status in {"approved", "monitored"}

