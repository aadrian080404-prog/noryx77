import threading

import pytest

from core.recovery import RecoveryController, RecoveryState


def test_run_if_normal_serializes_recovery_transition_until_operation_finishes():
    recovery = RecoveryController()
    started = threading.Event()
    release = threading.Event()
    transition_finished = threading.Event()

    def operation():
        started.set()
        assert recovery.state is RecoveryState.NORMAL
        assert recovery.epoch == 0
        release.wait(timeout=2)
        assert recovery.state is RecoveryState.NORMAL
        return "committed"

    result = {}

    def worker():
        result["value"] = recovery.run_if_normal(operation, expected_epoch=0)

    def transition():
        started.wait(timeout=2)
        recovery.incident()
        transition_finished.set()

    worker_thread = threading.Thread(target=worker)
    transition_thread = threading.Thread(target=transition)
    worker_thread.start()
    assert started.wait(timeout=2)
    transition_thread.start()

    # The incident cannot interleave with the guarded critical section.
    assert not transition_finished.wait(timeout=0.1)
    release.set()
    worker_thread.join(timeout=2)
    transition_thread.join(timeout=2)

    assert result["value"] == "committed"
    assert transition_finished.is_set()
    assert recovery.state is RecoveryState.INCIDENT
    assert recovery.epoch == 1


def test_run_if_normal_rejects_stale_epoch_before_operation():
    recovery = RecoveryController()
    recovery.incident()
    called = False

    def operation():
        nonlocal called
        called = True

    with pytest.raises(PermissionError, match="recovery_state_denies_execution"):
        recovery.run_if_normal(operation, expected_epoch=0)
    assert called is False



def test_recovery_state_and_epoch_survive_restart(tmp_path):
    path = str(tmp_path / "durable-recovery.sqlite")
    first = RecoveryController(sqlite_path=str(path))
    assert first.snapshot() == (RecoveryState.NORMAL, 0)
    first.incident()
    assert first.snapshot() == (RecoveryState.INCIDENT, 1)
    first.close()

    reopened = RecoveryController(sqlite_path=str(path))
    assert reopened.snapshot() == (RecoveryState.INCIDENT, 1)
    called = False

    def operation():
        nonlocal called
        called = True

    with pytest.raises(PermissionError, match="recovery_state_denies_execution"):
        reopened.run_if_normal(operation, expected_epoch=1)
    assert called is False
    reopened.close()


def test_durable_recovery_controller_rejects_stale_epoch_from_second_instance(tmp_path):
    path = str(tmp_path / "durable-recovery-race.sqlite")
    first = RecoveryController(sqlite_path=str(path))
    second = RecoveryController(sqlite_path=str(path))
    first.incident()
    with pytest.raises(PermissionError, match="incident_transition_denied"):
        second.incident()
    assert second.snapshot() == (RecoveryState.INCIDENT, 1)
    first.close()
    second.close()


def test_durable_run_if_normal_serializes_cross_instance_recovery_transition(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    path = str(tmp_path / "durable-recovery-fence.sqlite")
    first = RecoveryController(sqlite_path=str(path))
    second = RecoveryController(sqlite_path=str(path))
    entered = Event()
    release = Event()

    def commit():
        def operation():
            entered.set()
            assert release.wait(5)
            return "committed"
        return first.run_if_normal(operation, expected_epoch=0)

    with ThreadPoolExecutor(max_workers=2) as pool:
        commit_future = pool.submit(commit)
        assert entered.wait(5)
        transition_future = pool.submit(second.incident)
        assert not transition_future.done()
        release.set()
        assert commit_future.result(timeout=5) == "committed"
        transition_future.result(timeout=5)

    assert first.snapshot() == (RecoveryState.INCIDENT, 1)
    first.close()
    second.close()

def test_durable_recovery_denies_concurrent_admission_before_running_operation(tmp_path):
    recovery = RecoveryController(
        sqlite_path=str(tmp_path / "durable-concurrent-admission.sqlite"),
    )
    called = False

    def operation():
        nonlocal called
        called = True
        return "must-not-run"

    try:
        with pytest.raises(
            PermissionError,
            match="durable_concurrent_admission_unavailable",
        ):
            recovery.run_concurrent_if_normal(operation, expected_epoch=0)
        assert called is False
        assert recovery.snapshot() == (RecoveryState.NORMAL, 0)
    finally:
        recovery.close()

