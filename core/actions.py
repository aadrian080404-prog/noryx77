from dataclasses import dataclass, replace
import hashlib
import hmac
import json
import math
import secrets
import threading
import time

from .contracts import ActionSpec, VerificationResult
from .identity import AgentIdentity, IdentityRegistry


@dataclass(frozen=True)
class ActionDecision:
    allowed: bool
    reason: str
    verification: VerificationResult


@dataclass(frozen=True)
class AuthorizationGrant:
    """One-shot capability bound to one exact action, execution and principal key."""
    action_id: str
    action_type: str
    target: str
    execution_id: str
    principal_id: str
    principal_key_fingerprint: str
    nonce: str
    expires_at: float
    signature: str


class AuthorizationAuthority:
    """Trusted issuer/verifier for short-lived, execution- and identity-bound grants."""
    def __init__(
        self,
        secret: bytes,
        *,
        clock=time.monotonic,
        max_ttl: float = 300.0,
        identity_registry: IdentityRegistry | None = None,
    ):
        if not isinstance(secret, bytes) or len(secret) < 32:
            raise ValueError("authorization secret must be at least 32 bytes")
        if not callable(clock) or isinstance(max_ttl, bool) or not isinstance(max_ttl, (int, float)) or not math.isfinite(float(max_ttl)) or max_ttl <= 0:
            raise ValueError("invalid authorization configuration")
        if identity_registry is not None and not isinstance(identity_registry, IdentityRegistry):
            raise ValueError("invalid identity registry")
        self._secret = bytes(secret)
        self._clock = clock
        self._max_ttl = float(max_ttl)
        self._identity_registry = identity_registry
        self._used: set[str] = set()
        self._lock = threading.Lock()

    @property
    def has_trusted_identity_registry(self) -> bool:
        """Whether grants are checked against a configured trust-anchor registry."""
        return self._identity_registry is not None

    def is_bound_to_identity_registry(self, registry: IdentityRegistry) -> bool:
        """Return whether this issuer uses this exact registry as its trust anchor."""
        return registry is not None and self._identity_registry is registry

    @staticmethod
    def _fingerprint(identity: AgentIdentity) -> str:
        if type(identity) is not AgentIdentity or not identity.is_well_formed():
            raise ValueError("invalid_agent_identity")
        return hashlib.sha256(identity.public_key).hexdigest()

    @staticmethod
    def _canonicalize(value):
        """Canonicalize bounded built-in values without executing subclass hooks."""
        budget = [0]

        def visit(item, depth):
            budget[0] += 1
            if budget[0] > 8192:
                raise ValueError("action_parameter_node_limit_exceeded")
            if depth > 32:
                raise ValueError("action_parameter_depth_limit_exceeded")

            item_type = type(item)
            if item is None or item_type in (bool, int):
                return item
            if item_type is str:
                try:
                    if len(item.encode("utf-8")) > 16384:
                        raise ValueError("action_parameter_string_too_large")
                except UnicodeEncodeError:
                    raise ValueError("action_parameter_invalid_unicode") from None
                return item
            if item_type is float:
                if not math.isfinite(item):
                    raise ValueError("non_finite_action_parameter")
                return item
            if item_type is dict:
                items = []
                for key, child in item.items():
                    if type(key) is not str:
                        raise ValueError("non_string_action_parameter_key")
                    try:
                        if len(key.encode("utf-8")) > 256:
                            raise ValueError("action_parameter_key_too_large")
                    except UnicodeEncodeError:
                        raise ValueError("action_parameter_invalid_unicode") from None
                    items.append((key, visit(child, depth + 1)))
                items.sort(key=lambda pair: pair[0])
                return {key: child for key, child in items}
            if item_type in (list, tuple):
                return [visit(child, depth + 1) for child in item]
            raise ValueError("unsupported_action_parameter_type")

        canonical = visit(value, 0)
        encoded = json.dumps(
            canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        if len(encoded) > 65536:
            raise ValueError("action_parameter_payload_too_large")
        return canonical

    @classmethod
    def _action_fingerprint(cls, action: ActionSpec) -> str:
        if type(action) is not ActionSpec or not action.is_well_formed():
            raise ValueError("invalid action")
        canonical = {
            "action_id": action.action_id,
            "action_type": action.action_type,
            "target": action.target,
            "parameters": cls._canonicalize(action.parameters),
            "risk_class": action.risk_class,
            "requires_authorization": action.requires_authorization,
            "execution_id": action.execution_id,
        }
        encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @classmethod
    def _payload(cls, action: ActionSpec, execution_id: str, principal_id: str, principal_key_fingerprint: str, nonce: str, expires_at: float) -> bytes:
        fields = {
            "action_fingerprint": cls._action_fingerprint(action),
            "execution_id": execution_id,
            "principal_id": principal_id,
            "principal_key_fingerprint": principal_key_fingerprint,
            "nonce": nonce,
            "expires_at": expires_at,
        }
        return json.dumps(fields, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    def _sign(self, action: ActionSpec, execution_id: str, principal_id: str, principal_key_fingerprint: str, nonce: str, expires_at: float) -> str:
        return hmac.new(self._secret, self._payload(action, execution_id, principal_id, principal_key_fingerprint, nonce, expires_at), hashlib.sha256).hexdigest()

    def issue(self, action: ActionSpec, execution_id: str, *, principal: AgentIdentity | None = None, ttl: float = 60.0) -> AuthorizationGrant:
        if type(action) is not ActionSpec or not action.is_well_formed():
            raise ValueError("invalid action")
        if not isinstance(execution_id, str) or not execution_id.strip() or len(execution_id.encode("utf-8")) > 256:
            raise ValueError("invalid execution identity")
        if not isinstance(ttl, (int, float)) or isinstance(ttl, bool) or not math.isfinite(float(ttl)) or ttl <= 0 or ttl > self._max_ttl:
            raise ValueError("invalid authorization ttl")
        if action.execution_id != execution_id:
            raise ValueError("execution identity mismatch")
        # Compute before issuing so unsupported/non-canonical parameters cannot receive a capability.
        self._action_fingerprint(action)
        if self._identity_registry is not None:
            if type(principal) is not AgentIdentity or not self._identity_registry.is_trusted(principal):
                raise ValueError("untrusted_authorization_principal")
        elif principal is not None and type(principal) is not AgentIdentity:
            raise ValueError("invalid_authorization_principal")
        principal_id = principal.agent_id if principal is not None else ""
        fingerprint = self._fingerprint(principal) if principal is not None else ""
        nonce = secrets.token_urlsafe(32)
        expires_at = float(self._clock()) + float(ttl)
        signature = self._sign(action, execution_id, principal_id, fingerprint, nonce, expires_at)
        return AuthorizationGrant(action.action_id, action.action_type, action.target, execution_id, principal_id, fingerprint, nonce, expires_at, signature)

    def _verify_unconsumed(self, action: ActionSpec, execution_id: str, grant: AuthorizationGrant, principal: AgentIdentity | None = None) -> bool:
        if (
            type(grant) is not AuthorizationGrant
            or type(execution_id) is not str
            or not execution_id.strip()
            or type(grant.action_id) is not str
            or type(grant.action_type) is not str
            or type(grant.target) is not str
            or type(grant.execution_id) is not str
            or type(grant.principal_id) is not str
            or type(grant.principal_key_fingerprint) is not str
            or type(grant.nonce) is not str
            or type(grant.signature) is not str
            or type(grant.expires_at) is not float
            or not math.isfinite(grant.expires_at)
        ):
            return False
        if (
            len(grant.nonce) != 43
            or any(ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for ch in grant.nonce)
            or len(grant.signature) != 64
            or any(ch not in "0123456789abcdef" for ch in grant.signature)
        ):
            return False
        try:
            action_fingerprint = self._action_fingerprint(action)
        except (TypeError, ValueError, OverflowError):
            return False
        if (
            grant.action_id != action.action_id
            or grant.action_type != action.action_type
            or grant.target != action.target
            or grant.execution_id != execution_id
            or action.execution_id != execution_id
        ):
            return False
        if self._identity_registry is not None:
            if type(principal) is not AgentIdentity or not self._identity_registry.is_trusted(principal):
                return False
        if principal is not None:
            if type(principal) is not AgentIdentity or not principal.is_well_formed():
                return False
            if grant.principal_id != principal.agent_id:
                return False
            if not hmac.compare_digest(grant.principal_key_fingerprint, self._fingerprint(principal)):
                return False
        elif grant.principal_id or grant.principal_key_fingerprint:
            return False
        expected = hmac.new(
            self._secret,
            json.dumps(
                {
                    "action_fingerprint": action_fingerprint,
                    "execution_id": execution_id,
                    "principal_id": grant.principal_id,
                    "principal_key_fingerprint": grant.principal_key_fingerprint,
                    "nonce": grant.nonce,
                    "expires_at": grant.expires_at,
                },
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(grant.signature, expected):
            return False
        if not isinstance(grant.expires_at, (int, float)) or isinstance(grant.expires_at, bool) or not math.isfinite(float(grant.expires_at)):
            return False
        if self._clock() >= grant.expires_at:
            return False
        return True

    def verify(self, action: ActionSpec, execution_id: str, grant: AuthorizationGrant, *, principal: AgentIdentity | None = None) -> bool:
        """Check authenticity, current trust and durable replay state without consuming."""
        if not self._verify_unconsumed(action, execution_id, grant, principal):
            return False
        if self._identity_registry is not None:
            try:
                if self._identity_registry.authorization_nonce_consumed(grant.nonce):
                    return False
            except (TypeError, ValueError, RuntimeError):
                return False
        with self._lock:
            return grant.nonce not in self._used

    def consume(self, action: ActionSpec, execution_id: str, grant: AuthorizationGrant, *, principal: AgentIdentity | None = None) -> bool:
        """Atomically consume a still-valid grant and persist replay state with trust."""
        if not self._verify_unconsumed(action, execution_id, grant, principal):
            return False
        with self._lock:
            if grant.nonce in self._used:
                return False
            if self._identity_registry is not None:
                if type(principal) is not AgentIdentity:
                    return False
                try:
                    self._identity_registry.consume_authorization_nonce(principal, grant.nonce)
                except (PermissionError, TypeError, ValueError, RuntimeError):
                    return False
            self._used.add(grant.nonce)
            return True

    def consume_and_execute(self, action: ActionSpec, execution_id: str, grant: AuthorizationGrant, principal: AgentIdentity, executor) -> tuple[bool, object | None]:
        """Atomically admit a grant against persistent revocation, then dispatch.

        The identity registry transaction covers only trust revalidation and
        grant admission. Arbitrary executor code runs after that transaction
        closes, so a slow provider/agent cannot hold SQLite's write lock.
        Revocation ordered after admission does not retroactively cancel an
        already admitted in-flight operation.
        """
        if not callable(executor) or self._identity_registry is None:
            return False, None
        if not self._verify_unconsumed(action, execution_id, grant, principal):
            return False, None
        with self._lock:
            if grant.nonce in self._used:
                return False, None

            try:
                # The registry persists nonce consumption in the same SQLite
                # transaction as its trusted-key read. This closes the crash
                # window between identity admission and process-local replay
                # bookkeeping, and serializes concurrent registry instances.
                self._identity_registry.consume_authorization_nonce(
                    principal, grant.nonce,
                )
            except (PermissionError, TypeError, ValueError, RuntimeError):
                return False, None

            self._used.add(grant.nonce)

        # Never execute provider/agent code while holding registry/SQLite locks.
        # A dispatch admitted before a later revocation is an in-flight action.
        return True, executor()


class ActionGate:
    """Final fail-closed gate before an action can reach a tool/controller."""
    def __init__(self, policy, security, limits, authorization: AuthorizationAuthority | None = None):
        self.policy = policy
        self.security = security
        self.limits = limits
        self.authorization = authorization

    def is_canonical_for(self, verifier=None, *, require_builtin_policy=False) -> bool:
        """Check that the gate and its authority dependencies are canonical concrete types.

        Subclasses can override authorization behavior. Protected compositions
        therefore accept only this exact gate with one shared policy, recovery
        authority and verifier binding.
        """
        from .limits import RuntimeLimits
        from .policy import PolicyEngine
        from .recovery import RecoveryController
        from .security import SecurityBoundary

        return (
            type(self) is ActionGate
            and (not require_builtin_policy or type(self.policy) is PolicyEngine)
            and type(self.security) is SecurityBoundary
            and self.security.policy is self.policy
            and type(self.limits) is RuntimeLimits
            and type(self.security.recovery) is RecoveryController
            and self.security.verifier is not None
            and (verifier is None or self.security.verifier is verifier)
            and (
                self.authorization is None
                or type(self.authorization) is AuthorizationAuthority
            )
        )

    def authorize(self, action: ActionSpec, calls_used: int = 0, *, execution_id: str | None = None, grant: AuthorizationGrant | None = None, principal: AgentIdentity | None = None) -> ActionDecision:
        if type(action) is not ActionSpec or not action.is_well_formed():
            return ActionDecision(False, "invalid action contract", VerificationResult(False, "action_gate", "invalid_action_contract"))
        if isinstance(calls_used, bool) or not isinstance(calls_used, int) or calls_used < 0:
            return ActionDecision(False, "invalid call count", VerificationResult(False, "action_gate", "invalid_call_count"))
        if execution_id is not None:
            if not isinstance(execution_id, str) or not execution_id.strip() or len(execution_id.encode("utf-8")) > 256:
                return ActionDecision(False, "invalid execution identity", VerificationResult(False, "action_gate", "invalid_execution_identity"))
            if action.execution_id != execution_id:
                return ActionDecision(False, "execution identity mismatch", VerificationResult(False, "action_gate", "execution_identity_mismatch"))
        elif action.execution_id:
            return ActionDecision(False, "execution identity required", VerificationResult(False, "action_gate", "execution_identity_required"))
        if self.limits.max_actions_per_task - calls_used <= 0:
            return ActionDecision(False, "action budget exceeded", VerificationResult(False, "action_gate", "budget"))
        evaluation_action = action
        authorization_pending = action.requires_authorization
        if authorization_pending:
            if self.authorization is None or execution_id is None or grant is None:
                return ActionDecision(False, "authorization required", VerificationResult(False, "action_gate", "authorization_required"))
            try:
                if not self.authorization.verify(action, execution_id, grant, principal=principal):
                    return ActionDecision(False, "invalid authorization grant", VerificationResult(False, "action_gate", "invalid_authorization_grant"))
            except Exception:
                return ActionDecision(False, "authorization verification failure", VerificationResult(False, "action_gate", "authorization_verification_failure"))
            evaluation_action = replace(action, requires_authorization=False)
        try:
            policy_allowed = self.policy.allows(evaluation_action)
        except Exception:
            return ActionDecision(False, "policy evaluation failure", VerificationResult(False, "action_gate", "policy_evaluation_failure"))
        if not policy_allowed:
            return ActionDecision(False, "policy denied", VerificationResult(False, "action_gate", "policy"))
        try:
            security_allowed = self.security.allows(evaluation_action)
        except Exception:
            return ActionDecision(False, "security evaluation failure", VerificationResult(False, "action_gate", "security_evaluation_failure"))
        if not security_allowed:
            return ActionDecision(False, "security boundary denied", VerificationResult(False, "action_gate", "security"))
        if authorization_pending:
            try:
                if not self.authorization.consume(action, execution_id, grant, principal=principal):
                    return ActionDecision(False, "invalid authorization grant", VerificationResult(False, "action_gate", "invalid_authorization_grant"))
            except Exception:
                return ActionDecision(False, "authorization verification failure", VerificationResult(False, "action_gate", "authorization_verification_failure"))
        return ActionDecision(True, "allowed", VerificationResult(True, "action_gate", "authorized"))

    def authorize_and_execute(self, action: ActionSpec, executor, calls_used: int = 0, *, execution_id: str | None = None, grant: AuthorizationGrant | None = None, principal: AgentIdentity | None = None) -> tuple[ActionDecision, object | None]:
        """Gate and dispatch an action, atomically for identity-bound authorized actions."""
        if type(action) is not ActionSpec or not action.is_well_formed():
            return self.authorize(action, calls_used, execution_id=execution_id, grant=grant, principal=principal), None
        if not callable(executor):
            return ActionDecision(False, "invalid executor", VerificationResult(False, "action_gate", "invalid_executor")), None
        if isinstance(calls_used, bool) or not isinstance(calls_used, int) or calls_used < 0:
            return ActionDecision(False, "invalid call count", VerificationResult(False, "action_gate", "invalid_call_count")), None
        if self.limits.max_actions_per_task - calls_used <= 0:
            return ActionDecision(False, "action budget exceeded", VerificationResult(False, "action_gate", "budget")), None
        if execution_id is not None:
            if not isinstance(execution_id, str) or not execution_id.strip() or len(execution_id.encode("utf-8")) > 256:
                return ActionDecision(False, "invalid execution identity", VerificationResult(False, "action_gate", "invalid_execution_identity")), None
            if action.execution_id != execution_id:
                return ActionDecision(False, "execution identity mismatch", VerificationResult(False, "action_gate", "execution_identity_mismatch")), None
        elif action.execution_id:
            return ActionDecision(False, "execution identity required", VerificationResult(False, "action_gate", "execution_identity_required")), None

        if not action.requires_authorization:
            decision = self.authorize(action, calls_used, execution_id=execution_id, grant=grant, principal=principal)
            if not decision.allowed:
                return decision, None
            try:
                return decision, executor()
            except Exception:
                return ActionDecision(False, "execution failure", VerificationResult(False, "action_gate", "execution_failure")), None

        if self.authorization is None or execution_id is None or grant is None or principal is None:
            return self.authorize(action, calls_used, execution_id=execution_id, grant=grant, principal=principal), None

        evaluation_action = replace(action, requires_authorization=False)
        try:
            if not self.authorization.verify(action, execution_id, grant, principal=principal):
                return ActionDecision(False, "invalid authorization grant", VerificationResult(False, "action_gate", "invalid_authorization_grant")), None
            if not self.policy.allows(evaluation_action):
                return ActionDecision(False, "policy denied", VerificationResult(False, "action_gate", "policy")), None
            if not self.security.allows(evaluation_action):
                return ActionDecision(False, "security boundary denied", VerificationResult(False, "action_gate", "security")), None
        except Exception:
            return ActionDecision(False, "authorization verification failure", VerificationResult(False, "action_gate", "authorization_verification_failure")), None

        try:
            consumed, result = self.authorization.consume_and_execute(action, execution_id, grant, principal, executor)
        except Exception:
            return ActionDecision(False, "execution failure", VerificationResult(False, "action_gate", "execution_failure")), None
        if not consumed:
            return ActionDecision(False, "invalid authorization grant", VerificationResult(False, "action_gate", "invalid_authorization_grant")), None
        return ActionDecision(True, "allowed", VerificationResult(True, "action_gate", "authorized")), result
