from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from core.egress import EgressPolicy, EgressRequest


def test_egress_denies_when_clock_is_invalid_or_unavailable():
    for clock in (
        lambda: True,
        lambda: -1,
        lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable")),
    ):
        policy = EgressPolicy(clock=clock)
        try:
            policy.allow("connector", "example.com", 443)
            policy.open_network_lease("lease", expires_at=200)
            assert policy.authorize(EgressRequest("connector", "example.com", 443)) is False
        finally:
            policy.close()


def test_expired_or_revoked_lease_never_authorizes_existing_rule():
    now = [100]
    policy = EgressPolicy(clock=lambda: now[0])
    try:
        policy.allow("connector", "example.com", 443)
        policy.open_network_lease("lease-1", expires_at=101)
        request = EgressRequest("connector", "example.com", 443)
        assert policy.authorize(request) is True
        now[0] = 101
        assert policy.authorize(request) is False
        policy.open_network_lease("lease-2", expires_at=200)
        assert policy.authorize(request) is True
        policy.close_network_lease()
        assert policy.authorize(request) is False
    finally:
        policy.close()


def test_sqlite_egress_lease_and_rule_are_shared_between_instances(tmp_path):
    path = str(tmp_path / "egress-shared.sqlite3")
    first = EgressPolicy(sqlite_path=path, clock=lambda: 100)
    second = EgressPolicy(sqlite_path=path, clock=lambda: 100)
    request = EgressRequest("connector", "example.com", 443)
    try:
        first.allow("connector", "example.com", 443)
        first.open_network_lease("lease-1", expires_at=200)
        assert second.authorize(request) is True
        second.revoke("connector", "example.com", 443)
        assert first.authorize(request) is False
        first.allow("connector", "example.com", 443)
        second.close_network_lease()
        assert first.authorize(request) is False
    finally:
        first.close()
        second.close()


def test_sqlite_egress_capacity_is_serialized_across_instances(tmp_path):
    path = str(tmp_path / "egress-capacity.sqlite3")
    policies = [
        EgressPolicy(sqlite_path=path, max_rules=1, clock=lambda: 100)
        for _ in range(2)
    ]
    barrier = Barrier(2)

    def add(policy, host):
        barrier.wait(timeout=5)
        try:
            policy.allow("connector", host, 443)
            return "accepted"
        except OverflowError:
            return "capacity"

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(
                lambda item: add(*item),
                [(policies[0], "one.example"), (policies[1], "two.example")],
            ))
        assert sorted(outcomes) == ["accepted", "capacity"]
        assert len(policies[0].rules()) == 1
    finally:
        for policy in policies:
            policy.close()
