"""Cryptographic agent identity, trust anchors, and signed attestation primitives."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import sqlite3
import threading
from typing import Callable, Final, TypeVar

from .sqlite_utils import enable_wal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


IDENTITY_VERSION: Final[int] = 1
PUBLIC_KEY_SIZE: Final[int] = 32
SIGNATURE_SIZE: Final[int] = 64
MAX_ID_SIZE: Final[int] = 1024
MAX_STATEMENT_SIZE: Final[int] = 16 * 1024 * 1024
_DOMAIN: Final[bytes] = b"noryx7/agent-identity/v1/"
T = TypeVar("T")


def _identity_field(value: str) -> bytes:
    if type(value) is not str:
        raise TypeError("identity_field_must_be_exact_text")
    encoded = value.encode("utf-8")
    if not encoded or len(encoded) > MAX_ID_SIZE:
        raise ValueError("identity_field_size_exceeded")
    return len(encoded).to_bytes(4, "big") + encoded


@dataclass(frozen=True)
class AgentIdentity:
    agent_id: str
    public_key: bytes
    version: int = IDENTITY_VERSION

    def is_well_formed(self) -> bool:
        if type(self.agent_id) is not str:
            return False
        try:
            encoded_agent_id = self.agent_id.encode("utf-8")
        except UnicodeEncodeError:
            return False
        return (
            bool(self.agent_id.strip())
            and len(encoded_agent_id) <= MAX_ID_SIZE
            and type(self.public_key) is bytes
            and len(self.public_key) == PUBLIC_KEY_SIZE
            and type(self.version) is int
            and self.version == IDENTITY_VERSION
        )


@dataclass(frozen=True)
class AgentAttestation:
    identity: AgentIdentity
    statement: bytes
    signature: bytes

    def is_well_formed(self) -> bool:
        return (
            type(self.identity) is AgentIdentity
            and self.identity.is_well_formed()
            and type(self.statement) is bytes
            and len(self.statement) <= MAX_STATEMENT_SIZE
            and type(self.signature) is bytes
            and len(self.signature) == SIGNATURE_SIZE
        )


def _identity_bytes(identity: AgentIdentity) -> bytes:
    if not identity.is_well_formed():
        raise ValueError("invalid_agent_identity")
    return _DOMAIN + identity.version.to_bytes(2, "big") + _identity_field(identity.agent_id) + identity.public_key


def _attestation_message(identity: AgentIdentity, statement: bytes) -> bytes:
    if type(statement) is not bytes:
        raise TypeError("statement_must_be_exact_bytes")
    if len(statement) > MAX_STATEMENT_SIZE:
        raise ValueError("statement_size_exceeded")
    return _identity_bytes(identity) + len(statement).to_bytes(8, "big") + statement


class IdentityRegistry:
    """Explicit trust-anchor registry with optional durable SQLite backing.

    SQLite mode persists public trust anchors and serializes revocation against
    bounded verification/commit callbacks. It is not a distributed trust
    authority or a signed membership/revocation publication service.
    """

    def __init__(self, *, sqlite_path: str | None = None):
        if sqlite_path is not None:
            if type(sqlite_path) is not str or not sqlite_path.strip() or sqlite_path == ":memory:":
                raise ValueError("durable_identity_registry_path_required")
            try:
                if len(sqlite_path.encode("utf-8")) > 4096:
                    raise ValueError("durable_identity_registry_path_invalid")
            except UnicodeEncodeError:
                raise ValueError("durable_identity_registry_path_invalid_unicode") from None
        self._keys: dict[str, bytes] = {}
        self._revoked_ids: set[str] = set()
        self._consumed_authorization_nonces: set[str] = set()
        self._lock = threading.RLock()
        self._closed = False
        self._db = None
        if sqlite_path is not None:
            self._db = sqlite3.connect(
                sqlite_path, timeout=30, isolation_level=None, check_same_thread=False,
            )
            enable_wal(self._db)
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS trusted_agent_identities ("
                "agent_id TEXT PRIMARY KEY, public_key BLOB NOT NULL)"
            )
            # Revocation tombstones prevent an identifier from being silently
            # rebound to a different key after its original trust anchor is removed.
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS revoked_agent_identity_ids ("
                "agent_id TEXT PRIMARY KEY, revoked_at INTEGER NOT NULL DEFAULT (unixepoch()))"
            )
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS consumed_authorization_nonces ("
                "nonce_digest TEXT PRIMARY KEY, agent_id TEXT NOT NULL, "
                "consumed_at INTEGER NOT NULL DEFAULT (unixepoch()))"
            )
            for row in self._db.execute(
                "SELECT agent_id FROM revoked_agent_identity_ids"
            ):
                if type(row) is not tuple or len(row) != 1 or type(row[0]) is not str:
                    raise RuntimeError("persisted_identity_registry_malformed")
                self._revoked_ids.add(row[0])
            for row in self._db.execute(
                "SELECT agent_id, public_key FROM trusted_agent_identities"
            ):
                if (
                    type(row) is not tuple or len(row) != 2
                    or type(row[0]) is not str or not row[0].strip()
                    or type(row[1]) is not bytes or len(row[1]) != PUBLIC_KEY_SIZE
                ):
                    raise RuntimeError("persisted_identity_registry_malformed")
                try:
                    if len(row[0].encode("utf-8")) > MAX_ID_SIZE:
                        raise ValueError
                except (UnicodeEncodeError, ValueError):
                    raise RuntimeError("persisted_identity_registry_malformed") from None
                self._keys[row[0]] = bytes(row[1])

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("identity_registry_closed")

    def register(self, identity: AgentIdentity) -> None:
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            raise ValueError("invalid_agent_identity")
        with self._lock:
            self._ensure_open()
            if self._db is None:
                if identity.agent_id in self._revoked_ids:
                    raise PermissionError("agent_identity_id_permanently_revoked")
                if identity.agent_id in self._keys:
                    raise ValueError("agent_identity_already_registered")
                self._keys[identity.agent_id] = bytes(identity.public_key)
                return
            self._db.execute("BEGIN IMMEDIATE")
            try:
                tombstone = self._db.execute(
                    "SELECT 1 FROM revoked_agent_identity_ids WHERE agent_id=?",
                    (identity.agent_id,),
                ).fetchone()
                if tombstone is not None:
                    raise PermissionError("agent_identity_id_permanently_revoked")
                row = self._db.execute(
                    "SELECT public_key FROM trusted_agent_identities WHERE agent_id=?",
                    (identity.agent_id,),
                ).fetchone()
                if row is not None:
                    raise ValueError("agent_identity_already_registered")
                self._db.execute(
                    "INSERT INTO trusted_agent_identities(agent_id, public_key) VALUES (?, ?)",
                    (identity.agent_id, identity.public_key),
                )
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
            self._keys[identity.agent_id] = bytes(identity.public_key)

    def rotate(
        self,
        identity: AgentIdentity,
        *,
        authorize_rotation: Callable[[AgentIdentity], bool],
    ) -> None:
        """Install a replacement key only through an explicit authorization gate.

        Rotation is available only after the identifier has been revoked and
        its previous active key removed. The authorization callback must
        validate an out-of-band, bounded rotation approval; it must not perform
        external I/O or invoke agent code. The revocation tombstone is retained
        as history, while the newly authorized key becomes the sole active key.
        """
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            raise ValueError("invalid_agent_identity")
        if not callable(authorize_rotation):
            raise TypeError("identity_rotation_authorizer_required")
        with self._lock:
            self._ensure_open()
            if self._db is None:
                if identity.agent_id not in self._revoked_ids or identity.agent_id in self._keys:
                    raise PermissionError("identity_rotation_requires_revoked_identity")
                try:
                    authorized = authorize_rotation(identity)
                except Exception:
                    authorized = False
                if authorized is not True:
                    raise PermissionError("identity_rotation_not_authorized")
                self._keys[identity.agent_id] = bytes(identity.public_key)
                return
            self._db.execute("BEGIN IMMEDIATE")
            try:
                tombstone = self._db.execute(
                    "SELECT 1 FROM revoked_agent_identity_ids WHERE agent_id=?",
                    (identity.agent_id,),
                ).fetchone()
                active = self._db.execute(
                    "SELECT 1 FROM trusted_agent_identities WHERE agent_id=?",
                    (identity.agent_id,),
                ).fetchone()
                if tombstone is None or active is not None:
                    raise PermissionError("identity_rotation_requires_revoked_identity")
                try:
                    authorized = authorize_rotation(identity)
                except Exception:
                    authorized = False
                if authorized is not True:
                    raise PermissionError("identity_rotation_not_authorized")
                self._db.execute(
                    "INSERT INTO trusted_agent_identities(agent_id, public_key) VALUES (?, ?)",
                    (identity.agent_id, identity.public_key),
                )
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
            self._keys[identity.agent_id] = bytes(identity.public_key)

    @staticmethod
    def rotation_statement(identity: AgentIdentity) -> bytes:
        """Canonical statement that an independent authority must sign."""
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            raise ValueError("invalid_agent_identity")
        return (
            b"noryx7/identity-rotation/v1\x00"
            + _identity_field(identity.agent_id)
            + hashlib.sha256(identity.public_key).digest()
        )

    def rotate_with_attestation(
        self,
        identity: AgentIdentity,
        *,
        attestation: AgentAttestation,
        authority_registry: "IdentityRegistry",
    ) -> None:
        """Rotate a revoked identifier only with a trusted authority signature.

        The authority must be trusted in a separate registry. Its Ed25519
        attestation is bound to the exact agent identifier and replacement
        public-key digest. The target registry still enforces the revoked-ID
        tombstone and serializes the final installation.
        """
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            raise ValueError("invalid_agent_identity")
        if type(authority_registry) is not IdentityRegistry or authority_registry is self:
            raise TypeError("distinct_identity_rotation_authority_registry_required")
        if (
            type(attestation) is not AgentAttestation
            or not attestation.is_well_formed()
            or attestation.identity.agent_id == identity.agent_id
            or attestation.statement != self.rotation_statement(identity)
        ):
            raise PermissionError("identity_rotation_attestation_invalid")

        def verify_and_commit(trusted_identity: AgentIdentity) -> None:
            # Keep the authority registry's trust lock/SQLite write transaction
            # held through installation. A concurrent authority revocation
            # cannot race between signature verification and key replacement.
            if (
                trusted_identity != attestation.identity
                or not AgentIdentityAuthority.verify(attestation)
            ):
                raise PermissionError("identity_rotation_attestation_invalid")
            self.rotate(identity, authorize_rotation=lambda _identity: True)

        try:
            authority_registry.with_trusted_identity(
                attestation.identity.agent_id, verify_and_commit,
            )
        except PermissionError as exc:
            if str(exc) == "agent_identity_not_trusted":
                raise PermissionError("identity_rotation_attestation_invalid") from None
            raise

    def revoke(self, agent_id: str) -> None:
        if type(agent_id) is not str or not agent_id.strip():
            raise ValueError("invalid_agent_id")
        try:
            if len(agent_id.encode("utf-8")) > MAX_ID_SIZE:
                raise ValueError("invalid_agent_id")
        except UnicodeEncodeError:
            raise ValueError("invalid_agent_id") from None
        with self._lock:
            self._ensure_open()
            if self._db is None:
                self._keys.pop(agent_id, None)
                self._revoked_ids.add(agent_id)
                return
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._db.execute(
                    "INSERT OR IGNORE INTO revoked_agent_identity_ids(agent_id) VALUES (?)",
                    (agent_id,),
                )
                self._db.execute(
                    "DELETE FROM trusted_agent_identities WHERE agent_id=?", (agent_id,),
                )
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise
            self._keys.pop(agent_id, None)
            self._revoked_ids.add(agent_id)

    def is_trusted(self, identity: AgentIdentity) -> bool:
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            return False
        with self._lock:
            self._ensure_open()
            if self._db is None:
                return self._keys.get(identity.agent_id) == identity.public_key
            row = self._db.execute(
                "SELECT public_key FROM trusted_agent_identities WHERE agent_id=?",
                (identity.agent_id,),
            ).fetchone()
            if row is None:
                self._keys.pop(identity.agent_id, None)
                return False
            if (
                type(row) is not tuple or len(row) != 1
                or type(row[0]) is not bytes or len(row[0]) != PUBLIC_KEY_SIZE
            ):
                raise RuntimeError("persisted_identity_registry_malformed")
            self._keys[identity.agent_id] = bytes(row[0])
            return row[0] == identity.public_key

    def with_trusted_identity(self, agent_id: str, callback: Callable[[AgentIdentity], T]) -> T:
        """Run a bounded verification/commit section against one live key.

        In SQLite mode BEGIN IMMEDIATE makes the trust read and callback atomic
        with respect to registry revocation/rotation in other processes.
        The callback must not perform external I/O or invoke agent code.
        """
        if type(agent_id) is not str or not agent_id.strip():
            raise ValueError("invalid_agent_id")
        try:
            if len(agent_id.encode("utf-8")) > MAX_ID_SIZE:
                raise ValueError("invalid_agent_id")
        except UnicodeEncodeError:
            raise ValueError("invalid_agent_id") from None
        if not callable(callback):
            raise TypeError("callback must be callable")
        with self._lock:
            self._ensure_open()
            if self._db is None:
                public_key = self._keys.get(agent_id)
                if public_key is None:
                    raise PermissionError("agent_identity_not_trusted")
                return callback(AgentIdentity(agent_id, bytes(public_key)))
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT public_key FROM trusted_agent_identities WHERE agent_id=?",
                    (agent_id,),
                ).fetchone()
                if row is None:
                    raise PermissionError("agent_identity_not_trusted")
                if (
                    type(row) is not tuple or len(row) != 1
                    or type(row[0]) is not bytes or len(row[0]) != PUBLIC_KEY_SIZE
                ):
                    raise RuntimeError("persisted_identity_registry_malformed")
                identity = AgentIdentity(agent_id, bytes(row[0]))
                result = callback(identity)
                self._db.execute("COMMIT")
                self._keys[agent_id] = bytes(row[0])
                return result
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    @staticmethod
    def _authorization_nonce_digest(nonce: str) -> str:
        if type(nonce) is not str or len(nonce) != 43 or any(
            char not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
            for char in nonce
        ):
            raise ValueError("invalid_authorization_nonce")
        return hashlib.sha256(
            b"noryx7/authorization-replay/v1\\x00" + nonce.encode("ascii")
        ).hexdigest()

    def authorization_nonce_consumed(self, nonce: str) -> bool:
        """Check durable replay state; malformed nonce inputs fail closed."""
        digest = self._authorization_nonce_digest(nonce)
        with self._lock:
            self._ensure_open()
            if self._db is None:
                return digest in self._consumed_authorization_nonces
            row = self._db.execute(
                "SELECT 1 FROM consumed_authorization_nonces WHERE nonce_digest=?",
                (digest,),
            ).fetchone()
            return row is not None

    def consume_authorization_nonce(
        self, identity: AgentIdentity, nonce: str,
    ) -> None:
        """Atomically bind one grant nonce to a currently trusted identity.

        SQLite mode inserts the replay tombstone inside the same BEGIN IMMEDIATE
        transaction as the live trust-anchor read. A process restart or a second
        registry instance therefore cannot make an admitted nonce reusable.
        The in-memory registry mode remains process-local by design.
        """
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            raise ValueError("invalid_authorization_identity")
        digest = self._authorization_nonce_digest(nonce)

        def consume(trusted_identity: AgentIdentity) -> None:
            if type(trusted_identity) is not AgentIdentity or trusted_identity != identity:
                raise PermissionError("agent_identity_not_trusted")
            if self._db is None:
                if digest in self._consumed_authorization_nonces:
                    raise PermissionError("authorization_grant_replayed")
                self._consumed_authorization_nonces.add(digest)
                return
            try:
                self._db.execute(
                    "INSERT INTO consumed_authorization_nonces"
                    "(nonce_digest, agent_id) VALUES (?, ?)",
                    (digest, identity.agent_id),
                )
            except sqlite3.IntegrityError:
                raise PermissionError("authorization_grant_replayed") from None

        self.with_trusted_identity(identity.agent_id, consume)

    def close(self) -> None:
        with self._lock:
            if self._db is not None and not self._closed:
                self._db.close()
            self._closed = True

    def __enter__(self) -> "IdentityRegistry":
        with self._lock:
            self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()


class AgentIdentityAuthority:
    """Creates and verifies Ed25519-backed agent identities and attestations."""

    @staticmethod
    def generate(agent_id: str) -> tuple[AgentIdentity, Ed25519PrivateKey]:
        if type(agent_id) is not str or not agent_id.strip():
            raise ValueError("invalid_agent_id")
        try:
            encoded_agent_id = agent_id.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("invalid_agent_id") from None
        if len(encoded_agent_id) > MAX_ID_SIZE:
            raise ValueError("agent_id_size_exceeded")
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        return AgentIdentity(agent_id, public_key), private_key

    @staticmethod
    def sign(identity: AgentIdentity, private_key: Ed25519PrivateKey, statement: bytes) -> AgentAttestation:
        if type(identity) is not AgentIdentity or not identity.is_well_formed() or not isinstance(private_key, Ed25519PrivateKey):
            raise ValueError("invalid_identity_signing_context")
        raw_public = private_key.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        if raw_public != identity.public_key:
            raise ValueError("identity_private_key_mismatch")
        signature = private_key.sign(_attestation_message(identity, statement))
        return AgentAttestation(identity, bytes(statement), signature)

    @staticmethod
    def verify(attestation: AgentAttestation, registry: IdentityRegistry | None = None) -> bool:
        if type(attestation) is not AgentAttestation or not attestation.is_well_formed():
            return False
        if registry is not None:
            if type(registry) is not IdentityRegistry or not registry.is_trusted(attestation.identity):
                return False
        try:
            Ed25519PublicKey.from_public_bytes(attestation.identity.public_key).verify(
                attestation.signature,
                _attestation_message(attestation.identity, attestation.statement),
            )
            return True
        except (InvalidSignature, ValueError, TypeError):
            return False

    @staticmethod
    def verify_identity(identity: AgentIdentity, registry: IdentityRegistry | None = None) -> bool:
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            return False
        if registry is None:
            return True
        return type(registry) is IdentityRegistry and registry.is_trusted(identity)
