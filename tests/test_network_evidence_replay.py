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

def test_replay_guard_rechecks_expiry_after_waiting_for_database_transaction(tmp_path):
    import sqlite3
    import threading

    path = str(tmp_path / "expiry-during-lock-wait.sqlite3")
    now = [100]
    begin_attempted = threading.Event()

    guard = SQLiteNetworkEvidenceReplayGuard(path, clock=lambda: now[0])
    underlying = guard._db

    class BeginObservedConnection:
        def execute(self, sql, *args):
            if sql == "BEGIN IMMEDIATE":
                begin_attempted.set()
            return underlying.execute(sql, *args)

        def __getattr__(self, name):
            return getattr(underlying, name)

    # Observe the actual BEGIN call, not merely the worker's first clock read.
    guard._db = BeginObservedConnection()
    blocker = sqlite3.connect(path, timeout=2, isolation_level=None)
    blocker.execute("BEGIN IMMEDIATE")
    result = {}

    def consume():
        result["accepted"] = guard("expires-while-queued", 150)

    worker = threading.Thread(target=consume, daemon=True)
    try:
        worker.start()
        assert begin_attempted.wait(2)
        # The worker has entered BEGIN IMMEDIATE and is blocked behind the
        # independent writer. Expire the evidence before allowing acquisition.
        now[0] = 150
        blocker.execute("ROLLBACK")
        worker.join(timeout=5)
        assert not worker.is_alive()
        assert result["accepted"] is False
        assert underlying.execute(
            "SELECT COUNT(*) FROM network_evidence_replay "
            "WHERE evidence_id='expires-while-queued'"
        ).fetchone() == (0,)
    finally:
        if worker.is_alive():
            blocker.execute("ROLLBACK")
            worker.join(timeout=5)
        blocker.close()
        guard._db = underlying
        guard.close()
