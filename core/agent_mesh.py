"""Bounded agent mesh with fair role routing and no shared authority."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from threading import RLock


class AgentRole(str, Enum):
    PRIMARY = "primary"
    RESEARCH = "research"
    CODE = "code"
    VERIFIER = "verifier"
    SECURITY = "security"


@dataclass(frozen=True)
class AgentNode:
    agent_id: str
    role: AgentRole
    personality_id: str | None = None


@dataclass(frozen=True)
class AgentTask:
    task_id: str
    objective: str
    required_role: AgentRole


class AgentMesh:
    """Role router with deterministic round-robin fairness.

    This is selection fairness only; it does not claim parallel execution,
    health scoring, leases, or distributed scheduling.
    """

    def __init__(self) -> None:
        self._nodes: dict[str, AgentNode] = {}
        self._next_by_role: dict[AgentRole, int] = {}
        self._lock = RLock()

    @staticmethod
    def _valid_text(value: object, *, max_bytes: int) -> bool:
        if type(value) is not str or not value.strip():
            return False
        try:
            return len(value.encode("utf-8", errors="strict")) <= max_bytes
        except UnicodeEncodeError:
            return False

    def register(self, node: AgentNode) -> None:
        if (
            type(node) is not AgentNode
            or not self._valid_text(node.agent_id, max_bytes=128)
            or type(node.role) is not AgentRole
            or (
                node.personality_id is not None
                and not self._valid_text(node.personality_id, max_bytes=128)
            )
        ):
            raise ValueError("invalid_or_duplicate_agent")
        with self._lock:
            if node.agent_id in self._nodes:
                raise ValueError("invalid_or_duplicate_agent")
            self._nodes[node.agent_id] = node

    def route(self, task: AgentTask) -> AgentNode:
        if (
            type(task) is not AgentTask
            or not self._valid_text(task.task_id, max_bytes=128)
            or not self._valid_text(task.objective, max_bytes=2048)
            or type(task.required_role) is not AgentRole
        ):
            raise ValueError("invalid_agent_task")
        with self._lock:
            candidates = tuple(sorted(
                (node for node in self._nodes.values() if node.role is task.required_role),
                key=lambda node: node.agent_id,
            ))
            if not candidates:
                raise LookupError("no_authorized_agent")
            start = self._next_by_role.get(task.required_role, 0) % len(candidates)
            selected = candidates[start]
            self._next_by_role[task.required_role] = (start + 1) % len(candidates)
            return selected
