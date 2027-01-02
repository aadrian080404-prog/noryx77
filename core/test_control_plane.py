import hashlib

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .control_plane import Noryx7ControlPlane
from .recovery import RecoveryController, RecoveryState
from .supply_chain import ArtifactManifest, SupplyChainVerifier, manifest_digest
from .defense import DefenseMode


def test_control_plane_recovery_flow_is_synchronized_and_observed():
    control = Noryx7ControlPlane(supply_chain=SupplyChainVerifier())
    assert control.status().recovery_state is RecoveryState.NORMAL
    assert control.status().defense_mode is DefenseMode.NORMAL
    assert control.status().event_count == 0

    control.incident()
    assert control.status().recovery_state is RecoveryState.TRUSTED_ONLY
    assert control.status().defense_mode is DefenseMode.LOCKDOWN
    assert control.status().event_count == 1

    control.begin_recovery()
    assert control.status().recovery_state is RecoveryState.RECOVERY
    assert control.status().defense_mode is DefenseMode.RECOVERY
    assert control.status().event_count == 2

    control.mark_verified()
    assert control.status().recovery_state is RecoveryState.VERIFIED
    assert control.status().defense_mode is DefenseMode.RESTRICTED
    assert control.status().event_count == 3

    control.resume_normal()
    assert control.status().recovery_state is RecoveryState.NORMAL
    assert control.status().defense_mode is DefenseMode.NORMAL
    assert control.status().event_count == 4
    events = control.events.snapshot()
    assert len(events) == 4
    assert all(len(event.evidence_digest) == 64 for event in events)
    assert [event.event_id for event in events] == [1, 2, 3, 4]


def test_control_plane_recovery_methods_fail_closed_on_wrong_state():
    control = Noryx7ControlPlane(supply_chain=SupplyChainVerifier())
    with pytest.raises(PermissionError):
        control.begin_recovery()
    with pytest.raises(PermissionError):
        control.mark_verified()
    with pytest.raises(PermissionError):
        control.resume_normal()
    assert control.status().event_count == 0


def test_control_plane_detects_desynchronized_security_planes_before_transition():
    control = Noryx7ControlPlane(supply_chain=SupplyChainVerifier())
    control.defense.enter_lockdown("test desynchronization")

    with pytest.raises(PermissionError, match="control_plane_state_desynchronized"):
        control.incident()

    # The recovery plane was not advanced after the mismatch was detected.
    assert control.recovery.snapshot() == (RecoveryState.NORMAL, 0)
    assert control.defense.mode is DefenseMode.LOCKDOWN
    assert control.status().event_count == 0


def test_control_plane_artifact_admission_verifies_actual_artifact_bytes():
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw,
        serialization.PublicFormat.Raw,
    )
    artifact = b"verified NORYX7 component artifact"
    artifact_digest = hashlib.sha256(artifact).hexdigest()
    signature = private_key.sign(
        manifest_digest("runtime-core", "1.0.0", artifact_digest)
    )
    manifest = ArtifactManifest(
        "runtime-core", "1.0.0", artifact_digest, public_key, signature,
    )
    control = Noryx7ControlPlane(
        supply_chain=SupplyChainVerifier({public_key}),
    )

    assert control.admit_artifact(manifest, artifact) is True
    assert control.admit_artifact(manifest, b"tampered artifact") is False
    assert control.admit_artifact(manifest, None) is False


def test_control_plane_can_share_the_runtime_recovery_authority():
    from .recovery import RecoveryController
    from .runtime import NORYXRuntime

    recovery = RecoveryController()
    runtime = NORYXRuntime(recovery_controller=recovery)
    control = Noryx7ControlPlane(
        supply_chain=SupplyChainVerifier(),
        recovery_controller=recovery,
    )
    try:
        assert runtime.recovery is recovery
        assert control.recovery is recovery
        control.incident()
        assert runtime.recovery.snapshot() == (
            RecoveryState.TRUSTED_ONLY,
            3,
        )
        from .contracts import ActionSpec
        decision = runtime.security.inspect(
            ActionSpec("incident-fenced-action", "write", target="protected-state"),
        )
        assert decision.allowed is False
        assert decision.reason == "recovery_state_denies_execution"
        with pytest.raises(PermissionError, match="recovery_state_denies_execution"):
            runtime.recovery.require_normal()
    finally:
        runtime.close()
        recovery.close()


def test_control_plane_rehydrates_defense_mode_from_durable_recovery_state(tmp_path):
    path = str(tmp_path / "shared-recovery.sqlite3")
    first_recovery = RecoveryController(sqlite_path=path)
    first = Noryx7ControlPlane(
        supply_chain=SupplyChainVerifier(),
        recovery_controller=first_recovery,
    )
    first.incident()
    assert first.status().defense_mode is DefenseMode.LOCKDOWN
    first_recovery.close()

    reopened_recovery = RecoveryController(sqlite_path=path)
    reopened = Noryx7ControlPlane(
        supply_chain=SupplyChainVerifier(),
        recovery_controller=reopened_recovery,
    )
    try:
        assert reopened.status().recovery_state is RecoveryState.TRUSTED_ONLY
        assert reopened.status().defense_mode is DefenseMode.LOCKDOWN
        reopened.begin_recovery()
        assert reopened.status().recovery_state is RecoveryState.RECOVERY
        assert reopened.status().defense_mode is DefenseMode.RECOVERY
        reopened.mark_verified()
        assert reopened.status().recovery_state is RecoveryState.VERIFIED
        assert reopened.status().defense_mode is DefenseMode.RESTRICTED
        reopened.resume_normal()
        assert reopened.status().recovery_state is RecoveryState.NORMAL
        assert reopened.status().defense_mode is DefenseMode.NORMAL
    finally:
        reopened_recovery.close()


def test_control_plane_crash_during_incident_fails_into_trusted_only(tmp_path):
    path = str(tmp_path / "interrupted-incident.sqlite3")
    first = RecoveryController(sqlite_path=path)
    first.incident()
    first.close()

    reopened = RecoveryController(sqlite_path=path)
    control = Noryx7ControlPlane(
        supply_chain=SupplyChainVerifier(),
        recovery_controller=reopened,
    )
    try:
        state, epoch = reopened.snapshot()
        assert state is RecoveryState.TRUSTED_ONLY
        assert epoch == 3
        assert control.status().defense_mode is DefenseMode.LOCKDOWN
        control.begin_recovery()
        assert control.status().recovery_state is RecoveryState.RECOVERY
    finally:
        reopened.close()


def test_recovery_controller_durable_flag_distinguishes_memory_and_sqlite(tmp_path):
    memory_only = RecoveryController()
    durable = RecoveryController(
        sqlite_path=str(tmp_path / "durable-recovery-flag.sqlite3"),
    )
    try:
        assert memory_only.durable is False
        assert durable.durable is True
    finally:
        memory_only.close()
        durable.close()
