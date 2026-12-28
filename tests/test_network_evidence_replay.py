from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from core.network_evidence_replay import SQLiteNetworkEvidenceReplayGuard


def test_replay_guard_consumes_evidence_once_and_survives_restart(tmp_path):
    path = str(tmp_path / "evidence-replay.sqlite3")
    guard = SQLiteNetworkEvidenceReplayGuard(path, clock=lambda: 100)
    assert guard("evidence-1", 150) is True
    assert guard("evidence-1", 150) is False
    guard.close()

    reopened = SQLiteNetworkEvidenceReplayGuard(path, clock=lambda: 101)
    assert reopened("evidence-1", 150) is False
    assert reopened("evidence-2", 150) is True
    reopened.close()


def test_replay_guard_expires_old_ids_before_new_consumption(tmp_path):
    now = [100]
    guard = SQLiteNetworkEvidenceReplayGuard(
        str(tmp_path / "expiry.sqlite3"), clock=lambda: now[0],
    )
    assert guard("evidence-1", 101) is True
    now[0] = 101
    assert guard("evidence-1", 200) is True
    guard.close()


def test_replay_guard_serializes_two_instances_sharing_one_database(tmp_path):
    path = str(tmp_path / "concurrent.sqlite3")
    guards = [
        SQLiteNetworkEvidenceReplayGuard(path, clock=lambda: 100)
        for _ in range(2)
    ]
    barrier = Barrier(2)

    def consume(guard):
        barrier.wait(timeout=5)
        return guard("same-evidence", 150)

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(consume, guards))
        assert sorted(results) == [False, True]
    finally:
        for guard in guards:
            guard.close()


@pytest.mark.parametrize(
    "evidence_id,expires_at",
    [
        ("", 150),
        ("x" * 257, 150),
        ("evidence", True),
        ("evidence", -1),
        (None, 150),
    ],
)
def test_replay_guard_rejects_malformed_claims(tmp_path, evidence_id, expires_at):
    guard = SQLiteNetworkEvidenceReplayGuard(
        str(tmp_path / "malformed.sqlite3"), clock=lambda: 100,
    )
    try:
        assert guard(evidence_id, expires_at) is False
    finally:
        guard.close()


def test_replay_guard_fails_closed_for_invalid_or_unavailable_clock(tmp_path):
    bad_type = SQLiteNetworkEvidenceReplayGuard(
        str(tmp_path / "bad-clock-type.sqlite3"), clock=lambda: True,
    )
    unavailable = SQLiteNetworkEvidenceReplayGuard(
        str(tmp_path / "bad-clock-error.sqlite3"),
        clock=lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable")),
    )
    try:
        assert bad_type("evidence", 150) is False
        assert unavailable("evidence", 150) is False
    finally:
        bad_type.close()
        unavailable.close()


def test_replay_guard_fails_closed_after_close(tmp_path):
    guard = SQLiteNetworkEvidenceReplayGuard(
        str(tmp_path / "closed.sqlite3"), clock=lambda: 100,
    )
    guard.close()
    assert guard("evidence", 150) is False


def test_replay_guard_requires_durable_path_and_trusted_clock(tmp_path):
    with pytest.raises(ValueError, match="path_required"):
        SQLiteNetworkEvidenceReplayGuard(":memory:", clock=lambda: 100)
    with pytest.raises(TypeError, match="clock_required"):
        SQLiteNetworkEvidenceReplayGuard(str(tmp_path / "no-clock.sqlite3"), clock=None)
