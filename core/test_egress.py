import pytest
import unittest

from .egress import EgressPolicy, EgressRequest, EgressResolverEvidence

class EgressTests(unittest.TestCase):
    def fixed_policy(self, now=10, **kwargs):
        return EgressPolicy(clock=lambda: now, **kwargs)

    def test_default_deny_and_explicit_allow(self):
        policy = self.fixed_policy()
        request = EgressRequest("agent", "Example.COM.", 443)
        policy.allow("agent", "example.com", 443)
        self.assertFalse(policy.authorize(request))
        policy.open_network_lease("lease-1", expires_at=20)
        self.assertTrue(policy.authorize(request))

    def test_protocol_and_port_are_bound(self):
        policy = self.fixed_policy()
        policy.allow("agent", "example.com", 443, "tcp")
        policy.open_network_lease("lease-1", expires_at=20)
        self.assertTrue(policy.authorize(EgressRequest("agent", "example.com", 443, "tcp")))
        self.assertFalse(policy.authorize(EgressRequest("agent", "example.com", 443, "udp")))
        self.assertFalse(policy.authorize(EgressRequest("agent", "example.com", 80, "tcp")))

    def test_ip_addresses_are_canonicalized(self):
        policy = self.fixed_policy()
        policy.allow("agent", "2001:0db8:0:0:0:0:0:1", 443)
        policy.open_network_lease("lease-1", expires_at=20)
        self.assertTrue(policy.authorize(EgressRequest("agent", "2001:db8::1", 443)))

    def test_capacity_is_bounded(self):
        policy = self.fixed_policy(max_rules=1)
        policy.allow("agent", "example.com", 443)
        with self.assertRaises(OverflowError):
            policy.allow("agent", "example.net", 443)

    def test_revocation_is_immediate(self):
        policy = self.fixed_policy()
        policy.allow("agent", "example.com", 443)
        policy.open_network_lease("lease-1", expires_at=20)
        policy.revoke("agent", "example.com", 443)
        self.assertFalse(policy.authorize(EgressRequest("agent", "example.com", 443)))


    def test_sqlite_policy_persists_rules_and_network_lease_across_restart(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "egress.sqlite")
            first = self.fixed_policy(now=50, sqlite_path=path)
            first.allow("agent", "Example.COM.", 443, "tcp")
            first.open_network_lease("durable-lease", expires_at=100)
            first.close()

            reopened = self.fixed_policy(now=50, sqlite_path=path)
            request = EgressRequest("agent", "example.com", 443, "tcp")
            self.assertEqual(reopened.network_lease_id, "durable-lease")
            self.assertTrue(reopened.authorize(request))
            reopened.close()

    def test_sqlite_policy_revocation_is_visible_to_another_instance(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "egress.sqlite")
            writer = self.fixed_policy(now=50, sqlite_path=path)
            reader = self.fixed_policy(now=50, sqlite_path=path)
            request = EgressRequest("agent", "api.example.com", 443)
            writer.allow("agent", "api.example.com", 443)
            writer.open_network_lease("lease", expires_at=100)
            self.assertTrue(reader.authorize(request))
            writer.revoke("agent", "api.example.com", 443)
            self.assertFalse(reader.authorize(request))
            writer.close()
            reader.close()

    def test_sqlite_policy_lease_close_is_visible_across_instances(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "egress.sqlite")
            writer = self.fixed_policy(now=50, sqlite_path=path)
            reader = self.fixed_policy(now=50, sqlite_path=path)
            request = EgressRequest("agent", "api.example.com", 443)
            writer.allow("agent", "api.example.com", 443)
            writer.open_network_lease("lease", expires_at=100)
            self.assertTrue(reader.authorize(request))
            writer.close_network_lease()
            self.assertFalse(reader.authorize(request))
            writer.close()
            reader.close()

    def test_authorize_fails_closed_when_persisted_rule_validation_fails(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "tampered-egress.sqlite")
            policy = self.fixed_policy(now=50, sqlite_path=path)
            policy.allow("agent", "example.com", 443)
            policy.open_network_lease("lease", expires_at=100)
            request = EgressRequest("agent", "example.com", 443)
            with patch.object(
                policy, "_persisted_rule",
                side_effect=RuntimeError("persisted_egress_rule_malformed"),
            ):
                self.assertFalse(policy.authorize(request))
            policy.close()


    def test_sqlite_policy_rejects_memory_database(self):
        with self.assertRaises(ValueError):
            EgressPolicy(sqlite_path=":memory:")

    def test_network_lease_expires_and_can_be_closed_immediately(self):
        now = [10]
        policy = EgressPolicy(clock=lambda: now[0])
        request = EgressRequest("agent", "example.com", 443)
        policy.allow("agent", "example.com", 443)
        self.assertFalse(policy.authorize(request))
        policy.open_network_lease("short-lease", expires_at=20)
        self.assertTrue(policy.authorize(request))
        now[0] = 21
        self.assertFalse(policy.authorize(request))
        policy.open_network_lease("renewed-lease", expires_at=40)
        now[0] = 30
        self.assertTrue(policy.authorize(request))
        policy.close_network_lease()
        self.assertFalse(policy.authorize(request))

    def test_network_lease_is_denied_at_exact_expiry_boundary(self):
        now = [20]
        policy = EgressPolicy(clock=lambda: now[0])
        request = EgressRequest("agent", "example.com", 443)
        policy.allow("agent", "example.com", 443)
        policy.open_network_lease("lease-boundary", expires_at=20)
        self.assertFalse(policy.authorize(request))

        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "egress.sqlite")
            durable = EgressPolicy(clock=lambda: now[0], sqlite_path=path)
            durable.allow("agent", "example.com", 443)
            durable.open_network_lease("lease-boundary", expires_at=20)
            self.assertFalse(durable.authorize(request))
            durable.close()

    def test_network_lease_requires_valid_expiry_and_identity(self):
        policy = self.fixed_policy()
        with self.assertRaises(ValueError):
            policy.open_network_lease("", expires_at=10)
        with self.assertRaises(ValueError):
            policy.open_network_lease("lease", expires_at=True)



    def test_rejects_url_like_and_ambiguous_host_values(self):
        for host in (
            "https://example.com", "example.com/path", "user@example.com",
            "example.com:443", "example..com", "-example.com",
            "example-.com", "example.com\\n", "bad host.example",
        ):
            with self.subTest(host=host):
                with self.assertRaises(ValueError):
                    EgressRequest("agent", host, 443)

    def test_rejects_non_builtin_identity_fields_and_integer_subclasses(self):
        class HostString(str):
            pass

        class PortInt(int):
            pass

        with self.assertRaises(ValueError):
            EgressRequest("agent", HostString("example.com"), 443)
        with self.assertRaises(ValueError):
            EgressRequest("agent", "example.com", PortInt(443))
        with self.assertRaises(ValueError):
            EgressRequest("agent", "example.com", 443, HostString("tcp"))

    def test_accepts_valid_dns_names_and_ip_literals(self):
        self.assertEqual(EgressPolicy._canonical_host("Example.COM."), "example.com")
        self.assertEqual(EgressPolicy._canonical_host("2001:0db8::1"), "2001:db8::1")


    def test_rejects_multiple_trailing_dns_dots(self):
        for host in ("example.com..", "example.com...", "example..") :
            with self.subTest(host=host):
                with self.assertRaises(ValueError):
                    EgressRequest("agent", host, 443)



def test_rejects_ambiguous_numeric_host_not_accepted_as_ip_literal():
    for host in ("127.000.000.001", "2130706433", "123.456"):
        with pytest.raises(ValueError):
            EgressRequest("agent", host, 443)


if __name__ == "__main__":
    unittest.main()


def test_egress_rejects_derived_request_and_lease_identifiers():
    class ExtendedRequest(EgressRequest):
        pass

    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("untrusted_string_method_called")

    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent", "example.com", 443)
    policy.open_network_lease("lease", expires_at=20)
    derived = ExtendedRequest("agent", "example.com", 443)
    assert policy.authorize(derived) is False
    with pytest.raises(ValueError, match="invalid_network_lease_id"):
        policy.open_network_lease(HostileString("lease"), expires_at=20)


@pytest.mark.parametrize("value", [True, 1.0, 0])
def test_egress_rejects_noncanonical_policy_integer_values(value):
    with pytest.raises(ValueError, match="invalid_egress_capacity"):
        EgressPolicy(max_rules=value)
    policy = EgressPolicy(clock=lambda: 10)
    with pytest.raises(ValueError, match="invalid_network_lease_expiry"):
        policy.open_network_lease("lease", expires_at=value)


def test_egress_rejects_integer_subclass_clock_value():
    class ClockInt(int):
        pass

    policy = EgressPolicy(clock=lambda: ClockInt(10))
    policy.allow("agent", "example.com", 443)
    policy.open_network_lease("lease", expires_at=20)
    assert policy.authorize(EgressRequest("agent", "example.com", 443)) is False

def test_egress_lease_expiry_is_checked_after_policy_lock_wait():
    now = [10]

    class AdvancingLock:
        def __enter__(self):
            now[0] = 20
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

    policy = EgressPolicy(clock=lambda: now[0])
    policy.allow("agent", "example.com", 443)
    policy.open_network_lease("lease", expires_at=20)
    # Model contention: acquiring the authorization lock consumes the
    # remaining lease lifetime. The decision must use post-acquisition time.
    policy._lock = AdvancingLock()
    assert policy.authorize(EgressRequest("agent", "example.com", 443)) is False



def test_sqlite_egress_rejects_malformed_persisted_lease_and_rule(tmp_path):
    import sqlite3

    path = str(tmp_path / "tampered-egress.sqlite")
    policy = EgressPolicy(sqlite_path=path, clock=lambda: 10)
    policy.allow("agent", "example.com", 443)
    policy.open_network_lease("lease-1", expires_at=100)
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE egress_network_lease SET expires_at=? WHERE singleton=1",
            ("not-an-integer",),
        )
    request = EgressRequest("agent", "example.com", 443)
    with pytest.raises(RuntimeError, match="persisted_egress_lease_malformed"):
        policy.authorize(request)
    with pytest.raises(RuntimeError, match="persisted_egress_lease_malformed"):
        _ = policy.network_lease_id
    with sqlite3.connect(path) as db:
        db.execute(
            "UPDATE egress_network_lease SET expires_at=? WHERE singleton=1",
            (100,),
        )
        db.execute(
            "UPDATE egress_rules SET port=? WHERE component=?",
            ("not-a-port", "agent"),
        )
    with pytest.raises(RuntimeError, match="persisted_egress_rule_malformed"):
        policy.rules()
    policy.close()


def test_egress_preserves_falsey_callable_clock_instead_of_using_system_time():
    class FalseyClock:
        def __init__(self):
            self.calls = 0

        def __bool__(self):
            return False

        def __call__(self):
            self.calls += 1
            return 10

    clock = FalseyClock()
    policy = EgressPolicy(clock=clock)
    policy.allow("agent", "example.com", 443)
    policy.open_network_lease("lease", expires_at=20)

    assert policy.authorize(EgressRequest("agent", "example.com", 443)) is True
    assert clock.calls == 1
    policy.close()


def test_sqlite_egress_allow_rolls_back_on_base_exception(tmp_path):
    policy = EgressPolicy(
        sqlite_path=str(tmp_path / "egress-base-exception.sqlite"),
        clock=lambda: 10,
    )
    real_db = policy._db

    class InterruptingConnection:
        def execute(self, sql, *args):
            if sql.startswith("INSERT OR IGNORE INTO egress_rules"):
                raise KeyboardInterrupt()
            return real_db.execute(sql, *args)

        @property
        def in_transaction(self):
            return real_db.in_transaction

    policy._db = InterruptingConnection()
    with pytest.raises(KeyboardInterrupt):
        policy.allow("agent", "example.com", 443)

    assert real_db.in_transaction is False
    assert real_db.execute("SELECT COUNT(*) FROM egress_rules").fetchone()[0] == 0
    policy._db = real_db
    policy.close()


@pytest.mark.parametrize("host", ["fe80::1%eth0", "fe80::1%1", "2001:db8::1%interface"])
def test_scoped_ipv6_host_is_rejected_without_policy_mutation(tmp_path, host):
    policy = EgressPolicy(sqlite_path=str(tmp_path / "scoped-ipv6.sqlite3"))
    with pytest.raises(ValueError, match="invalid_host"):
        policy.allow("browser", host, 443)
    assert policy.rules() == ()
    policy.close()


@pytest.mark.parametrize(
    "host",
    ["::ffff:192.0.2.1", "::ffff:127.0.0.1", "0:0:0:0:0:ffff:c000:0201"],
)
def test_ipv4_mapped_ipv6_alias_is_rejected_without_policy_mutation(tmp_path, host):
    policy = EgressPolicy(sqlite_path=str(tmp_path / "mapped-ipv6.sqlite3"))
    with pytest.raises(ValueError, match="invalid_host"):
        policy.allow("browser", host, 443)
    assert policy.rules() == ()
    policy.close()



@pytest.mark.parametrize(
    "path, message",
    [
        ("bad-" + chr(0xD800) + ".sqlite", "durable_egress_policy_path_invalid_unicode"),
        ("x" * 4097, "durable_egress_policy_path_invalid"),
    ],
)
def test_egress_policy_rejects_malformed_or_oversized_sqlite_paths(path, message):
    with pytest.raises(ValueError, match=message):
        EgressPolicy(sqlite_path=path)



def _connected_loopback_pair():
    import socket

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect(listener.getsockname())
    accepted, _ = listener.accept()
    return listener, client, accepted


def test_connected_peer_is_derived_from_actual_socket_and_matches_dns_snapshot():
    listener, client, accepted = _connected_loopback_pair()
    peer_port = listener.getsockname()[1]
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("browser", "example.com", peer_port)
    policy.open_network_lease("dns-bound", expires_at=20)
    request = EgressRequest("browser", "example.com", peer_port)
    try:
        assert policy.authorize_connected_peer(
            request, connected_socket=client,
            resolved_addresses=("127.0.0.1",),
        )
        mismatched_port = peer_port % 65535 + 1
        assert not policy.authorize_connected_peer(
            EgressRequest("browser", "example.com", mismatched_port),
            connected_socket=client, resolved_addresses=("127.0.0.1",),
        )
        assert not policy.authorize_connected_peer(
            request, connected_socket=client,
            resolved_addresses=("203.0.113.8",),
        )
        assert not policy.authorize_connected_peer(
            request, connected_socket=client,
            resolved_addresses=("127.0.0.1", "127.0.0.1"),
        )
        with pytest.raises(TypeError):
            policy.authorize_connected_peer(
                request, peer_address="127.0.0.1",
                resolved_addresses=("127.0.0.1",),
            )
    finally:
        client.close()
        accepted.close()
        listener.close()
        policy.close()


@pytest.mark.parametrize(
    "resolved",
    [
        ("127.0.0.1%lo",),
        ("not-an-ip",),
        ("::ffff:127.0.0.1",),
        (),
        tuple(f"192.0.2.{i}" for i in range(65)),
        ("127.0.0.1", "127.0.0.1"),
    ],
)
def test_connected_peer_binding_rejects_malformed_or_ambiguous_dns_evidence(resolved):
    listener, client, accepted = _connected_loopback_pair()
    peer_port = listener.getsockname()[1]
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("browser", "example.com", peer_port)
    policy.open_network_lease("dns-bound", expires_at=20)
    request = EgressRequest("browser", "example.com", peer_port)
    try:
        assert not policy.authorize_connected_peer(
            request, connected_socket=client, resolved_addresses=resolved,
        )
    finally:
        client.close()
        accepted.close()
        listener.close()
        policy.close()


def test_connected_peer_binding_still_obeys_live_lease_and_host_rule():
    now = [10]
    listener, client, accepted = _connected_loopback_pair()
    peer_port = listener.getsockname()[1]
    policy = EgressPolicy(clock=lambda: now[0])
    policy.allow("browser", "example.com", peer_port)
    policy.open_network_lease("dns-bound", expires_at=20)
    request = EgressRequest("browser", "example.com", peer_port)
    try:
        assert policy.authorize_connected_peer(
            request, connected_socket=client,
            resolved_addresses=("127.0.0.1",),
        )
        now[0] = 20
        assert not policy.authorize_connected_peer(
            request, connected_socket=client,
            resolved_addresses=("127.0.0.1",),
        )
    finally:
        client.close()
        accepted.close()
        listener.close()
        policy.close()


def test_connected_peer_binding_rejects_socket_subclass_with_spoofed_peer(tmp_path):
    import socket

    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("browser", "example.com", 443)
    policy.open_network_lease("dns-bound", expires_at=20)
    request = EgressRequest("browser", "example.com", 443)

    class SpoofedSocket(socket.socket):
        def getpeername(self):
            return ("127.0.0.1", 443)

    spoofed = SpoofedSocket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        assert not policy.authorize_connected_peer(
            request, connected_socket=spoofed,
            resolved_addresses=("127.0.0.1",),
        )
    finally:
        spoofed.close()
        policy.close()


def test_resolver_evidence_expiry_is_rechecked_after_authenticator_verification():
    now = [100]
    listener, client, accepted = _connected_loopback_pair()
    peer_port = listener.getsockname()[1]
    policy = EgressPolicy(clock=lambda: now[0])
    policy.allow("browser", "example.com", peer_port)
    policy.open_network_lease("dns-bound", expires_at=200)
    request = EgressRequest("browser", "example.com", peer_port)
    evidence = EgressResolverEvidence(
        host="example.com", addresses=("127.0.0.1",),
        issued_at=90, expires_at=110, authenticator=b"test-signature",
    )

    def slow_verifier(authenticator, claims):
        now[0] = 110
        return True

    try:
        assert not policy.authorize_connected_peer_with_evidence(
            request, connected_socket=client, evidence=evidence,
            authenticator_verifier=slow_verifier, clock=lambda: now[0],
        )
    finally:
        client.close()
        accepted.close()
        listener.close()
        policy.close()


def test_resolver_authenticator_requires_exact_true_and_fails_closed():
    listener, client, accepted = _connected_loopback_pair()
    peer_port = listener.getsockname()[1]
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("browser", "example.com", peer_port)
    policy.open_network_lease("dns-bound", expires_at=20)
    request = EgressRequest("browser", "example.com", peer_port)
    evidence = EgressResolverEvidence(
        host="example.com", addresses=("127.0.0.1",),
        issued_at=1, expires_at=20, authenticator=b"test-signature",
    )
    try:
        assert not policy.authorize_connected_peer_with_evidence(
            request, connected_socket=client, evidence=evidence,
            authenticator_verifier=lambda _tag, _claims: 1,
            clock=lambda: 10,
        )

        def unavailable(_tag, _claims):
            raise RuntimeError("resolver_trust_unavailable")

        assert not policy.authorize_connected_peer_with_evidence(
            request, connected_socket=client, evidence=evidence,
            authenticator_verifier=unavailable, clock=lambda: 10,
        )
    finally:
        client.close()
        accepted.close()
        listener.close()
        policy.close()
