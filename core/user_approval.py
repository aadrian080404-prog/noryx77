"""User-signed, action-scoped approval proofs.

This module verifies an approval produced by the enrolled user's private key.
It is intentionally separate from AuthorizationAuthority: gateway authentication
and a runtime-issued HMAC grant are not evidence of user consent.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
import sqlite3
import time
from threading import RLock
from typing import Callable

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .canonical_digest import canonical_json_bytes
from .contracts import ActionSpec
from .sqlite_utils import enable_wal


_APPROVAL_DOMAIN = "noryx7/user-action-approval/v1"
_NONCE_RE = re.compile(r"[A-Za-z0-9_-]{43}")
_HEX_64_RE = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True, slots=True)
class UserActionApproval:
    """User-key signature over one exact action and one runtime policy epoch."""

    principal_id: str
    key_id: str
    key_version: int
    action_digest: str
    execution_id: str
    policy_revision: str
    recovery_epoch: int
    nonce: str
    issued_at: int
    expires_at: int
    signature: bytes


class UserActionApprovalVerifier:
    """Durable one-time verifier bound to the enrolled user's active Ed25519 key.

    The registry's active-key lease serializes verification with key revocation.
    The local SQLite database serializes nonce consumption across verifier
    instances. Both stores must be durable for this verifier to be constructed.
    """

    def __init__(
        self,
        registry,
        sqlite_path: str,
        *,
        clock: Callable[[], int] = lambda: int(time.time()),
        max_ttl_seconds: int = 180,
    ) -> None:
        from gateway.principal_proof import PrincipalKeyRegistry

        if type(registry) is not PrincipalKeyRegistry or registry.durable is not True:
            raise ValueError("durable_principal_key_registry_required")
        if type(sqlite_path) is not str or not sqlite_path.strip() or sqlite_path == ":memory:":
            raise ValueError("durable_user_approval_path_required")
        try:
            if len(sqlite_path.encode("utf-8")) > 4096:
                raise ValueError("durable_user_approval_path_invalid")
        except UnicodeEncodeError:
            raise ValueError("durable_user_approval_path_invalid") from None
        if not callable(clock):
            raise ValueError("user_approval_clock_required")
        if type(max_ttl_seconds) is not int or not 1 <= max_ttl_seconds <= 600:
            raise ValueError("invalid_user_approval_ttl")
        self._registry = registry
        self._clock = clock
        self._max_ttl = max_ttl_seconds
        self._lock = RLock()
        self._closed = False
        self._db = sqlite3.connect(
            sqlite_path, timeout=30, isolation_level=None, check_same_thread=False,
        )
        enable_wal(self._db)
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS consumed_user_approvals ("
            "nonce TEXT PRIMARY KEY, principal_id TEXT NOT NULL, key_id TEXT NOT NULL, "
            "key_version INTEGER NOT NULL, action_digest TEXT NOT NULL, "
            "execution_id TEXT NOT NULL, policy_revision TEXT NOT NULL, "
            "recovery_epoch INTEGER NOT NULL, consumed_at INTEGER NOT NULL)"
        )

    @staticmethod
    def action_digest(action: ActionSpec) -> str:
        if type(action) is not ActionSpec or not action.is_well_formed():
            raise ValueError("invalid_user_approval_action")
        payload = {
            "action_id": action.action_id,
            "action_type": action.action_type,
            "target": action.target,
            "parameters": action.parameters,
            "risk_class": action.risk_class,
            "requires_authorization": action.requires_authorization,
            "execution_id": action.execution_id,
        }
        return hashlib.sha256(canonical_json_bytes(payload)).hexdigest()

    @staticmethod
    def statement(approval: UserActionApproval) -> bytes:
        if type(approval) is not UserActionApproval:
            raise ValueError("invalid_user_action_approval")
        payload = {
            "action_digest": approval.action_digest,
            "domain": _APPROVAL_DOMAIN,
            "execution_id": approval.execution_id,
            "expires_at": approval.expires_at,
            "issued_at": approval.issued_at,
            "key_id": approval.key_id,
            "key_version": approval.key_version,
            "nonce": approval.nonce,
            "policy_revision": approval.policy_revision,
            "principal_id": approval.principal_id,
            "recovery_epoch": approval.recovery_epoch,
        }
        return canonical_json_bytes(payload)

    def verify_and_consume(
        self,
        action: ActionSpec,
        *,
        principal_id: str,
        key_id: str,
        key_version: int,
        policy_revision: str,
        recovery_epoch: int,
        approval: UserActionApproval,
    ) -> bool:
        """Verify exact bindings and atomically consume the signed nonce."""
        if type(action) is not ActionSpec or not action.is_well_formed() or action.requires_authorization is not True:
            return False
        if (
            type(principal_id) is not str or not principal_id.strip()
            or type(key_id) is not str or not key_id.strip()
            or type(key_version) is not int or key_version <= 0
            or type(policy_revision) is not str or not policy_revision.strip()
            or type(recovery_epoch) is not int or recovery_epoch < 0
            or type(approval) is not UserActionApproval
        ):
            return False
        try:
            if len(policy_revision.encode("utf-8")) > 256:
                return False
            action_hash = self.action_digest(action)
            now = self._clock()
            if type(now) is not int or now <= 0:
                return False
            if (
                type(approval.principal_id) is not str
                or type(approval.key_id) is not str
                or type(approval.key_version) is not int
                or type(approval.action_digest) is not str
                or type(approval.execution_id) is not str
                or type(approval.policy_revision) is not str
                or type(approval.recovery_epoch) is not int
                or type(approval.nonce) is not str
                or type(approval.issued_at) is not int
                or type(approval.expires_at) is not int
                or type(approval.signature) is not bytes
                or approval.principal_id != principal_id
                or approval.key_id != key_id
                or approval.key_version != key_version
                or approval.action_digest != action_hash
                or approval.execution_id != action.execution_id
                or approval.policy_revision != policy_revision
                or approval.recovery_epoch != recovery_epoch
                or _NONCE_RE.fullmatch(approval.nonce) is None
                or approval.issued_at > now
                or approval.expires_at <= now
                or approval.expires_at <= approval.issued_at
                or approval.expires_at - approval.issued_at > self._max_ttl
                or len(approval.signature) != 64
                or _HEX_64_RE.fullmatch(approval.action_digest) is None
            ):
                return False
            statement = self.statement(approval)
        except (TypeError, ValueError, OverflowError, UnicodeError):
            return False

        def verify_active_record(record) -> bool:
            if record.principal_id != principal_id or record.key_id != key_id or record.key_version != key_version:
                return False
            try:
                Ed25519PublicKey.from_public_bytes(record.public_key).verify(
                    approval.signature, statement,
                )
            except (InvalidSignature, ValueError, TypeError):
                return False

            with self._lock:
                if self._closed:
                    return False
                try:
                    self._db.execute("BEGIN IMMEDIATE")
                    self._db.execute(
                        "INSERT INTO consumed_user_approvals "
                        "(nonce,principal_id,key_id,key_version,action_digest,execution_id,"
                        "policy_revision,recovery_epoch,consumed_at) VALUES (?,?,?,?,?,?,?,?,?)",
                        (
                            approval.nonce, principal_id, key_id, key_version,
                            action_hash, action.execution_id, policy_revision,
                            recovery_epoch, now,
                        ),
                    )
                    self._db.execute("COMMIT")
                    return True
                except sqlite3.IntegrityError:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    return False
                except BaseException:
                    if self._db.in_transaction:
                        self._db.execute("ROLLBACK")
                    raise

        try:
            return self._registry.with_active_key(key_id, key_version, verify_active_record) is True
        except (PermissionError, RuntimeError, TypeError, ValueError):
            return False

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._db.close()
                self._closed = True


class UserApprovalGrantResolver:
    """Bridge user-signed consent to the runtime's one-shot worker grant.

    Compatible with Hypersynth's authorization_grant_resolver callback:
    (action, authenticated_worker_principal, authenticated_user_principal).
    The approval is consumed before a runtime grant is issued; if grant
    issuance fails, the user approval remains consumed (fail closed).
    """

    def __init__(
        self,
        verifier: UserActionApprovalVerifier,
        authorization_authority,
        approval_resolver: Callable,
        *,
        policy_revision: str,
        recovery_epoch_resolver: Callable[[], int],
    ) -> None:
        from .actions import AuthorizationAuthority

        if type(verifier) is not UserActionApprovalVerifier:
            raise ValueError("user_approval_verifier_required")
        if (
            type(authorization_authority) is not AuthorizationAuthority
            or authorization_authority.has_trusted_identity_registry is not True
        ):
            raise ValueError("trusted_worker_identity_registry_required")
        if not callable(approval_resolver) or not callable(recovery_epoch_resolver):
            raise ValueError("user_approval_resolvers_required")
        if type(policy_revision) is not str or not policy_revision.strip():
            raise ValueError("user_approval_policy_revision_required")
        try:
            if len(policy_revision.encode("utf-8")) > 256:
                raise ValueError("user_approval_policy_revision_invalid")
        except UnicodeEncodeError:
            raise ValueError("user_approval_policy_revision_invalid") from None
        self._verifier = verifier
        self._authority = authorization_authority
        self._approval_resolver = approval_resolver
        self._policy_revision = policy_revision
        self._recovery_epoch_resolver = recovery_epoch_resolver

    def __call__(self, action, authenticated_worker_principal, authenticated_user_principal):
        from .contracts import AuthenticatedUserPrincipal
        from .identity import AgentIdentity

        if (
            type(authenticated_worker_principal) is not AgentIdentity
            or not authenticated_worker_principal.is_well_formed()
            or type(authenticated_user_principal) is not AuthenticatedUserPrincipal
            or authenticated_user_principal.is_gateway_verified() is not True
            or not authenticated_user_principal.is_well_formed()
        ):
            raise PermissionError("user_approval_identity_binding_required")
        epoch = self._recovery_epoch_resolver()
        if type(epoch) is not int or epoch < 0:
            raise PermissionError("user_approval_recovery_epoch_unavailable")
        approval = self._approval_resolver(action, authenticated_user_principal)
        if type(approval) is not UserActionApproval:
            raise PermissionError("user_action_approval_missing")
        accepted = self._verifier.verify_and_consume(
            action,
            principal_id=authenticated_user_principal.principal_id,
            key_id=authenticated_user_principal.key_id,
            key_version=authenticated_user_principal.key_version,
            policy_revision=self._policy_revision,
            recovery_epoch=epoch,
            approval=approval,
        )
        if accepted is not True:
            raise PermissionError("user_action_approval_rejected")
        return self._authority.issue(
            action, action.execution_id,
            principal=authenticated_worker_principal,
        )
