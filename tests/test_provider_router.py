import pytest

from core.provider_router import Provider, ProviderRouter


def test_router_executes_selected_provider():
    router = ProviderRouter()
    router.register(Provider("primary", frozenset({"chat"}), lambda payload: {"provider": "primary", "payload": payload}))
    assert router.execute("chat", {"text": "hello"}) == {
        "provider": "primary",
        "payload": {"text": "hello"},
    }


def test_router_does_not_fail_over_after_unclassified_exception():
    calls = []
    router = ProviderRouter()
    router.register(
        Provider(
            "primary",
            frozenset({"payment"}),
            lambda payload: (_ for _ in ()).throw(TimeoutError("response lost")),
        )
    )
    router.register(
        Provider("secondary", frozenset({"payment"}), lambda payload: calls.append(payload) or {"charged": True})
    )

    with pytest.raises(TimeoutError, match="response lost"):
        router.execute("payment", {"amount": 100})

    assert calls == []


def test_router_excluded_provider_is_not_selected():
    router = ProviderRouter()
    router.register(Provider("primary", frozenset({"chat"}), lambda payload: "primary"))
    router.register(Provider("secondary", frozenset({"chat"}), lambda payload: "secondary"))
    assert router.execute("chat", {}, excluded=frozenset({"primary"})) == "secondary"
