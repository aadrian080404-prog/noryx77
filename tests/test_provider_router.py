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
