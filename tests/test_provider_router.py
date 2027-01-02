import pytest

from core.provider_router import Provider, ProviderRouter


def test_router_direct_execution_is_denied_before_provider_side_effect():
    calls = []
    router = ProviderRouter()
    router.register(Provider("primary", frozenset({"chat"}), lambda payload: calls.append(payload)))
    with pytest.raises(PermissionError, match="provider_router_direct_execution_forbidden"):
        router.execute("chat", {"text": "hello"})
    assert calls == []


def test_router_direct_execution_does_not_select_secondary_provider():
    calls = []
    router = ProviderRouter()
    router.register(
        Provider("primary", frozenset({"payment"}), lambda payload: calls.append("primary"))
    )
    router.register(
        Provider("secondary", frozenset({"payment"}), lambda payload: calls.append("secondary"))
    )
    with pytest.raises(PermissionError, match="provider_router_direct_execution_forbidden"):
        router.execute("payment", {"amount": 100})
    assert calls == []


def test_router_resolve_honors_excluded_provider_without_executing():
    calls = []
    router = ProviderRouter()
    router.register(Provider("primary", frozenset({"chat"}), lambda payload: calls.append("primary")))
    router.register(Provider("secondary", frozenset({"chat"}), lambda payload: calls.append("secondary")))
    selected = router.resolve("chat", excluded=frozenset({"primary"}))
    assert selected.name == "secondary"
    assert calls == []


def test_router_public_resolution_exposes_metadata_not_provider_handler():
    calls = []
    router = ProviderRouter()
    router.register(Provider("primary", frozenset({"chat"}), lambda payload: calls.append(payload)))

    selected = router.resolve("chat")
    assert selected.name == "primary"
    assert selected.capabilities == frozenset({"chat"})
    assert selected.effect_class == "unknown"
    assert not hasattr(selected, "handler")
    assert not callable(selected)
    assert calls == []


def test_router_internal_dispatch_lookup_is_separate_from_public_resolution():
    calls = []
    router = ProviderRouter()
    handler = lambda payload: calls.append(payload) or {"ok": True}
    router.register(Provider("primary", frozenset({"chat"}), handler))

    metadata = router.resolve("chat")
    provider = router._provider_for_dispatch("chat")
    assert metadata.name == provider.name
    assert provider.handler is handler
    assert calls == []


def test_router_rejects_mutable_or_derived_provider_contracts():
    router = ProviderRouter()
    with pytest.raises(ValueError, match="provider_contract_invalid"):
        router.register(Provider("mutable", {"chat"}, lambda _payload: None))

    class DerivedProvider(Provider):
        pass

    with pytest.raises(TypeError, match="provider_type_invalid"):
        router.register(DerivedProvider("derived", frozenset({"chat"}), lambda _payload: None))

    with pytest.raises(ValueError, match="provider_contract_invalid"):
        router.register(Provider("bad-capability", frozenset({" "}), lambda _payload: None))

    with pytest.raises(ValueError, match="provider_contract_invalid"):
        router.register(Provider("bad-idempotency", frozenset({"chat"}), lambda _payload: None,
                                 supports_idempotency_key=1))


def test_router_rejects_malformed_unicode_provider_metadata():
    router = ProviderRouter()
    with pytest.raises(ValueError, match="provider_contract_invalid"):
        router.register(Provider("bad-name-\ud800", frozenset({"chat"}), lambda _payload: None))
    with pytest.raises(ValueError, match="provider_contract_invalid"):
        router.register(Provider("valid", frozenset({"chat"}), lambda _payload: None,
                                 contract_version="bad-\ud800"))
