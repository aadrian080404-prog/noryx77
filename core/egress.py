"""Fail-closed egress policy primitives for NORYX7."""
from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import threading

MAX_RULES = 4096

@dataclass(frozen=True)
class EgressRequest:
    component: str
    host: str
    port: int
    protocol: str = "tcp"

    def __post_init__(self) -> None:
        if not isinstance(self.component, str) or not self.component.strip():
            raise ValueError("invalid_component")
        if not isinstance(self.host, str) or not self.host.strip() or len(self.host.encode()) > 256:
            raise ValueError("invalid_host")
        if isinstance(self.port, bool) or not isinstance(self.port, int) or not 1 <= self.port <= 65535:
            raise ValueError("invalid_port")
        if self.protocol not in {"tcp", "udp"}:
            raise ValueError("invalid_protocol")

class EgressPolicy:
    """Explicit allow-list; unspecified destinations are denied."""
    def __init__(self, *, max_rules: int = MAX_RULES) -> None:
        if isinstance(max_rules, bool) or not isinstance(max_rules, int) or not 0 < max_rules <= MAX_RULES:
            raise ValueError("invalid_egress_capacity")
        self._max_rules = max_rules
        self._rules: set[tuple[str, str, int, str]] = set()
        self._network_lease_id: str | None = None
        self._network_lease_expires_at: int | None = None
        self._lock = threading.RLock()

    def open_network_lease(self, lease_id: str, *, expires_at: int) -> None:
        """Temporarily enable policy-authorized egress; closed by default."""
        if not isinstance(lease_id, str) or not lease_id.strip() or len(lease_id.encode("utf-8")) > 256:
            raise ValueError("invalid_network_lease_id")
        if isinstance(expires_at, bool) or not isinstance(expires_at, int) or expires_at < 1:
            raise ValueError("invalid_network_lease_expiry")
        with self._lock:
            self._network_lease_id = lease_id
            self._network_lease_expires_at = expires_at

    def close_network_lease(self) -> None:
        """Immediately close the network authorization window."""
        with self._lock:
            self._network_lease_id = None
            self._network_lease_expires_at = None

    @property
    def network_lease_id(self) -> str | None:
        with self._lock:
            return self._network_lease_id

    def allow(self, component: str, host: str, port: int, protocol: str = "tcp") -> None:
        request = EgressRequest(component, host, port, protocol)
        try:
            canonical_host = str(ipaddress.ip_address(request.host))
        except ValueError:
            canonical_host = request.host.lower().rstrip(".")
        rule = (request.component, canonical_host, request.port, request.protocol)
        with self._lock:
            if rule not in self._rules and len(self._rules) >= self._max_rules:
                raise OverflowError("egress_capacity")
            self._rules.add(rule)

    def revoke(self, component: str, host: str, port: int, protocol: str = "tcp") -> None:
        request = EgressRequest(component, host, port, protocol)
        canonical_host = request.host.lower().rstrip(".")
        try:
            canonical_host = str(ipaddress.ip_address(canonical_host))
        except ValueError:
            pass
        with self._lock:
            self._rules.discard((request.component, canonical_host, request.port, request.protocol))

    def authorize(self, request: EgressRequest, *, now: int | None = None) -> bool:
        if isinstance(now, bool) or not isinstance(now, int) or now < 0:
            return False
        try:
            canonical_host = str(ipaddress.ip_address(request.host))
        except ValueError:
            canonical_host = request.host.lower().rstrip(".")
        with self._lock:
            if (
                self._network_lease_id is None
                or self._network_lease_expires_at is None
                or now > self._network_lease_expires_at
            ):
                return False
            return (request.component, canonical_host, request.port, request.protocol) in self._rules

    def rules(self) -> tuple[tuple[str, str, int, str], ...]:
        with self._lock:
            return tuple(sorted(self._rules))
