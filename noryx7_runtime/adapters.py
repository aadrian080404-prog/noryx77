from __future__ import annotations

import socket
from typing import Any, Callable, Protocol

from core.egress import EgressPolicy, EgressRequest
from core.platform import AssistantIntegrationBoundary, PlatformAction

from .capabilities import CapabilityBroker
from .contracts import ActionEnvelope


class ExecutionAdapter(Protocol):
    agent_id: str

    def execute(self, envelope: ActionEnvelope) -> Any:
        ...


class CapabilityAdapter:
    """Resolve every action through the capability broker before invoking effects."""

    def __init__(self, broker: CapabilityBroker, *, agent_id: str):
        if not isinstance(broker, CapabilityBroker):
            raise TypeError("broker must be a CapabilityBroker")
        if not isinstance(agent_id, str) or not agent_id.strip():
            raise ValueError("agent_id must be non-empty")
        self._broker = broker
        self.agent_id = agent_id

    def execute(self, envelope: ActionEnvelope) -> Any:
        if not isinstance(envelope, ActionEnvelope):
            raise TypeError("envelope must be an ActionEnvelope")
        if not envelope.execution_id or not envelope.principal_id:
            raise PermissionError("missing execution identity")
        capability = self._broker.resolve(envelope)
        handler = self._broker._handler_for_dispatch(capability.name)
        if not callable(handler):
            raise PermissionError("capability_handler_unavailable")
        return handler(envelope)


class ConnectedNetworkPlatform(Protocol):
    """Trusted transport seam.

    The adapter resolves the destination and passes the immutable pinned address
    set to the transport. Implementations must connect to one of those addresses,
    invoke authorize_peer with the connected socket before sending application
    bytes, and fail closed unless authorization returns exact True.
    """

    platform: Any

    def execute_network(
        self,
        action: PlatformAction,
        request: EgressRequest,
        resolved_addresses: tuple[str, ...],
        authorize_peer: Callable[[socket.socket], bool],
    ) -> bool:
        ...


class _NetworkPlatformDispatch:
    """Adapt the trusted connected-socket seam to the device boundary."""

    def __init__(self, platform: Any, dispatch: Callable[[PlatformAction], bool]) -> None:
        self.platform = platform.platform
        self._dispatch = dispatch

    def execute(self, action: PlatformAction) -> bool:
        return self._dispatch(action)


class PlatformExecutionAdapter:
    """Bind platform execution to identity, device capability, and egress policy."""

    def __init__(self, platform: Any, boundary: AssistantIntegrationBoundary, *, agent_id: str, epoch: int, clock, egress_policy: EgressPolicy | None = None, resolver: Callable[[str, int, str], tuple[str, ...] | list[str]] | None = None) -> None:
        if not isinstance(boundary, AssistantIntegrationBoundary):
            raise TypeError("boundary must be an AssistantIntegrationBoundary")
        if not isinstance(agent_id, str) or not agent_id.strip():
            raise ValueError("agent_id must be non-empty")
        if isinstance(epoch, bool) or not isinstance(epoch, int) or epoch < 0:
            raise ValueError("invalid_epoch")
        if not callable(clock):
            raise TypeError("clock must be callable")
        if not hasattr(platform, "platform") or not hasattr(platform, "execute"):
            raise TypeError("invalid_platform")
        if egress_policy is not None and not isinstance(egress_policy, EgressPolicy):
            raise TypeError("invalid_egress_policy")
        if resolver is not None and not callable(resolver):
            raise TypeError("invalid_egress_resolver")
        self.platform = platform
        self.boundary = boundary
        self.agent_id = agent_id
        self.epoch = epoch
        self.clock = clock
        self.egress_policy = egress_policy
        self.resolver = resolver

    @staticmethod
    def _network_destination(envelope: ActionEnvelope) -> tuple[str, int, str]:
        parameters = envelope.parameters
        if not isinstance(parameters, dict):
            raise PermissionError("invalid_egress_destination")
        host = parameters.get("host")
        port = parameters.get("port")
        protocol = parameters.get("protocol")
        if not isinstance(host, str) or not host.strip():
            raise PermissionError("invalid_egress_destination")
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise PermissionError("invalid_egress_destination")
        if protocol not in {"tcp", "udp"}:
            raise PermissionError("invalid_egress_destination")
        return host, port, protocol

    def execute(self, envelope: ActionEnvelope) -> Any:
        if not isinstance(envelope, ActionEnvelope):
            raise TypeError("envelope must be an ActionEnvelope")
        if not envelope.execution_id or not envelope.principal_id:
            raise PermissionError("missing execution identity")

        try:
            now = self.clock()
        except Exception as exc:
            raise PermissionError("platform_clock_invalid") from exc
        if type(now) is not int or now < 0:
            raise PermissionError("platform_clock_invalid")
        if envelope.action_type == "network.request":
            if self.egress_policy is None:
                raise PermissionError("egress_policy_required")
            host, port, protocol = self._network_destination(envelope)
            request = EgressRequest(self.agent_id, host, port, protocol)
            network_dispatch = getattr(self.platform, "execute_network", None)
            if not callable(network_dispatch):
                raise PermissionError("connected_socket_peer_evidence_required")

            def dispatch_network(action: PlatformAction) -> bool:
                # Resolution is deliberately inside the device-capability
                # dispatch callback: a denied device action must not trigger DNS.
                if self.resolver is None:
                    raise PermissionError("egress_resolver_required")
                if not self.egress_policy.authorize(request):
                    raise PermissionError("egress_denied")
                try:
                    raw_addresses = self.resolver(host, port, protocol)
                    if type(raw_addresses) not in (tuple, list) or not 1 <= len(raw_addresses) <= 64:
                        raise ValueError("invalid_egress_resolution")
                    resolved_addresses = tuple(
                        EgressPolicy._canonical_peer_address(address) for address in raw_addresses
                    )
                    if len(set(resolved_addresses)) != len(resolved_addresses):
                        raise ValueError("duplicate_egress_resolution")
                except Exception:
                    raise PermissionError("egress_resolution_failed") from None

                calls = 0

                def authorize_peer(connected_socket: socket.socket) -> bool:
                    nonlocal calls
                    calls += 1
                    if calls != 1:
                        return False
                    return self.egress_policy.authorize_connected_peer(
                        request,
                        connected_socket=connected_socket,
                        resolved_addresses=resolved_addresses,
                    )

                try:
                    result = network_dispatch(action, request, resolved_addresses, authorize_peer)
                except Exception:
                    raise PermissionError("connected_socket_egress_denied") from None
                if result is not True or calls != 1:
                    raise PermissionError("connected_socket_egress_denied")
                return True

            platform_adapter = _NetworkPlatformDispatch(self.platform, dispatch_network)
        else:
            platform_adapter = self.platform

        action = PlatformAction(
            action_id=envelope.execution_id + ":" + envelope.step_id + ":" + envelope.nonce,
            device_id=self.boundary.device_boundary.gate.identity.device_id,
            capability=envelope.action_type,
            payload=repr(dict(envelope.parameters)),
            epoch=self.epoch,
        )
        if not self.boundary.execute(platform_adapter, action, now=now, epoch=self.epoch):
            raise PermissionError("platform_capability_denied")
        return True
