from .device import (
    CapabilityGrant,
    DeviceCapabilityGate,
    DeviceIdentity,
    DeviceRuntimeBoundary,
    DeviceTrust,
)
from .platform import (
    AssistantIntegrationBoundary,
    InteractionKind,
    PlatformAction,
    PlatformKind,
    PlatformRequest,
)


class FakeAdapter:
    platform = PlatformKind.ANDROID

    def __init__(self):
        self.executed = []

    def receive(self):
        return PlatformRequest("r1", "phone", PlatformKind.ANDROID, InteractionKind.TEXT, "hello")

    def execute(self, action):
        self.executed.append(action)
        return True


def test_platform_action_requires_device_capability_and_current_epoch():
    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("notification", "phone", 100, 3))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    adapter = FakeAdapter()
    action = PlatformAction("notify", "phone", "notification", "ok", 3)
    assert boundary.execute(adapter, action, now=10, epoch=3)
    assert len(adapter.executed) == 1
    assert not boundary.execute(adapter, action, now=10, epoch=4)


def test_platform_cannot_execute_on_wrong_device():
    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("notification", "phone", 100, 1))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    adapter = FakeAdapter()
    action = PlatformAction("notify", "other", "notification", "ok", 1)
    assert not boundary.execute(adapter, action, now=10, epoch=1)
    assert not adapter.executed


def test_platform_action_rejects_boolean_epoch():
    import pytest
    with pytest.raises(ValueError, match="invalid_epoch"):
        PlatformAction("notify", "phone", "notification", "ok", True)


def test_platform_boundary_rejects_noncanonical_time_and_epoch():
    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("notification", "phone", 100, 1))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    adapter = FakeAdapter()
    action = PlatformAction("notify", "phone", "notification", "ok", 1)
    assert not boundary.execute(adapter, action, now=True, epoch=1)
    assert not boundary.execute(adapter, action, now=10, epoch=True)
    assert not adapter.executed


def test_platform_boundary_requires_exact_boolean_adapter_success():
    class TruthyAdapter(FakeAdapter):
        def execute(self, action):
            self.executed.append(action)
            return 1

    identity = DeviceIdentity("phone", "android", trust=DeviceTrust.VERIFIED)
    gate = DeviceCapabilityGate(identity)
    gate.grant(CapabilityGrant("notification", "phone", 100, 1))
    boundary = AssistantIntegrationBoundary(device_boundary=DeviceRuntimeBoundary(gate))
    adapter = TruthyAdapter()
    action = PlatformAction("notify", "phone", "notification", "ok", 1)
    assert not boundary.execute(adapter, action, now=10, epoch=1)
    assert len(adapter.executed) == 1
