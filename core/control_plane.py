"""Unified control-plane composition for the NORYX7 architecture.

Security state is authoritative; observability is evidence only and must never
be able to roll back or block a security transition.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from threading import RLock

from .adversarial import AdversarialEngine
from .defense import DefenseController, DefenseMode
from .observability import EventKind, SecurityEventBus
from .personality import ApollonianPersonality
from .recovery import RecoveryController, RecoveryState
from .supply_chain import ArtifactManifest, SupplyChainVerifier


@dataclass(frozen=True)
class ControlPlaneStatus:
    defense_mode: DefenseMode
    recovery_state: RecoveryState
    event_count: int


class Noryx7ControlPlane:
    """Security/control-plane composition root with fail-closed recovery flow."""

    def __init__(
        self, *, supply_chain: SupplyChainVerifier,
        personality: ApollonianPersonality | None = None,
        recovery_controller: RecoveryController | None = None,
        defense_controller: DefenseController | None = None,
    ) -> None:
        if not isinstance(supply_chain, SupplyChainVerifier):
            raise TypeError("supply_chain_must_be_verifier")
        if personality is not None and not isinstance(personality, ApollonianPersonality):
            raise TypeError("personality_must_be_ApollonianPersonality")
        if recovery_controller is not None and type(recovery_controller) is not RecoveryController:
            raise TypeError("invalid_shared_recovery_controller")
        if defense_controller is not None and type(defense_controller) is not DefenseController:
            raise TypeError("invalid_shared_defense_controller")
        self.supply_chain = supply_chain
        self.personality = personality
        self.events = SecurityEventBus()
        self.recovery = recovery_controller or RecoveryController()
        self.adversarial = AdversarialEngine()
        self.defense = defense_controller or DefenseController()
        self.defense.trust_component("core")
        self._restore_defense_mode_from_recovery()
        self._transition_lock = RLock()
        self._observation_failures = 0

    def _restore_defense_mode_from_recovery(self) -> None:
        """Rehydrate the volatile defense mode from the durable recovery authority."""
        state = self.recovery.state
        # A crash can interrupt the multi-step incident transition. On restart,
        # advance any intermediate incident state to the strict trusted-only
        # boundary before permitting an explicit recovery ceremony.
        if state is RecoveryState.INCIDENT:
            self.recovery.lockdown()
            state = self.recovery.state
        if state is RecoveryState.LOCKDOWN:
            self.recovery.trusted_only()
            state = self.recovery.state
        expected = {
            RecoveryState.NORMAL: DefenseMode.NORMAL,
            RecoveryState.INCIDENT: DefenseMode.LOCKDOWN,
            RecoveryState.LOCKDOWN: DefenseMode.LOCKDOWN,
            RecoveryState.TRUSTED_ONLY: DefenseMode.LOCKDOWN,
            RecoveryState.RECOVERY: DefenseMode.RECOVERY,
            RecoveryState.VERIFIED: DefenseMode.RESTRICTED,
        }.get(state)
        if expected is None:
            raise RuntimeError("control_plane_recovery_state_unknown")
        if self.defense.mode is expected:
            return
        if self.defense.mode is not DefenseMode.NORMAL:
            raise PermissionError("control_plane_state_desynchronized")
        if expected is DefenseMode.LOCKDOWN:
            self.defense.enter_lockdown("rehydrated from durable recovery state")
        elif expected is DefenseMode.RECOVERY:
            self.defense.enter_lockdown("rehydrated recovery transition")
            self.defense.enter_recovery()
        elif expected is DefenseMode.RESTRICTED:
            self.defense.enter_lockdown("rehydrated verified recovery state")
            self.defense.enter_recovery()
            self.defense.finish_recovery(verified_components=("core",))

    def _observe(self, kind: EventKind, reason: str, *, severity: int = 80) -> None:
        """Best-effort evidence emission; security state is never delegated to telemetry."""
        evidence = hashlib.sha256(
            f"noryx7/control-plane/v1|{kind.value}|{reason}|{self.recovery.epoch}".encode("utf-8")
        ).hexdigest()
        try:
            self.events.publish(kind, component="control-plane", severity=severity, evidence_digest=evidence)
        except Exception:
            # The transition has already been made authoritative by the caller.
            # A broken observer cannot reopen or block a containment transition.
            self._observation_failures += 1

    def _require_synchronized(self, recovery_state: RecoveryState, defense_mode: DefenseMode) -> None:
        if self.recovery.state is not recovery_state or self.defense.mode is not defense_mode:
            raise PermissionError("control_plane_state_desynchronized")

    @property
    def observation_failures(self) -> int:
        with self._transition_lock:
            return self._observation_failures

    def admit_artifact(self, manifest: ArtifactManifest, artifact: bytes) -> bool:
        """Admit only when the signed manifest matches the actual artifact bytes."""
        return self.supply_chain.verify_artifact(manifest, artifact)

    def incident(self) -> None:
        with self._transition_lock:
            self._require_synchronized(RecoveryState.NORMAL, DefenseMode.NORMAL)
            self.recovery.incident()
            self.recovery.lockdown()
            self.defense.enter_lockdown("control-plane incident")
            self.recovery.trusted_only()
            self._observe(EventKind.INTEGRITY_VIOLATION, "control-plane incident", severity=100)

    def begin_recovery(self) -> None:
        with self._transition_lock:
            self._require_synchronized(RecoveryState.TRUSTED_ONLY, DefenseMode.LOCKDOWN)
            self.recovery.recover()
            self.defense.enter_recovery()
            self._observe(EventKind.PROCESS_ANOMALY, "recovery started")

    def mark_verified(self) -> None:
        with self._transition_lock:
            self._require_synchronized(RecoveryState.RECOVERY, DefenseMode.RECOVERY)
            self.defense.finish_recovery(verified_components=("core",))
            self.recovery.verify(True)
            self._observe(EventKind.INTEGRITY_VIOLATION, "recovery verified", severity=60)

    def resume_normal(self) -> None:
        with self._transition_lock:
            self._require_synchronized(RecoveryState.VERIFIED, DefenseMode.RESTRICTED)
            self.defense.resume_normal()
            self.recovery.resume()
            self._observe(EventKind.POLICY_VIOLATION, "normal operation resumed", severity=40)

    def status(self) -> ControlPlaneStatus:
        with self._transition_lock:
            return ControlPlaneStatus(self.defense.mode, self.recovery.state, len(self.events.snapshot()))
