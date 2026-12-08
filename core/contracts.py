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
        return (
            isinstance(self.task_id, str) and bool(self.task_id.strip())
            and isinstance(self.task_type, str) and bool(self.task_type.strip())
            and isinstance(self.objective, str) and bool(self.objective.strip())
            and isinstance(self.constraints, Mapping)
            and isinstance(self.verification_requirements, tuple)
            and all(isinstance(item, str) and bool(item.strip()) for item in self.verification_requirements)
            and isinstance(self.risk_class, str) and bool(self.risk_class.strip())
            and isinstance(self.execution_id, str) and len(self.execution_id.encode("utf-8")) <= 256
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
        return (
            isinstance(self.action_id, str) and bool(self.action_id.strip())
            and isinstance(self.action_type, str) and bool(self.action_type.strip())
            and isinstance(self.target, str)
            and isinstance(self.parameters, Mapping)
            and isinstance(self.risk_class, str) and bool(self.risk_class.strip())
            and isinstance(self.requires_authorization, bool)
            and isinstance(self.execution_id, str) and len(self.execution_id.encode("utf-8")) <= 256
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
