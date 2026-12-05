import pytest

from core.tools import CapabilityMetadata, CapabilityRegistry


def handler(target, parameters):
    return {"target": target}


def test_capability_metadata_preserves_handler_and_risk_contract():
    registry = CapabilityRegistry()
    registry.register(
        "lookup", handler, risk_class="normal",
        version="2.3.1", effect_class="pure",
    )

    assert registry.resolve("lookup") is handler
    assert registry.risk("lookup") == "normal"
    assert registry.metadata("lookup") == CapabilityMetadata(
        "lookup", "2.3.1", "pure", "normal",
    )


def test_capability_metadata_defaults_to_unknown_effect_not_assumed_pure():
    registry = CapabilityRegistry()
    registry.register("legacy", handler)

    metadata = registry.metadata("legacy")
    assert metadata is not None
    assert metadata.version == "1"
    assert metadata.effect_class == "unknown"


@pytest.mark.parametrize("version", ["", " ", None, 1, "x" * 65])
def test_capability_version_must_be_explicit_bounded_text(version):
    registry = CapabilityRegistry()
    with pytest.raises(ValueError, match="invalid_capability_version"):
        registry.register("lookup", handler, version=version)


@pytest.mark.parametrize("effect_class", ["", "parallel", "safe", None, [], {}])
def test_capability_effect_class_must_be_from_closed_vocabulary(effect_class):
    registry = CapabilityRegistry()
    with pytest.raises(ValueError, match="invalid_capability_effect_class"):
        registry.register("lookup", handler, effect_class=effect_class)


def test_unknown_capability_has_no_metadata():
    registry = CapabilityRegistry()
    assert registry.metadata("missing") is None
