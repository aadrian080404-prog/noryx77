import pytest

from core.device_fabric import Device, DeviceFabric


def test_device_requires_canonical_bounded_contract():
    with pytest.raises(ValueError, match="device_capabilities_invalid"):
        Device("device-1", set(["compute"]))
    with pytest.raises(ValueError, match="device_online_state_invalid"):
        Device("device-1", frozenset({"compute"}), online=1)
    with pytest.raises(ValueError, match="device_metadata_duplicate_key"):
        Device("device-1", frozenset({"compute"}), metadata=(("zone", "edge"), ("zone", "cloud")))
    with pytest.raises(ValueError, match="invalid_device_id"):
        Device(" ", frozenset({"compute"}))


def test_device_fabric_rejects_noncanonical_registration_and_online_coercion():
    fabric = DeviceFabric()
    device = Device("device-1", frozenset({"compute"}))
    with pytest.raises(TypeError, match="canonical_device_required"):
        fabric.register(type("DeviceLike", (), {"device_id": "device-1"})())
    fabric.register(device)
    with pytest.raises(ValueError, match="device_online_state_invalid"):
        fabric.set_online("device-1", 0)
    assert fabric.resolve("compute") == device


def test_device_fabric_snapshot_is_stable_and_online_state_is_strict():
    fabric = DeviceFabric()
    fabric.register(Device("device-b", frozenset({"storage"})))
    fabric.register(Device("device-a", frozenset({"compute"})))
    snapshot = fabric.snapshot()
    assert tuple(item.device_id for item in snapshot) == ("device-a", "device-b")
    offline = fabric.set_online("device-a", False)
    assert offline.online is False
    with pytest.raises(LookupError, match="no_online_capable_device"):
        fabric.resolve("compute")
    assert snapshot[0].online is True
