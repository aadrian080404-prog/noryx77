from __future__ import annotations

from dataclasses import dataclass

from .identity import AgentIdentity
from threading import RLock
import math
import time


@dataclass(frozen=True)
class AgentRuntimeStatus:
    agent_id: str
    role: str
    state: str
    creator: str
    purpose: str
    capabilities: tuple[str, ...]
    last_heartbeat: float


class AgentRuntime:
    """Operational lifecycle registry for agents hosted by one NORYX7 runtime."""

    @staticmethod
    def _identity_is_bound(agent_id: str, identity: object) -> bool:
        return (
            type(identity) is AgentIdentity
            and identity.agent_id == agent_id
            and identity.is_well_formed()
        )

    def __init__(self, router, identity_registry, *, clock=time.monotonic):
        if router is None or identity_registry is None or not callable(clock):
            raise ValueError("invalid_agent_runtime_dependencies")
        self.router = router
        self.identity_registry = identity_registry
        self.clock = clock
        self._lock = RLock()
        self._states: dict[str, AgentRuntimeStatus] = {}
        self._online = False
        # Invalidates an in-flight status refresh when lifecycle state changes.
        self._generation = 0

    def _read_clock(self) -> float:
        try:
            now = self.clock()
            if type(now) not in (int, float):
                raise ValueError("invalid_clock_type")
            normalized = float(now)
            if not math.isfinite(normalized):
                raise ValueError("invalid_clock_value")
            return normalized
        except Exception:
            raise RuntimeError("agent_runtime_clock_invalid") from None

    def _mark_all_untrusted(self) -> None:
        self._states = {
            agent_id: AgentRuntimeStatus(
                agent_id=item.agent_id, role=item.role, state="UNTRUSTED",
                creator=item.creator, purpose=item.purpose,
                capabilities=item.capabilities, last_heartbeat=item.last_heartbeat,
            )
            for agent_id, item in self._states.items()
        }
        self._online = False
        self._generation += 1

    def start(self) -> tuple[AgentRuntimeStatus, ...]:
        with self._lock:
            generation = self._generation

        try:
            now = self._read_clock()
        except RuntimeError:
            with self._lock:
                if self._generation == generation:
                    self._mark_all_untrusted()
            raise

        try:
            agent_ids = self.router.available()
            if (
                type(agent_ids) is not tuple
                or any(type(agent_id) is not str or not agent_id.strip() for agent_id in agent_ids)
                or len(set(agent_ids)) != len(agent_ids)
            ):
                raise ValueError("invalid_agent_inventory")
        except Exception:
            with self._lock:
                if self._generation == generation:
                    self._mark_all_untrusted()
            raise RuntimeError("agent_router_unavailable") from None

        statuses = []
        for agent_id in agent_ids:
            role, creator, purpose, capabilities = "system", "NORYX7", "runtime execution", ()
            try:
                agent = self.router.get(agent_id)
                identity = getattr(agent, "identity", None)
                raw_role = getattr(agent, "role", role)
                raw_creator = getattr(agent, "creator", creator)
                raw_purpose = getattr(agent, "purpose", purpose)
                raw_capabilities = getattr(agent, "capabilities", ())
                metadata_valid = (
                    type(raw_role) is str and bool(raw_role.strip())
                    and type(raw_creator) is str and bool(raw_creator.strip())
                    and type(raw_purpose) is str and bool(raw_purpose.strip())
                    and type(raw_capabilities) is tuple
                    and all(type(capability) is str and bool(capability.strip()) for capability in raw_capabilities)
                )
                if metadata_valid:
                    role, creator, purpose, capabilities = (
                        raw_role, raw_creator, raw_purpose, raw_capabilities
                    )
                trusted = (
                    metadata_valid
                    and self._identity_is_bound(agent_id, identity)
                    and self.identity_registry.is_trusted(identity) is True
                )
            except Exception:
                trusted = False
            statuses.append(AgentRuntimeStatus(
                agent_id=agent_id, role=role,
                state="ONLINE" if trusted else "UNTRUSTED",
                creator=creator, purpose=purpose, capabilities=capabilities,
                last_heartbeat=now,
            ))

        with self._lock:
            if self._generation != generation:
                raise RuntimeError("agent_runtime_state_changed")
            self._states = {item.agent_id: item for item in statuses}
            self._online = bool(statuses) and all(item.state == "ONLINE" for item in statuses)
            self._generation += 1
            return tuple(statuses)

    def heartbeat(self) -> tuple[AgentRuntimeStatus, ...]:
        with self._lock:
            generation = self._generation
            snapshot = tuple(self._states.items())

        try:
            now = self._read_clock()
        except RuntimeError:
            with self._lock:
                if self._generation == generation:
                    self._mark_all_untrusted()
            raise

        refreshed = []
        for agent_id, current in snapshot:
            try:
                agent = self.router.get(agent_id)
                identity = getattr(agent, "identity", None)
                trusted = (
                    self._identity_is_bound(agent_id, identity)
                    and self.identity_registry.is_trusted(identity) is True
                )
            except Exception:
                trusted = False
            refreshed.append(AgentRuntimeStatus(
                agent_id=current.agent_id,
                role=current.role,
                state="ONLINE" if trusted else "UNTRUSTED",
                creator=current.creator,
                purpose=current.purpose,
                capabilities=current.capabilities,
                last_heartbeat=now,
            ))

        with self._lock:
            if self._generation != generation:
                raise RuntimeError("agent_runtime_state_changed")
            self._states = {item.agent_id: item for item in refreshed}
            self._online = bool(refreshed) and all(item.state == "ONLINE" for item in refreshed)
            self._generation += 1
            return tuple(refreshed)

    def stop(self) -> None:
        with self._lock:
            self._online = False
            self._states = {
                agent_id: AgentRuntimeStatus(
                    agent_id=item.agent_id, role=item.role, state="OFFLINE",
                    creator=item.creator, purpose=item.purpose,
                    capabilities=item.capabilities, last_heartbeat=item.last_heartbeat,
                ) for agent_id, item in self._states.items()
            }
            self._generation += 1

    @property
    def online(self) -> bool:
        with self._lock:
            return self._online

    def status(self) -> tuple[AgentRuntimeStatus, ...]:
        with self._lock:
            return tuple(self._states[key] for key in sorted(self._states))

    def require_online(self, agent_id: str) -> AgentRuntimeStatus:
        """Revalidate identity outside the lifecycle lock, then compare-and-publish.

        This is a fresh status check, not an authorization lease: callers must
        still pass through the ActionGate and the identity admission boundary.
        """
        with self._lock:
            item = self._states.get(agent_id)
            if item is None or item.state != "ONLINE":
                raise RuntimeError("agent_offline")
            generation = self._generation

        # Router, registry and clock implementations are external composition
        # dependencies. Never invoke them while holding the runtime state lock.
        trusted = False
        clock_error = None
        try:
            agent = self.router.get(agent_id)
            identity = getattr(agent, "identity", None)
            trusted = (
                self._identity_is_bound(agent_id, identity)
                and self.identity_registry.is_trusted(identity) is True
            )
        except Exception:
            trusted = False
        try:
            now = self._read_clock()
        except RuntimeError as exc:
            clock_error = exc

        with self._lock:
            current = self._states.get(agent_id)
            if (
                self._generation != generation
                or current is not item
                or current.state != "ONLINE"
            ):
                raise RuntimeError("agent_runtime_state_changed")

            if not trusted or clock_error is not None:
                self._states[agent_id] = AgentRuntimeStatus(
                    agent_id=item.agent_id, role=item.role, state="UNTRUSTED",
                    creator=item.creator, purpose=item.purpose,
                    capabilities=item.capabilities, last_heartbeat=item.last_heartbeat,
                )
                self._online = False
                self._generation += 1
                if clock_error is not None:
                    raise clock_error
                raise RuntimeError("agent_identity_not_trusted")

            refreshed = AgentRuntimeStatus(
                agent_id=item.agent_id, role=item.role, state="ONLINE",
                creator=item.creator, purpose=item.purpose,
                capabilities=item.capabilities, last_heartbeat=now,
            )
            self._states[agent_id] = refreshed
            self._generation += 1
            return refreshed
