import hashlib
import hmac
import socket

import pytest

from core.egress import EgressPolicy, EgressRequest, EgressResolverEvidence


_KEY = b"egress-resolver-test-key"


def signed_evidence(*, host="example.test", addresses=("127.0.0.1",), issued_at=100, expires_at=150):
    unsigned = EgressResolverEvidence(
        host=host,
        addresses=addresses,
        issued_at=issued_at,
        expires_at=expires_at,
        authenticator=b"placeholder",
    )
    tag = hmac.new(_KEY, unsigned.canonical_bytes(), hashlib.sha256).digest()
    return EgressResolverEvidence(
        host=host,
        addresses=addresses,
        issued_at=issued_at,
        expires_at=expires_at,
        authenticator=tag,
    )


def verifier(tag, payload):
    return hmac.compare_digest(
        tag, hmac.new(_KEY, payload, hashlib.sha256).digest(),
    )


def connected_loopback():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    client.connect(("127.0.0.1", port))
    accepted, _ = server.accept()
    return server, client, accepted, port


def test_authenticated_resolver_evidence_authorizes_matching_connected_peer():
    server, client, accepted, port = connected_loopback()
    policy = EgressPolicy(clock=lambda: 120)
    try:
        policy.allow("connector", "example.test", port)
        policy.open_network_lease("lease", expires_at=200)
        request = EgressRequest("connector", "example.test", port)
        assert policy.authorize_connected_peer_with_evidence(
            request,
            connected_socket=client,
            evidence=signed_evidence(),
            authenticator_verifier=verifier,
            clock=lambda: 120,
        ) is True
    finally:
        policy.close()
        accepted.close()
        client.close()
        server.close()


def test_authenticated_resolver_evidence_rejects_host_substitution():
    server, client, accepted, port = connected_loopback()
    policy = EgressPolicy(clock=lambda: 120)
    try:
        policy.allow("connector", "other.test", port)
        policy.open_network_lease("lease", expires_at=200)
        request = EgressRequest("connector", "other.test", port)
        assert policy.authorize_connected_peer_with_evidence(
            request,
            connected_socket=client,
            evidence=signed_evidence(host="example.test"),
            authenticator_verifier=verifier,
            clock=lambda: 120,
        ) is False
    finally:
        policy.close()
        accepted.close()
        client.close()
        server.close()


def test_authenticated_resolver_evidence_rejects_expiry_bad_signature_and_clock_failure():
    server, client, accepted, port = connected_loopback()
    policy = EgressPolicy(clock=lambda: 120)
    try:
        policy.allow("connector", "example.test", port)
        policy.open_network_lease("lease", expires_at=200)
        request = EgressRequest("connector", "example.test", port)
        assert policy.authorize_connected_peer_with_evidence(
            request,
            connected_socket=client,
            evidence=signed_evidence(expires_at=120),
            authenticator_verifier=verifier,
            clock=lambda: 120,
        ) is False
        assert policy.authorize_connected_peer_with_evidence(
            request,
            connected_socket=client,
            evidence=signed_evidence(),
            authenticator_verifier=lambda _tag, _payload: False,
            clock=lambda: 120,
        ) is False
        assert policy.authorize_connected_peer_with_evidence(
            request,
            connected_socket=client,
            evidence=signed_evidence(),
            authenticator_verifier=verifier,
            clock=lambda: (_ for _ in ()).throw(RuntimeError("clock unavailable")),
        ) is False
    finally:
        policy.close()
        accepted.close()
        client.close()
        server.close()


@pytest.mark.parametrize(
    "values,reason",
    [
        ({"host": "Example.test"}, "not_canonical"),
        ({"addresses": ()}, "invalid_egress_resolver_addresses"),
        ({"addresses": ("127.0.0.1", "127.0.0.1")}, "duplicate"),
        ({"issued_at": True}, "issued_at"),
        ({"expires_at": 100}, "expiry"),
        ({"authenticator": b""}, "authenticator"),
    ],
)
def test_resolver_evidence_rejects_malformed_claims(values, reason):
    base = {
        "host": "example.test",
        "addresses": ("127.0.0.1",),
        "issued_at": 100,
        "expires_at": 150,
        "authenticator": b"tag",
    }
    base.update(values)
    with pytest.raises(ValueError, match=reason):
        EgressResolverEvidence(**base)


def test_resolver_verification_cannot_outlive_live_egress_rule_revocation():
    server, client, accepted, port = connected_loopback()
    policy = EgressPolicy(clock=lambda: 120)
    request = EgressRequest("connector", "example.test", port)
    try:
        policy.allow("connector", "example.test", port)
        policy.open_network_lease("lease", expires_at=200)

        def verify_then_revoke(tag, payload):
            assert verifier(tag, payload) is True
            policy.revoke("connector", "example.test", port)
            return True

        # The proof is valid, but the live allow-list changes while its
        # authenticator adapter runs. Authorization must consult current policy
        # after verification rather than trust the earlier rule snapshot.
        assert policy.authorize_connected_peer_with_evidence(
            request,
            connected_socket=client,
            evidence=signed_evidence(),
            authenticator_verifier=verify_then_revoke,
            clock=lambda: 120,
        ) is False
    finally:
        policy.close()
        accepted.close()
        client.close()
        server.close()



def test_resolver_evidence_expiring_during_authentication_is_denied():
    server, client, accepted, port = connected_loopback()
    policy = EgressPolicy(clock=lambda: 120)
    request = EgressRequest("connector", "example.test", port)
    clock_values = iter((120, 150))
    try:
        policy.allow("connector", "example.test", port)
        policy.open_network_lease("lease", expires_at=200)

        assert policy.authorize_connected_peer_with_evidence(
            request,
            connected_socket=client,
            evidence=signed_evidence(issued_at=100, expires_at=150),
            authenticator_verifier=verifier,
            clock=lambda: next(clock_values),
        ) is False
    finally:
        policy.close()
        accepted.close()
        client.close()
        server.close()



@pytest.mark.parametrize("with_evidence", [False, True])
def test_connected_peer_authorization_fails_closed_when_live_policy_is_unavailable(with_evidence):
    server, client, accepted, port = connected_loopback()
    policy = EgressPolicy(clock=lambda: 120)
    request = EgressRequest("connector", "example.test", port)
    policy.close()
    try:
        if with_evidence:
            allowed = policy.authorize_connected_peer_with_evidence(
                request,
                connected_socket=client,
                evidence=signed_evidence(),
                authenticator_verifier=verifier,
                clock=lambda: 120,
            )
        else:
            allowed = policy.authorize_connected_peer(
                request,
                connected_socket=client,
                resolved_addresses=("127.0.0.1",),
            )
        assert allowed is False
    finally:
        accepted.close()
        client.close()
        server.close()
