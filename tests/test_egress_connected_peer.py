import socket

from core.egress import EgressPolicy, EgressRequest


def test_connected_peer_authorization_uses_actual_tcp_peer_and_resolver_snapshot():
    policy = EgressPolicy(clock=lambda: 100)
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    accepted = None
    try:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        client.connect(("127.0.0.1", port))
        accepted, _ = server.accept()

        policy.allow("test-connector", "127.0.0.1", port)
        policy.open_network_lease("test-lease", expires_at=200)
        request = EgressRequest("test-connector", "127.0.0.1", port)

        assert policy.authorize_connected_peer(
            request,
            connected_socket=client,
            resolved_addresses=("127.0.0.1",),
        ) is True
        assert policy.authorize_connected_peer(
            request,
            connected_socket=client,
            resolved_addresses=("127.0.0.2",),
        ) is False
        assert policy.authorize_connected_peer(
            request,
            connected_socket=client,
            resolved_addresses=("127.0.0.1", "127.0.0.1"),
        ) is False
        wrong_port = port + 1 if port < 65535 else port - 1
        policy.allow("test-connector", "127.0.0.1", wrong_port)
        mismatched_endpoint = EgressRequest("test-connector", "127.0.0.1", wrong_port)
        assert policy.authorize_connected_peer(
            mismatched_endpoint,
            connected_socket=client,
            resolved_addresses=("127.0.0.1",),
        ) is False
    finally:
        if accepted is not None:
            accepted.close()
        client.close()
        server.close()
        policy.close()


def test_connected_peer_rejects_mapped_ipv4_and_scoped_ipv6_resolver_answers():
    policy = EgressPolicy(clock=lambda: 100)
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    accepted = None
    try:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        client.connect(("127.0.0.1", port))
        accepted, _ = server.accept()

        policy.allow("test-connector", "127.0.0.1", port)
        policy.open_network_lease("test-lease", expires_at=200)
        request = EgressRequest("test-connector", "127.0.0.1", port)

        assert policy.authorize_connected_peer(
            request,
            connected_socket=client,
            resolved_addresses=("::ffff:127.0.0.1",),
        ) is False
        assert policy.authorize_connected_peer(
            request,
            connected_socket=client,
            resolved_addresses=("fe80::1%lo",),
        ) is False
        assert policy.authorize_connected_peer(
            request,
            connected_socket=client,
            resolved_addresses=("localhost",),
        ) is False
    finally:
        if accepted is not None:
            accepted.close()
        client.close()
        server.close()
        policy.close()

def test_connected_peer_reauthorization_observes_live_rule_revocation():
    policy = EgressPolicy(clock=lambda: 100)
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    accepted = None
    try:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        client.connect(("127.0.0.1", port))
        accepted, _ = server.accept()

        request = EgressRequest("test-connector", "127.0.0.1", port)
        policy.allow("test-connector", "127.0.0.1", port)
        policy.open_network_lease("test-lease", expires_at=200)

        assert policy.authorize_connected_peer(
            request, connected_socket=client,
            resolved_addresses=("127.0.0.1",),
        ) is True

        policy.revoke("test-connector", "127.0.0.1", port)
        assert policy.authorize_connected_peer(
            request, connected_socket=client,
            resolved_addresses=("127.0.0.1",),
        ) is False
    finally:
        if accepted is not None:
            accepted.close()
        client.close()
        server.close()
        policy.close()

