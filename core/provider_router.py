"""Deterministic provider routing with fail-closed capability checks."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Any


@dataclass(frozen=True)
class Provider:
    name: str
    capabilities: frozenset[str]
    handler: Callable[[Any], Any]
    supports_idempotency_key: bool = False
    effect_class: str = "unknown"
    contract_version: str = "1"


@dataclass(frozen=True)
class ProviderMetadata:
    """Public provider discovery data; deliberately contains no executable handler."""

    name: str
    capabilities: frozenset[str]
    supports_idempotency_key: bool = False
    effect_class: str = "unknown"
    contract_version: str = "1"


class ProviderRouter:
    EFFECT_CLASSES = frozenset({"pure", "idempotent", "non_idempotent", "unknown"})

    def __init__(self) -> None:
        self._providers: list[Provider] = []

    @property
    def provider_count(self) -> int:
        return len(self._providers)

    def register(self, provider: Provider) -> None:
        if type(provider) is not Provider:
            raise TypeError("provider_type_invalid")
        if (
            type(provider.name) is not str
            or not provider.name.strip()
            or type(provider.capabilities) is not frozenset
            or not provider.capabilities
            or any(type(capability) is not str or not capability.strip() for capability in provider.capabilities)
            or not callable(provider.handler)
            or type(provider.supports_idempotency_key) is not bool
            or type(provider.effect_class) is not str
            or provider.effect_class not in self.EFFECT_CLASSES
            or type(provider.contract_version) is not str
            or not provider.contract_version.strip()
        ):
            raise ValueError("provider_contract_invalid")
        try:
            if (
                len(provider.name.encode("utf-8", errors="strict")) > 128
                or len(provider.contract_version.encode("utf-8", errors="strict")) > 64
            ):
                raise ValueError("provider_contract_invalid")
            if any(len(capability.encode("utf-8", errors="strict")) > 128 for capability in provider.capabilities):
                raise ValueError("provider_contract_invalid")
        except UnicodeEncodeError:
            raise ValueError("provider_contract_invalid") from None
        if any(existing.name == provider.name for existing in self._providers):
            raise ValueError("provider_already_registered")
        self._providers.append(provider)

    def resolve(self, capability: str, *, excluded: frozenset[str] = frozenset()) -> ProviderMetadata:
        """Return discovery metadata only; never leak the executable handler."""
        provider = self._provider_for_dispatch(capability, excluded=excluded)
        return ProviderMetadata(
            name=provider.name,
            capabilities=provider.capabilities,
            supports_idempotency_key=provider.supports_idempotency_key,
            effect_class=provider.effect_class,
            contract_version=provider.contract_version,
        )

    def _provider_for_dispatch(
        self, capability: str, *, excluded: frozenset[str] = frozenset(),
    ) -> Provider:
        """Trusted execution lookup. Keep router internals inside the runtime boundary."""
        if not isinstance(capability, str) or not capability.strip():
            raise ValueError("capability_required")
        if type(excluded) is not frozenset or any(type(name) is not str for name in excluded):
            raise ValueError("invalid_excluded_provider_set")
        for provider in self._providers:
            if provider.name not in excluded and capability in provider.capabilities:
                return provider
        raise LookupError("no_authorized_provider")

    def execute(
        self,
        capability: str,
        payload: Any,
        *,
        excluded: frozenset[str] = frozenset(),
    ) -> Any:
        """Reject direct provider invocation; routing is discovery, not authority.

        Provider effects must pass through the admitted execution boundary
        (ToolExecutor/ActionGate or a separately approved gateway profile).
        """
        raise PermissionError("provider_router_direct_execution_forbidden")
