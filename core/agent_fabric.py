from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Callable

from .agent_core import AgentCore, AgentInput, AgentPhase, AgentResponse
from .agent_skills import AgentSkillRegistry
from .identity import AgentIdentity, IdentityRegistry
from .skill_qualification import SkillQualificationRegistry

MAX_FABRIC_AGENTS = 1024
_PRINCIPAL_CONTEXT_KEY = "noryx7_principal_id"


@dataclass(frozen=True)
class AgentBinding:
    agent: AgentCore
    identity: AgentIdentity
    skills: tuple[str, ...]

    def __post_init__(self):
        if not isinstance(self.agent, AgentCore):
            raise TypeError("agent must be AgentCore")
        if not isinstance(self.identity, AgentIdentity):
            raise TypeError("identity must be AgentIdentity")
        if self.identity.agent_id != self.agent.agent_id:
            raise ValueError("agent identity mismatch")
        if not self.identity.is_well_formed():
            raise ValueError("invalid agent identity")
        if not self.skills or len(set(self.skills)) != len(self.skills) or any(
            not isinstance(skill, str) or not skill for skill in self.skills
        ):
            raise ValueError("invalid agent skills")


class AgentFabric:
    """Bounded native-agent fabric with identity, skill and principal gates."""

    def __init__(
        self,
        skills: AgentSkillRegistry,
        identities: IdentityRegistry,
        authorize_principal: Callable[[str, AgentBinding, AgentInput], bool],
        max_agents: int = MAX_FABRIC_AGENTS,
        qualification_registry: SkillQualificationRegistry | None = None,
        *, protected_dispatch: bool = False,
    ) -> None:
        if (
            not isinstance(skills, AgentSkillRegistry)
            or not isinstance(identities, IdentityRegistry)
            or not callable(authorize_principal)
            or (qualification_registry is not None and not isinstance(qualification_registry, SkillQualificationRegistry))
            or type(protected_dispatch) is not bool
        ):
            raise TypeError("invalid fabric dependencies")
        if (
            not isinstance(max_agents, int)
            or isinstance(max_agents, bool)
            or max_agents < 1
            or max_agents > MAX_FABRIC_AGENTS
        ):
            raise ValueError("invalid fabric capacity")
        self._skills = skills
        self._identities = identities
        self._authorize_principal = authorize_principal
        self._qualification_registry = qualification_registry
        self._protected_dispatch = protected_dispatch
        self._max_agents = max_agents
        self._bindings: dict[str, AgentBinding] = {}
        self._next_by_skill: dict[str | None, int] = {}
        self._lock = RLock()

    def register(self, binding: AgentBinding) -> None:
        if not isinstance(binding, AgentBinding):
            raise TypeError("binding must be AgentBinding")
        for skill in binding.skills:
            if not self._skills.has(skill):
                raise ValueError("unknown agent skill")
        if not self._identities.is_trusted(binding.identity):
            raise PermissionError("agent identity is not trusted")
        with self._lock:
            if binding.agent.agent_id in self._bindings:
                raise ValueError("duplicate agent")
            if len(self._bindings) >= self._max_agents:
                raise OverflowError("agent fabric capacity exceeded")
            if self._protected_dispatch:
                # Bind only after registration preconditions pass, and under
                # the same lock as publication of the protected binding.
                binding.agent._bind_protected_dispatch()
            self._bindings[binding.agent.agent_id] = binding

    def dispatch(
        self,
        principal_id: str,
        request: AgentInput,
        required_skill: str | None = None,
    ) -> AgentResponse:
        if self._protected_dispatch:
            raise PermissionError("agent_fabric_requires_canonical_worker_dispatch")
        if not isinstance(principal_id, str) or not principal_id:
            raise ValueError("principal_id must be non-empty")
        if not isinstance(request, AgentInput):
            raise TypeError("request must be AgentInput")
        if required_skill is not None and not self._skills.has(required_skill):
            raise ValueError("unknown agent skill")
        context_principal = request.context.get(_PRINCIPAL_CONTEXT_KEY)
        if context_principal is not None and context_principal != principal_id:
            raise PermissionError("principal spoofing rejected")
        bound_context = dict(request.context)
        bound_context[_PRINCIPAL_CONTEXT_KEY] = principal_id
        bound_request = AgentInput(request.content, request.mode, bound_context)

        # Rotate among agents eligible for this skill. The cursor is advanced
        # atomically before policy callbacks and execution, so concurrent calls
        # don't all begin with the same lexicographically first candidate.
        with self._lock:
            eligible_ids = tuple(sorted(
                agent_id
                for agent_id, binding in self._bindings.items()
                if (
                    (required_skill is None or required_skill in binding.skills)
                    and (
                        self._qualification_registry is None
                        or (
                            required_skill is not None
                            and self._qualification_registry.is_eligible(agent_id, required_skill)
                        )
                    )
                )
            ))
            if not eligible_ids:
                raise PermissionError("no_authorized_agent")
            start = self._next_by_skill.get(required_skill, 0) % len(eligible_ids)
            candidate_ids = eligible_ids[start:] + eligible_ids[:start]
            self._next_by_skill[required_skill] = (start + 1) % len(eligible_ids)
            candidates = tuple(self._bindings[agent_id] for agent_id in candidate_ids)

        for binding in candidates:
            if binding.agent.phase is AgentPhase.FAILED:
                continue
            if not self._identities.is_trusted(binding.identity):
                continue
            try:
                authorized = self._authorize_principal(
                    principal_id, binding, bound_request
                ) is True
            except Exception:
                authorized = False
            if not authorized:
                continue
            # Principal authorization may call an external policy adapter.
            # Re-read the identity trust anchor after that callback so a
            # revocation performed during authorization cannot be followed
            # by dispatch on the stale pre-callback trust decision.
            if not self._identities.is_trusted(binding.identity):
                continue
            if (
                self._qualification_registry is not None
                and (
                    required_skill is None
                    or not self._qualification_registry.is_eligible(
                        binding.agent.agent_id, required_skill,
                    )
                )
            ):
                continue
            return binding.agent.run(bound_request)
        raise PermissionError("no_authorized_agent")
