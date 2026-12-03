from __future__ import annotations

from threading import RLock

from .contracts import AgentResult, TaskSpec, VerificationResult
from .supervisor import AgentDecision, AgentSupervisor
from .skill_qualification import SkillQualificationRegistry


class OperationalAgentFabric:
    """Canonical operational fabric with optional evidence-gated skill dispatch.

    Qualification is checked before dispatch and again when the result is
    admitted. It supplements, never replaces, identity, ActionGate, policy,
    security or output verification.
    """

    def __init__(
        self, router, verifier, audit=None,
        qualification_registry: SkillQualificationRegistry | None = None,
    ):
        if qualification_registry is not None and not isinstance(
            qualification_registry, SkillQualificationRegistry
        ):
            raise TypeError("invalid_skill_qualification_registry")
        self.router = router
        self.verifier = verifier
        self.audit = audit
        self.qualification_registry = qualification_registry
        self.supervisor = AgentSupervisor(router, verifier, audit=audit)
        self._next_by_skill: dict[str, int] = {}
        self._lock = RLock()

    def available(self) -> tuple[str, ...]:
        return tuple(self.router.available())

    def online(self) -> tuple[str, ...]:
        result = []
        for agent_id in self.available():
            try:
                agent = self.router.get(agent_id)
                if self.router.identity_is_trusted(agent_id) and agent is not None:
                    result.append(agent_id)
            except Exception:
                continue
        return tuple(result)

    @staticmethod
    def _required_skill_version(task: TaskSpec) -> str:
        constraints = task.constraints
        version = constraints.get("_noryx7_skill_version", "1") if isinstance(constraints, dict) else "1"
        if not isinstance(version, str) or not version.strip() or len(version.encode("utf-8")) > 64:
            raise ValueError("invalid_required_skill_version")
        return version

    def _qualified_candidates(
        self, skill: str, version: str, preferred: str | None,
    ) -> tuple[str, ...]:
        registry = self.qualification_registry
        if registry is None:
            return ()
        eligible = tuple(sorted(
            agent_id for agent_id in self.available()
            if registry.is_eligible(agent_id, skill, version)
        ))
        if not eligible:
            return ()
        with self._lock:
            if preferred in eligible:
                start = eligible.index(preferred)
            else:
                start = self._next_by_skill.get(skill, 0) % len(eligible)
            candidates = eligible[start:] + eligible[:start]
            self._next_by_skill[skill] = (start + 1) % len(eligible)
        return candidates

    def select(self, task: TaskSpec, preferred=None):
        if self.qualification_registry is None:
            selected, decision = self.supervisor.select(task, preferred=preferred)
        else:
            if not isinstance(task, TaskSpec) or not task.is_well_formed():
                return None, AgentDecision("", False, "invalid_task")
            skill = task.task_type
            try:
                skill_version = self._required_skill_version(task)
            except ValueError:
                return None, AgentDecision("", False, "invalid_required_skill_version")
            candidates = self._qualified_candidates(skill, skill_version, preferred)
            if not candidates:
                decision = AgentDecision("", False, "agent_skill_not_qualified")
                selected = None
            else:
                selected, decision = None, AgentDecision("", False, "qualified_agent_unavailable")
                for agent_id in candidates:
                    selected, candidate_decision = self.supervisor.select(task, preferred=agent_id)
                    if candidate_decision.accepted and selected is not None:
                        decision = candidate_decision
                        break
                    decision = candidate_decision

        if self.audit and decision.accepted:
            self.audit.record(
                "operational_fabric_dispatch_selected",
                task_id=task.task_id,
                execution_id=task.execution_id,
                agent_id=decision.agent_id,
                qualification_required=self.qualification_registry is not None,
                required_skill_version=self._required_skill_version(task) if self.qualification_registry is not None else None,
            )
        elif self.audit:
            self.audit.record(
                "operational_fabric_dispatch_rejected",
                task_id=getattr(task, "task_id", None),
                execution_id=getattr(task, "execution_id", ""),
                reason=decision.reason,
                qualification_required=self.qualification_registry is not None,
            )
        return selected, decision

    def admit(
        self, task: TaskSpec, result: AgentResult,
        *, selected_agent_id: str | None = None,
    ) -> VerificationResult:
        if self.qualification_registry is not None:
            if not isinstance(task, TaskSpec) or not isinstance(result, AgentResult):
                return VerificationResult(False, "agent_result", "invalid_qualification_context")
            try:
                skill_version = self._required_skill_version(task)
            except ValueError:
                return VerificationResult(False, "agent_result", "invalid_required_skill_version")
            if not self.qualification_registry.is_eligible(result.agent_id, task.task_type, skill_version):
                return VerificationResult(False, "agent_result", "agent_skill_qualification_revoked")
        check = self.supervisor.admit(task, result, selected_agent_id=selected_agent_id)
        if self.audit:
            self.audit.record(
                "operational_fabric_result_admitted" if check.valid else "operational_fabric_result_rejected",
                task_id=getattr(task, "task_id", None),
                execution_id=getattr(task, "execution_id", ""),
                agent_id=getattr(result, "agent_id", None),
                reason=check.reason,
            )
        return check

    def dispatch(self, task: TaskSpec, preferred=None):
        """Dispatch one bounded task through the canonical fabric and admit its result."""
        selected, decision = self.select(task, preferred=preferred)
        if not decision.accepted or selected is None:
            return None, VerificationResult(False, "allocation", decision.reason)
        try:
            result = selected.run(task)
        except Exception:
            return None, VerificationResult(False, "execution", "agent_execution_failure")
        admission = self.admit(task, result, selected_agent_id=selected.agent_id)
        return result, admission

    def status(self) -> dict[str, object]:
        return {
            "available": self.available(),
            "online": self.online(),
            "count": len(self.available()),
            "qualification_enforced": self.qualification_registry is not None,
        }
