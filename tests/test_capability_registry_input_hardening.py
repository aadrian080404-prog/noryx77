import pytest

from core.tools import CapabilityRegistry


class HostileString(str):
    def strip(self):
        raise AssertionError("hostile strip must not execute")

    def encode(self, *args, **kwargs):
        raise AssertionError("hostile encode must not execute")


def test_capability_registration_rejects_hostile_metadata_strings():
    registry = CapabilityRegistry()
    with pytest.raises(ValueError, match="invalid_capability"):
        registry.register(HostileString("read"), lambda *_: "ok")

    with pytest.raises(ValueError, match="invalid_capability_risk"):
        registry.register("read", lambda *_: "ok", risk_class=HostileString("normal"))

    with pytest.raises(ValueError, match="invalid_capability_version"):
        registry.register("read", lambda *_: "ok", version=HostileString("1"))

    with pytest.raises(ValueError, match="invalid_capability_effect_class"):
        registry.register("read", lambda *_: "ok", effect_class=HostileString("pure"))


def test_capability_lookup_rejects_non_builtin_string_names():
    registry = CapabilityRegistry()
    registry.register("read", lambda *_: "ok", version="1", effect_class="pure")

    hostile = HostileString("read")
    assert registry.resolve(hostile) is None
    assert registry.risk(hostile) is None
    assert registry.metadata(hostile) is None
