import socket

import pytest

from core.device import CapabilityGrant, DeviceCapabilityGate, DeviceIdentity, DeviceRuntimeBoundary, DeviceTrust
from core.egress import EgressPolicy
from core.platform import AssistantIntegrationBoundary, PlatformKind

from .adapters import PlatformExecutionAdapter
from .contracts import ActionEnvelope


class FakePlatform:
    platform = PlatformKind.ANDROID

    def __init__(self):
        self.executed = []

    def execute(self, action):
        self.executed.append(action)
        return True

    def execute_network(self, action, request, resolved_addresses, authorize_peer):
        # Model the trusted transport order using an actual connected socket.
        listener, client, accepted = _connected_loopback_pair(port=request.port)
        try:
            if authorize_peer(client) is not True:
                return False
            self.executed.append(action)
            return True
        finally:
            client.close()
            accepted.close()
            listener.close()


def _connected_loopback_pair(host="127.0.0.1", port=0):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind((host, port))
    listener.listen(1)
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect(listener.getsockname())
    accepted, _ = listener.accept()
    return listener, client, accepted


def make_adapter(*, agent_id="agent-1", egress_policy=None, clock=lambda: 10):
    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("network.request", "phone", 1000, 3))
    gate.grant(CapabilityGrant("notification", "phone", 1000, 3))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    platform = FakePlatform()
    adapter = PlatformExecutionAdapter(platform, boundary, agent_id=agent_id, epoch=3, clock=clock, egress_policy=egress_policy, resolver=lambda _host, _port, _protocol: ("127.0.0.1",))
    return adapter, platform


def envelope(**overrides):
    values = {
        "execution_id": "exec-1", "principal_id": "principal-1", "step_id": "step-1",
        "action_type": "network.request", "target": "network",
        "parameters": {"host": "api.example.com", "port": 443, "protocol": "tcp"}, "nonce": "nonce-1",
    }
    values.update(overrides)
    return ActionEnvelope(**values)


def test_network_action_requires_egress_policy():
    adapter, platform = make_adapter()
    with pytest.raises(PermissionError, match="egress_policy_required"):
        adapter.execute(envelope())
    assert not platform.executed


def test_allowed_egress_is_checked_before_platform_execution():
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.bind(("127.0.0.1", 0))
    peer_port = probe.getsockname()[1]
    probe.close()
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", peer_port, "tcp")
    policy.open_network_lease("platform-test-lease", expires_at=100)
    adapter, platform = make_adapter(egress_policy=policy)
    action = envelope(parameters={"host": "api.example.com", "port": peer_port, "protocol": "tcp"})
    assert adapter.execute(action) is True
    assert len(platform.executed) == 1


def test_denied_egress_blocks_platform_side_effect():
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "other.example.com", 443, "tcp")
    adapter, platform = make_adapter(egress_policy=policy)
    with pytest.raises(PermissionError, match="egress_denied"):
        adapter.execute(envelope())
    assert not platform.executed


def test_egress_is_bound_to_agent_component():
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-2", "api.example.com", 443, "tcp")
    adapter, platform = make_adapter(agent_id="agent-1", egress_policy=policy)
    with pytest.raises(PermissionError, match="egress_denied"):
        adapter.execute(envelope())
    assert not platform.executed


def test_egress_canonicalization_does_not_allow_host_suffix_bypass():
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    adapter, platform = make_adapter(egress_policy=policy)
    with pytest.raises(PermissionError, match="egress_denied"):
        adapter.execute(envelope(parameters={"host": "api.example.com.attacker", "port": 443, "protocol": "tcp"}))
    assert not platform.executed


def test_egress_requires_exact_port_and_protocol():
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    adapter, platform = make_adapter(egress_policy=policy)
    with pytest.raises(PermissionError, match="egress_denied"):
        adapter.execute(envelope(parameters={"host": "api.example.com", "port": 8443, "protocol": "tcp"}))
    with pytest.raises(PermissionError, match="egress_denied"):
        adapter.execute(envelope(parameters={"host": "api.example.com", "port": 443, "protocol": "udp"}))
    assert not platform.executed


def test_malformed_destination_is_denied_before_platform_execution():
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    adapter, platform = make_adapter(egress_policy=policy)
    with pytest.raises(PermissionError, match="invalid_egress_destination"):
        adapter.execute(envelope(parameters={"host": "api.example.com", "port": "443", "protocol": "tcp"}))
    assert not platform.executed


def test_non_network_action_remains_platform_capability_gated():
    adapter, platform = make_adapter()
    action = envelope(action_type="notification", target="device", parameters={"message": "ok"})
    assert adapter.execute(action) is True
    assert len(platform.executed) == 1


def test_platform_adapter_enforces_lease_expiry_before_side_effect():
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    policy.open_network_lease("expired-lease", expires_at=9)
    adapter, platform = make_adapter(egress_policy=policy, clock=lambda: 10)
    with pytest.raises(PermissionError, match="egress_denied"):
        adapter.execute(envelope())
    assert not platform.executed


@pytest.mark.parametrize("clock_value", [True, 10.5, "10", -1])
def test_platform_adapter_rejects_noncanonical_clock_before_side_effect(clock_value):
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    adapter, platform = make_adapter(egress_policy=policy, clock=lambda: clock_value)
    with pytest.raises(PermissionError, match="platform_clock_invalid"):
        adapter.execute(envelope())
    assert not platform.executed


def test_platform_adapter_rejects_clock_exception_before_side_effect():
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")

    def broken_clock():
        raise RuntimeError("clock unavailable")

    adapter, platform = make_adapter(egress_policy=policy, clock=broken_clock)
    with pytest.raises(PermissionError, match="platform_clock_invalid"):
        adapter.execute(envelope())
    assert not platform.executed


def test_network_action_denies_platform_without_connected_socket_seam():
    class LegacyPlatform:
        platform = PlatformKind.ANDROID
        def __init__(self):
            self.executed = []
        def execute(self, action):
            self.executed.append(action)
            return True

    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("network.request", "phone", 1000, 3))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    platform = LegacyPlatform()
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    policy.open_network_lease("missing-peer-seam", expires_at=100)
    adapter = PlatformExecutionAdapter(
        platform, boundary, agent_id="agent-1", epoch=3,
        clock=lambda: 10, egress_policy=policy,
        resolver=lambda _host, _port, _protocol: ("127.0.0.1",),
    )
    with pytest.raises(PermissionError, match="connected_socket_peer_evidence_required"):
        adapter.execute(envelope())
    assert not platform.executed




def test_denied_device_capability_does_not_trigger_dns_resolution():
    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    platform = FakePlatform()
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    policy.open_network_lease("denied-device", expires_at=100)
    resolutions = []
    adapter = PlatformExecutionAdapter(
        platform, boundary, agent_id="agent-1", epoch=3,
        clock=lambda: 10, egress_policy=policy,
        resolver=lambda *args: resolutions.append(args) or ("127.0.0.1",),
    )
    with pytest.raises(PermissionError, match="platform_capability_denied"):
        adapter.execute(envelope())
    assert resolutions == []
    assert not platform.executed

def test_network_action_requires_adapter_owned_resolver():
    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("network.request", "phone", 1000, 3))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    platform = FakePlatform()
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    policy.open_network_lease("missing-resolver", expires_at=100)
    adapter = PlatformExecutionAdapter(
        platform, boundary, agent_id="agent-1", epoch=3,
        clock=lambda: 10, egress_policy=policy,
    )
    with pytest.raises(PermissionError, match="egress_resolver_required"):
        adapter.execute(envelope())
    assert not platform.executed


def test_invalid_or_duplicate_resolver_answers_fail_closed():
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    policy.open_network_lease("invalid-resolver", expires_at=100)
    adapter, platform = make_adapter(egress_policy=policy)
    adapter.resolver = lambda *_: ("127.0.0.1", "127.0.0.1")
    with pytest.raises(PermissionError, match="egress_resolution_failed"):
        adapter.execute(envelope())
    assert not platform.executed

def test_connected_socket_peer_must_match_dns_snapshot_before_send():
    class MismatchedPeer(FakePlatform):
        def execute_network(self, action, request, resolved_addresses, authorize_peer):
            listener, client, server = _connected_loopback_pair("127.0.0.2")
            try:
                accepted = authorize_peer(client)
            finally:
                client.close()
                server.close()
                listener.close()
            if accepted:
                self.executed.append(action)
            return accepted

    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("network.request", "phone", 1000, 3))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    platform = MismatchedPeer()
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    policy.open_network_lease("mismatched-peer", expires_at=100)
    adapter = PlatformExecutionAdapter(
        platform, boundary, agent_id="agent-1", epoch=3,
        clock=lambda: 10, egress_policy=policy,
        resolver=lambda _host, _port, _protocol: ("127.0.0.1",),
    )
    with pytest.raises(PermissionError, match="connected_socket_egress_denied"):
        adapter.execute(envelope())
    assert not platform.executed



def test_connected_socket_callback_exception_fails_closed_before_send():
    class CallbackFailure(FakePlatform):
        def execute_network(self, action, request, resolved_addresses, authorize_peer):
            listener, client, server = _connected_loopback_pair()
            try:
                authorize_peer(client)
            finally:
                client.close()
                server.close()
                listener.close()
            raise RuntimeError("transport callback failure")

    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("network.request", "phone", 1000, 3))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    platform = CallbackFailure()
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    policy.open_network_lease("callback-exception", expires_at=100)
    adapter = PlatformExecutionAdapter(
        platform, boundary, agent_id="agent-1", epoch=3,
        clock=lambda: 10, egress_policy=policy,
        resolver=lambda _host, _port, _protocol: ("127.0.0.1",),
    )
    with pytest.raises(PermissionError, match="connected_socket_egress_denied"):
        adapter.execute(envelope())
    assert not platform.executed


def test_connected_socket_transport_must_return_exact_true():
    class NonBooleanSuccess(FakePlatform):
        def execute_network(self, action, request, resolved_addresses, authorize_peer):
            listener, client, server = _connected_loopback_pair()
            try:
                authorized = authorize_peer(client)
            finally:
                client.close()
                server.close()
                listener.close()
            if authorized is not True:
                return False
            # A malformed success value must not be interpreted as permission.
            return 1

    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("network.request", "phone", 1000, 3))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    platform = NonBooleanSuccess()
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    policy.open_network_lease("non-boolean-success", expires_at=100)
    adapter = PlatformExecutionAdapter(
        platform, boundary, agent_id="agent-1", epoch=3,
        clock=lambda: 10, egress_policy=policy,
        resolver=lambda _host, _port, _protocol: ("127.0.0.1",),
    )
    with pytest.raises(PermissionError, match="connected_socket_egress_denied"):
        adapter.execute(envelope())
    assert not platform.executed


def test_connected_socket_policy_exception_fails_closed():
    class CallbackTransport(FakePlatform):
        def execute_network(self, action, request, resolved_addresses, authorize_peer):
            listener, client, server = _connected_loopback_pair()
            try:
                authorized = authorize_peer(client)
            finally:
                client.close()
                server.close()
                listener.close()
            if authorized is True:
                self.executed.append(action)
                return True
            return False

    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("network.request", "phone", 1000, 3))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    platform = CallbackTransport()
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    policy.open_network_lease("policy-exception", expires_at=100)
    def broken_authorizer(*args, **kwargs):
        raise RuntimeError("policy unavailable")
    policy.authorize_connected_peer = broken_authorizer
    adapter = PlatformExecutionAdapter(
        platform, boundary, agent_id="agent-1", epoch=3,
        clock=lambda: 10, egress_policy=policy,
        resolver=lambda _host, _port, _protocol: ("127.0.0.1",),
    )
    with pytest.raises(PermissionError, match="connected_socket_egress_denied"):
        adapter.execute(envelope())
    assert not platform.executed

def test_connected_socket_seam_must_authorize_exactly_once():
    class DoubleAuthorization(FakePlatform):
        def execute_network(self, action, request, resolved_addresses, authorize_peer):
            listener, client, server = _connected_loopback_pair()
            try:
                first = authorize_peer(client)
                second = authorize_peer(client)
            finally:
                client.close()
                server.close()
                listener.close()
            if first and second:
                self.executed.append(action)
            return first and second

    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("network.request", "phone", 1000, 3))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    platform = DoubleAuthorization()
    policy = EgressPolicy(clock=lambda: 10)
    policy.allow("agent-1", "api.example.com", 443, "tcp")
    policy.open_network_lease("double-peer", expires_at=100)
    adapter = PlatformExecutionAdapter(
        platform, boundary, agent_id="agent-1", epoch=3,
        clock=lambda: 10, egress_policy=policy,
        resolver=lambda _host, _port, _protocol: ("127.0.0.1",),
    )
    with pytest.raises(PermissionError, match="connected_socket_egress_denied"):
        adapter.execute(envelope())
    assert not platform.executed
