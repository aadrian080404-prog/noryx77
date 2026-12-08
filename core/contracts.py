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
