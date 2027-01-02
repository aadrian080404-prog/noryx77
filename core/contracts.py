from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    task_type: str
    objective: str
    input: Any
    constraints: Mapping[str, Any] = field(default_factory=dict)
    verification_requirements: tuple[str, ...] = ()
    risk_class: str = "normal"
    execution_id: str = ""

    def is_well_formed(self) -> bool:
        def valid_text(value: object, *, required: bool = True, max_bytes: int | None = None) -> bool:
            if type(value) is not str:
                return False
            try:
                encoded_length = len(value.encode("utf-8"))
            except UnicodeEncodeError:
                return False
            return (not required or bool(value.strip())) and (
                max_bytes is None or encoded_length <= max_bytes
            )

        return (
            valid_text(self.task_id)
            and valid_text(self.task_type)
            and valid_text(self.objective)
            and type(self.constraints) is dict
            and all(type(key) is str for key in self.constraints)
            and type(self.verification_requirements) is tuple
            and all(valid_text(item) for item in self.verification_requirements)
            and valid_text(self.risk_class)
            and valid_text(self.execution_id, required=False, max_bytes=256)
        )


@dataclass(frozen=True)
class ActionSpec:
    action_id: str
    action_type: str
    target: str = ""
    parameters: Mapping[str, Any] = field(default_factory=dict)
    risk_class: str = "normal"
    requires_authorization: bool = False
    execution_id: str = ""

    def is_well_formed(self) -> bool:
        def valid_text(value: object, *, required: bool = True, max_bytes: int | None = None) -> bool:
            if type(value) is not str:
                return False
            try:
                encoded_length = len(value.encode("utf-8"))
            except UnicodeEncodeError:
                return False
            return (not required or bool(value.strip())) and (
                max_bytes is None or encoded_length <= max_bytes
            )

        return (
            valid_text(self.action_id)
            and valid_text(self.action_type)
            and valid_text(self.target, required=False)
            and type(self.parameters) is dict
            and all(type(key) is str for key in self.parameters)
            and valid_text(self.risk_class)
            and type(self.requires_authorization) is bool
            and valid_text(self.execution_id, required=False, max_bytes=256)
        )


@dataclass(frozen=True)
class VerificationResult:
    valid: bool
    stage: str
    reason: str = ""
    details: tuple[str, ...] = ()

    def is_well_formed(self) -> bool:
        # Verification objects cross trust boundaries. Exact built-in field
        # types prevent subclasses from overriding comparisons or strip().
        return (
            type(self.valid) is bool
            and type(self.stage) is str and bool(self.stage.strip())
            and type(self.reason) is str
            and type(self.details) is tuple
            and all(type(item) is str for item in self.details)
        )


@dataclass(frozen=True)
class AgentResult:
    agent_id: str
    task_id: str
    status: str
    output: Any = None
    verification: VerificationResult | None = None
    execution_id: str = ""

    def is_well_formed(self) -> bool:
        # A verification attached to an agent result is evidence crossing
        # the worker boundary. Require the canonical contract itself, and
        # validate its fields rather than trusting a subclass override.
        verification_well_formed = (
            self.verification is None
            or (
                type(self.verification) is VerificationResult
                and self.verification.is_well_formed()
            )
        )
        def valid_text(value: object, *, max_bytes: int | None = None) -> bool:
            if type(value) is not str:
                return False
            try:
                encoded_length = len(value.encode("utf-8"))
            except UnicodeEncodeError:
                return False
            return bool(value.strip()) and (
                max_bytes is None or encoded_length <= max_bytes
            )

        def valid_optional_execution_id(value: object) -> bool:
            if type(value) is not str:
                return False
            try:
                return len(value.encode("utf-8")) <= 256
            except UnicodeEncodeError:
                return False

        return (
            valid_text(self.agent_id)
            and valid_text(self.task_id)
            and valid_text(self.status)
            and verification_well_formed
            and valid_optional_execution_id(self.execution_id)
        )


@dataclass(frozen=True, slots=True)
class _GatewayPrincipalSeal:
    claims: tuple[object, ...]


@dataclass(frozen=True, slots=True)
class AuthenticatedUserPrincipal:
    """Verified end-user identity carried separately from a worker AgentIdentity.

    This is a typed projection of claims from a verified gateway session. It is
    not a signature, credential, or authority token; the gateway remains
    responsible for proof verification and live key-revocation checks.
    """

    principal_id: str
    key_id: str
    key_version: int
    challenge_id: str
    audience: str
    session_client_id: str
    method: str
    target: str
    body_sha256: str
    issued_at: int
    expires_at: int
    _gateway_seal: object | None = field(default=None, repr=False, compare=False)

    def _claims_tuple(self) -> tuple[object, ...]:
        return (
            self.principal_id, self.key_id, self.key_version, self.challenge_id,
            self.audience, self.session_client_id, self.method, self.target,
            self.body_sha256, self.issued_at, self.expires_at,
        )

    @classmethod
    def _from_verified_gateway_session(cls, **claims):
        """Create a claim-bound in-process capability after gateway verification.

        The seal binds the exact immutable claim tuple, so dataclasses.replace()
        cannot silently turn a verified principal into a different identity.
        This is not a defense against arbitrary code execution inside the
        trusted Python process.
        """
        principal = cls(**claims)
        object.__setattr__(
            principal, "_gateway_seal", _GatewayPrincipalSeal(principal._claims_tuple()),
        )
        return principal

    def is_gateway_verified(self) -> bool:
        seal = self._gateway_seal
        return (
            type(seal) is _GatewayPrincipalSeal
            and seal.claims == self._claims_tuple()
        )

    def is_well_formed(self) -> bool:
        import re

        text_fields = (
            self.principal_id, self.key_id, self.challenge_id, self.audience,
            self.session_client_id, self.method, self.target, self.body_sha256,
        )
        if any(type(value) is not str for value in text_fields):
            return False
        try:
            if any(not value.strip() or len(value.encode("utf-8")) > 256 for value in text_fields):
                return False
        except UnicodeEncodeError:
            return False
        return (
            type(self.key_version) is int and self.key_version > 0
            and type(self.issued_at) is int and self.issued_at > 0
            and type(self.expires_at) is int and self.expires_at > self.issued_at
            and self.method == "POST"
            and self.target == "/v1/session"
            and re.fullmatch(r"[0-9a-f]{64}", self.body_sha256) is not None
            and self.audience == "noryx7-gateway"
        )
