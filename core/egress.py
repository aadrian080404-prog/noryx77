"""Fail-closed egress policy primitives for NORYX7."""
from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import json
import socket
import sqlite3
import threading
import time

from .sqlite_utils import enable_wal

MAX_RULES = 4096


def _utf8_length(value: str, error_code: str) -> int:
    try:
        return len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError(error_code) from None


@dataclass(frozen=True)
class EgressRequest:
    component: str
    host: str
    port: int
    protocol: str = "tcp"

    def __post_init__(self) -> None:
        if type(self.component) is not str or not self.component.strip() or _utf8_length(self.component, "invalid_component") > 256:
            raise ValueError("invalid_component")
        if type(self.host) is not str or not self.host.strip() or _utf8_length(self.host, "invalid_host") > 256:
            raise ValueError("invalid_host")
        if type(self.port) is not int or not 1 <= self.port <= 65535:
            raise ValueError("invalid_port")
        if type(self.protocol) is not str or self.protocol not in {"tcp", "udp"}:
            raise ValueError("invalid_protocol")
        EgressPolicy._canonical_host(self.host)


class EgressPolicy:
    """Explicit allow-list and expiring network lease, optionally SQLite-backed.

    SQLite mode makes policy changes visible across process instances. It does
    not install an OS firewall, pin DNS answers, or control a physical radio.
    """

    def __init__(self, *, max_rules: int = MAX_RULES, sqlite_path: str | None = None, clock=None) -> None:
        if type(max_rules) is not int or not 0 < max_rules <= MAX_RULES:
            raise ValueError("invalid_egress_capacity")
        if sqlite_path is not None:
            if type(sqlite_path) is not str or not sqlite_path.strip() or sqlite_path == ":memory:":
                raise ValueError("durable_egress_policy_path_required")
            try:
                path_length = len(sqlite_path.encode("utf-8"))
            except UnicodeEncodeError:
                raise ValueError("durable_egress_policy_path_invalid_unicode") from None
            if path_length > 4096:
                raise ValueError("durable_egress_policy_path_invalid")
        if clock is not None and not callable(clock):
            raise ValueError("invalid_egress_clock")
        self._clock = clock if clock is not None else (lambda: int(time.time()))
        self._max_rules = max_rules
        self._rules: set[tuple[str, str, int, str]] = set()
        self._network_lease_id: str | None = None
        self._network_lease_expires_at: int | None = None
        self._lock = threading.RLock()
        self._closed = False
        self._db = None
        if sqlite_path is None:
            return
        self._db = sqlite3.connect(sqlite_path, timeout=30, isolation_level=None, check_same_thread=False)
        enable_wal(self._db)
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS egress_rules ("
            "component TEXT NOT NULL, host TEXT NOT NULL, port INTEGER NOT NULL, protocol TEXT NOT NULL, "
            "PRIMARY KEY(component, host, port, protocol))"
        )
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS egress_network_lease ("
            "singleton INTEGER PRIMARY KEY CHECK(singleton=1), lease_id TEXT NOT NULL, expires_at INTEGER NOT NULL)"
        )

    @staticmethod
    def _persisted_lease(row) -> tuple[str, int]:
        try:
            if type(row) is not tuple or len(row) != 2:
                raise ValueError
            lease_id, expires_at = row
            if (
                type(lease_id) is not str
                or not lease_id.strip()
                or _utf8_length(lease_id, "invalid_network_lease_id") > 256
                or type(expires_at) is not int
                or expires_at < 1
            ):
                raise ValueError
            return lease_id, expires_at
        except (TypeError, ValueError, UnicodeError):
            raise RuntimeError("persisted_egress_lease_malformed") from None

    @staticmethod
    def _persisted_rule(row) -> tuple[str, str, int, str]:
        try:
            if type(row) is not tuple or len(row) != 4:
                raise ValueError
            component, host, port, protocol = row
            request = EgressRequest(component, host, port, protocol)
            rule = EgressPolicy._rule(request)
            if rule != row:
                raise ValueError
            return rule
        except (TypeError, ValueError, UnicodeError):
            raise RuntimeError("persisted_egress_rule_malformed") from None

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("egress_policy_closed")

    @staticmethod
    def _canonical_host(host: str) -> str:
        if type(host) is not str or not host or _utf8_length(host, "invalid_host") > 256:
            raise ValueError("invalid_host")
        # A single terminal dot is the DNS absolute-name marker. Removing
        # more than one would silently normalize malformed names such as
        # "example.com.." into an allowed host.
        value = host[:-1] if host.endswith(".") else host
        # Scoped IPv6 literals bind the destination to a local interface and
        # are not stable network identities. They are never valid allow-list
        # keys for this policy boundary.
        if "%" in value:
            raise ValueError("invalid_host")
        if (
            not value or value.endswith(".")
            or value != value.strip()
            or any(ch.isspace() for ch in value)
        ):
            raise ValueError("invalid_host")
        try:
            address = ipaddress.ip_address(value)
        except ValueError:
            # Treat this field as a DNS hostname, never as a URL, URI authority,
            # socket path, or resolver-specific shorthand.
            if (
                len(value) > 253
                or any(ch in value for ch in "/\\@:%?#[]")
                or all(ch.isdigit() or ch == "." for ch in value)
            ):
                raise ValueError("invalid_host")
            labels = value.split(".")
            if any(
                not label or len(label) > 63
                or not label[0].isascii() or not label[0].isalnum()
                or not label[-1].isascii() or not label[-1].isalnum()
                or any(not (ch.isascii() and (ch.isalnum() or ch == "-")) for ch in label)
                for label in labels
            ):
                raise ValueError("invalid_host")
            return value.lower()
        if (
            isinstance(address, ipaddress.IPv6Address)
            and address.ipv4_mapped is not None
        ):
            # IPv4-mapped IPv6 has a second textual identity for an IPv4
            # endpoint. Reject the alias so policy keys cannot diverge
            # from the address family used by the socket layer.
            raise ValueError("invalid_host")
        return str(address)

    @staticmethod
    def _rule(request: EgressRequest) -> tuple[str, str, int, str]:
        return (
            request.component,
            EgressPolicy._canonical_host(request.host),
            request.port,
            request.protocol,
        )

    def open_network_lease(self, lease_id: str, *, expires_at: int) -> None:
        """Temporarily enable policy-authorized egress; closed by default."""
        if type(lease_id) is not str or not lease_id.strip() or _utf8_length(lease_id, "invalid_network_lease_id") > 256:
            raise ValueError("invalid_network_lease_id")
        if type(expires_at) is not int or expires_at < 1:
            raise ValueError("invalid_network_lease_expiry")
        with self._lock:
            self._ensure_open()
            if self._db is None:
                self._network_lease_id = lease_id
                self._network_lease_expires_at = expires_at
            else:
                self._db.execute(
                    "INSERT INTO egress_network_lease(singleton, lease_id, expires_at) VALUES (1, ?, ?) "
                    "ON CONFLICT(singleton) DO UPDATE SET lease_id=excluded.lease_id, expires_at=excluded.expires_at",
                    (lease_id, expires_at),
                )

    def close_network_lease(self) -> None:
        """Immediately close the network authorization window."""
        with self._lock:
            self._ensure_open()
            if self._db is None:
                self._network_lease_id = None
                self._network_lease_expires_at = None
            else:
                self._db.execute("DELETE FROM egress_network_lease WHERE singleton=1")

    @property
    def network_lease_id(self) -> str | None:
        with self._lock:
            self._ensure_open()
            if self._db is None:
                return self._network_lease_id
            row = self._db.execute(
                "SELECT lease_id, expires_at FROM egress_network_lease WHERE singleton=1"
            ).fetchone()
            return None if row is None else self._persisted_lease(row)[0]

    def allow(self, component: str, host: str, port: int, protocol: str = "tcp") -> None:
        request = EgressRequest(component, host, port, protocol)
        rule = self._rule(request)
        with self._lock:
            self._ensure_open()
            if self._db is None:
                if rule not in self._rules and len(self._rules) >= self._max_rules:
                    raise OverflowError("egress_capacity")
                self._rules.add(rule)
                return
            self._db.execute("BEGIN IMMEDIATE")
            try:
                existing = self._db.execute(
                    "SELECT 1 FROM egress_rules WHERE component=? AND host=? AND port=? AND protocol=?",
                    rule,
                ).fetchone()
                count = self._db.execute("SELECT COUNT(*) FROM egress_rules").fetchone()[0]
                if existing is None and count >= self._max_rules:
                    raise OverflowError("egress_capacity")
                self._db.execute(
                    "INSERT OR IGNORE INTO egress_rules(component, host, port, protocol) VALUES (?, ?, ?, ?)",
                    rule,
                )
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def revoke(self, component: str, host: str, port: int, protocol: str = "tcp") -> None:
        rule = self._rule(EgressRequest(component, host, port, protocol))
        with self._lock:
            self._ensure_open()
            if self._db is None:
                self._rules.discard(rule)
            else:
                self._db.execute(
                    "DELETE FROM egress_rules WHERE component=? AND host=? AND port=? AND protocol=?",
                    rule,
                )

    def authorize(self, request: EgressRequest) -> bool:
        if type(request) is not EgressRequest:
            return False
        rule = self._rule(request)
        with self._lock:
            self._ensure_open()
            # Sample time only after acquiring the policy lock. A request that
            # waits behind a concurrent policy operation must not reuse a
            # pre-wait timestamp to authorize an already-expired lease.
            try:
                now = self._clock()
            except Exception:
                return False
            if type(now) is not int or now < 0:
                return False
            if self._db is None:
                lease_id, expires_at = self._network_lease_id, self._network_lease_expires_at
                if lease_id is None or expires_at is None or now >= expires_at:
                    return False
                return rule in self._rules
            # Read the lease and matching rule in one SQLite statement.
            # Separate autocommit reads could combine a pre-revocation lease
            # with a post-revocation rule (or vice versa), producing a decision
            # that never existed as one durable policy snapshot.
            persisted = self._db.execute(
                "SELECT l.lease_id, l.expires_at, r.component, r.host, r.port, r.protocol "
                "FROM egress_network_lease AS l "
                "JOIN egress_rules AS r ON r.component=? AND r.host=? AND r.port=? AND r.protocol=? "
                "WHERE l.singleton=1",
                rule,
            ).fetchone()
            if persisted is None:
                return False
            if type(persisted) is not tuple or len(persisted) != 6:
                return False
            # Preserve the explicit corruption signal for a malformed lease;
            # callers may need to distinguish corrupted policy state from a
            # normal deny decision.
            _, expires_at = self._persisted_lease(persisted[:2])
            if now >= expires_at:
                return False
            try:
                return self._persisted_rule(persisted[2:]) == rule
            except RuntimeError:
                # A malformed durable rule must never authorize network access.
                return False

    @staticmethod
    def _canonical_peer_address(value: str) -> str:
        if type(value) is not str or not value or _utf8_length(value, "invalid_egress_peer_address") > 64:
            raise ValueError("invalid_egress_peer_address")
        if "%" in value:
            raise ValueError("invalid_egress_peer_address")
        try:
            address = ipaddress.ip_address(value)
        except ValueError:
            raise ValueError("invalid_egress_peer_address") from None
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
            raise ValueError("invalid_egress_peer_address")
        return str(address)

    def authorize_connected_peer(
        self,
        request: EgressRequest,
        *,
        connected_socket: socket.socket,
        resolved_addresses: tuple[str, ...] | list[str],
    ) -> bool:
        """Bind authorization to the peer reported by an actual connected socket.

        The peer address is read here via getpeername(); it is never accepted
        as a caller-supplied string. DNS addresses must come from the trusted
        resolver snapshot used by the connector. This still does not install
        an OS firewall or prevent a caller from bypassing this API entirely.
        """
        if type(request) is not EgressRequest or type(connected_socket) is not socket.socket:
            return False
        if type(resolved_addresses) not in (tuple, list) or not 1 <= len(resolved_addresses) <= 64:
            return False
        try:
            peer_info = connected_socket.getpeername()
            if (
                type(peer_info) not in (tuple, list)
                or len(peer_info) < 2
                or type(peer_info[1]) is not int
                or peer_info[1] != request.port
            ):
                return False
            expected_socket_type = (
                socket.SOCK_STREAM if request.protocol == "tcp" else socket.SOCK_DGRAM
            )
            if connected_socket.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) != expected_socket_type:
                return False
            peer = self._canonical_peer_address(peer_info[0])
            resolved = tuple(
                self._canonical_peer_address(address) for address in resolved_addresses
            )
        except (OSError, TypeError, ValueError, UnicodeError):
            return False
        if len(set(resolved)) != len(resolved) or peer not in resolved:
            return False
        try:
            return self.authorize(request) is True
        except Exception:
            # Policy storage may fail independently of socket and DNS checks.
            # This API is an admission boundary: unavailable policy is deny.
            return False

    def authorize_connected_peer_with_evidence(
        self,
        request: EgressRequest,
        *,
        connected_socket: socket.socket,
        evidence: "EgressResolverEvidence",
        authenticator_verifier,
        clock,
        max_lifetime_seconds: int = 60,
    ) -> bool:
        """Require authenticated, host-bound resolver evidence for a socket peer.

        The verifier must use a deployment-governed trust root. This method
        authenticates resolver provenance but still cannot enforce system-wide
        egress or stop callers from bypassing this policy API.
        """
        if (
            type(request) is not EgressRequest
            or type(evidence) is not EgressResolverEvidence
            or not callable(authenticator_verifier)
            or not callable(clock)
            or type(max_lifetime_seconds) is not int
            or not 1 <= max_lifetime_seconds <= 3600
        ):
            return False
        try:
            now = clock()
            if type(now) is not int or now < 0:
                return False
            if (
                EgressPolicy._canonical_host(request.host) != evidence.host
                or not evidence.issued_at <= now < evidence.expires_at
                or evidence.expires_at - evidence.issued_at > max_lifetime_seconds
            ):
                return False
            if authenticator_verifier(
                evidence.authenticator, evidence.canonical_bytes(),
            ) is not True:
                return False
            # Signature verification may be slow or block on an external
            # trust adapter. Recheck the validity window immediately before
            # using the resolver snapshot to authorize the connected peer.
            verified_at = clock()
            if (
                type(verified_at) is not int
                or verified_at < 0
                or not evidence.issued_at <= verified_at < evidence.expires_at
            ):
                return False
        except Exception:
            return False
        return self.authorize_connected_peer(
            request,
            connected_socket=connected_socket,
            resolved_addresses=evidence.addresses,
        )

    def rules(self) -> tuple[tuple[str, str, int, str], ...]:
        with self._lock:
            self._ensure_open()
            if self._db is None:
                return tuple(sorted(self._rules))
            rows = self._db.execute(
                "SELECT component, host, port, protocol FROM egress_rules ORDER BY component, host, port, protocol"
            ).fetchall()
            return tuple(self._persisted_rule(row) for row in rows)

    def close(self) -> None:
        with self._lock:
            if self._db is not None and not self._closed:
                self._db.close()
            self._closed = True

    def __enter__(self) -> "EgressPolicy":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()



@dataclass(frozen=True, slots=True)
class EgressResolverEvidence:
    """Authenticated DNS/resolver snapshot bound to one canonical hostname."""

    host: str
    addresses: tuple[str, ...]
    issued_at: int
    expires_at: int
    authenticator: bytes

    def __post_init__(self) -> None:
        canonical_host = EgressPolicy._canonical_host(self.host)
        if canonical_host != self.host:
            raise ValueError("egress_resolver_host_not_canonical")
        if type(self.addresses) is not tuple or not 1 <= len(self.addresses) <= 64:
            raise ValueError("invalid_egress_resolver_addresses")
        canonical_addresses = tuple(
            EgressPolicy._canonical_peer_address(value) for value in self.addresses
        )
        if len(set(canonical_addresses)) != len(canonical_addresses):
            raise ValueError("duplicate_egress_resolver_address")
        if canonical_addresses != self.addresses:
            raise ValueError("egress_resolver_addresses_not_canonical")
        if type(self.issued_at) is not int or self.issued_at < 0:
            raise ValueError("invalid_egress_resolver_issued_at")
        if type(self.expires_at) is not int or self.expires_at <= self.issued_at:
            raise ValueError("invalid_egress_resolver_expiry")
        if type(self.authenticator) is not bytes or not 1 <= len(self.authenticator) <= 4096:
            raise ValueError("invalid_egress_resolver_authenticator")

    def canonical_bytes(self) -> bytes:
        claims = {
            "schema": "noryx7.egress-resolver-evidence/v1",
            "host": self.host,
            "addresses": list(self.addresses),
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
        }
        return json.dumps(
            claims, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")
