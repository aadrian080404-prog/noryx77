"""Capability-based multi-device registry with explicit online state.

This registry is a local routing index, not an identity authority, attestation
service, or distributed membership protocol. Callers must establish device
identity and trust before registering a Device.
"""
from __future__ import annotations

from dataclasses import dataclass
from threading import RLock


def _bounded_text(value: str, field: str, limit: int = 256) -> None:
    if type(value) is not str or not value.strip():
        raise ValueError(f"invalid_{field}")
    try:
        if len(value.encode("utf-8")) > limit:
            raise ValueError(f"invalid_{field}")
    except UnicodeEncodeError:
        raise ValueError(f"invalid_{field}") from None


@dataclass(frozen=True)
class Device:
    device_id: str
    capabilities: frozenset[str]
    online: bool = True
    metadata: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        _bounded_text(self.device_id, "device_id")
        if type(self.capabilities) is not frozenset or not self.capabilities:
            raise ValueError("device_capabilities_invalid")
        for capability in self.capabilities:
            _bounded_text(capability, "device_capability")
        if type(self.online) is not bool:
            raise ValueError("device_online_state_invalid")
        if type(self.metadata) is not tuple or len(self.metadata) > 64:
            raise ValueError("device_metadata_invalid")
        seen: set[str] = set()
        for item in self.metadata:
            if type(item) is not tuple or len(item) != 2:
                raise ValueError("device_metadata_invalid")
            key, value = item
            _bounded_text(key, "device_metadata_key")
            _bounded_text(value, "device_metadata_value")
            if key in seen:
                raise ValueError("device_metadata_duplicate_key")
            seen.add(key)


class DeviceFabric:
    """Thread-safe local capability index; trust is established elsewhere."""

    def __init__(self) -> None:
        self._devices: dict[str, Device] = {}
        self._lock = RLock()

    def register(self, device: Device) -> None:
        if type(device) is not Device:
            raise TypeError("canonical_device_required")
        with self._lock:
            if device.device_id in self._devices:
                raise ValueError("device_already_registered")
            self._devices[device.device_id] = device

    def set_online(self, device_id: str, online: bool) -> Device:
        _bounded_text(device_id, "device_id")
        if type(online) is not bool:
            raise ValueError("device_online_state_invalid")
        with self._lock:
            device = self._devices.get(device_id)
            if device is None:
                raise KeyError("unknown_device")
            updated = Device(device.device_id, device.capabilities, online, device.metadata)
            self._devices[device_id] = updated
            return updated

    def resolve(self, capability: str) -> Device:
        _bounded_text(capability, "capability")
        with self._lock:
            for device in self._devices.values():
                if device.online and capability in device.capabilities:
                    return device
        raise LookupError("no_online_capable_device")

    def snapshot(self) -> tuple[Device, ...]:
        """Return a stable immutable view of the local registry."""
        with self._lock:
            return tuple(self._devices[key] for key in sorted(self._devices))
