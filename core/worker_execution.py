"""Immutable identity envelope for the canonical HYPERSYNTH worker boundary.

This is a data contract only. It deliberately performs no dispatch, authorization,
provider call, recovery transition, or commit on its own.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class WorkerExecutionEnvelope:
    """Bound execution identity and immutable references for one worker step.

    Mutable runtime objects are represented by stable identifiers/digests rather
    than embedded references. Registries must re-resolve and revalidate these
    bindings at dispatch and result admission; this object is not an authority
    token and does not itself prove that any referenced evidence is trusted.
    """

    task_id: str
    execution_id: str
    step_id: str
    principal_id: str
    agent_id: str
    required_skill: str
    skill_version: str
    qualification_revision: str
    qualification_evidence_digest: str
    recovery_epoch: int
    uif_route_id: str
    interaction_context_digest: str
    action_spec_digest: str
    capability_id: str
    capability_version: str
    effect_class: str
    provider_operation_id: str | None = None

    VALID_EFFECT_CLASSES: ClassVar[frozenset[str]] = frozenset({
        "pure", "idempotent", "non_idempotent", "unknown",
    })
    MAX_TEXT_BYTES: ClassVar[int] = 256

    def __post_init__(self) -> None:
        text_fields = (
            "task_id", "execution_id", "step_id", "principal_id", "agent_id",
            "required_skill", "skill_version", "qualification_revision",
            "qualification_evidence_digest", "uif_route_id",
            "interaction_context_digest", "action_spec_digest",
            "capability_id", "capability_version",
        )
        for field_name in text_fields:
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{field_name}_required")
            if len(value.encode("utf-8")) > self.MAX_TEXT_BYTES:
                raise ValueError(f"{field_name}_too_long")

        for field_name in (
            "qualification_evidence_digest",
            "interaction_context_digest",
            "action_spec_digest",
        ):
            value = getattr(self, field_name)
            if re.fullmatch(r"[0-9a-f]{64}", value) is None:
                raise ValueError(f"{field_name}_invalid_digest")

        if isinstance(self.recovery_epoch, bool) or not isinstance(self.recovery_epoch, int):
            raise ValueError("invalid_recovery_epoch")
        if self.recovery_epoch < 0:
            raise ValueError("invalid_recovery_epoch")
        if not isinstance(self.effect_class, str) or self.effect_class not in self.VALID_EFFECT_CLASSES:
            raise ValueError("invalid_effect_class")

        if self.effect_class != "pure":
            operation_id = self.provider_operation_id
            if not isinstance(operation_id, str) or not operation_id.strip():
                raise ValueError("provider_operation_id_required_for_effect")
            if len(operation_id.encode("utf-8")) > self.MAX_TEXT_BYTES:
                raise ValueError("provider_operation_id_too_long")
        elif self.provider_operation_id is not None:
            if not isinstance(self.provider_operation_id, str) or not self.provider_operation_id.strip():
                raise ValueError("invalid_provider_operation_id")
            if len(self.provider_operation_id.encode("utf-8")) > self.MAX_TEXT_BYTES:
                raise ValueError("provider_operation_id_too_long")

    def validate_runtime_bindings(self, task, action) -> None:
        """Reject a TaskSpec/ActionSpec pair that does not match this envelope.

        This checks structural identity only. It does not replace ActionGate,
        supervisor admission, qualification lookups, recovery fencing or effect
        reconciliation; those authorities must still run at execution time.
        """
        from .contracts import ActionSpec, TaskSpec

        if not isinstance(task, TaskSpec) or not task.is_well_formed():
            raise ValueError("worker_task_invalid")
        if not isinstance(action, ActionSpec) or not action.is_well_formed():
            raise ValueError("worker_action_invalid")
        if task.task_id != self.step_id:
            raise ValueError("worker_task_identity_mismatch")
        if task.execution_id != self.execution_id or action.execution_id != self.execution_id:
            raise ValueError("worker_execution_identity_mismatch")
        if task.risk_class != action.risk_class:
            raise ValueError("worker_risk_class_mismatch")
        if action.action_id != "act:" + self.step_id:
            raise ValueError("worker_action_identity_mismatch")
        if action.action_type != self.capability_id:
            raise ValueError("worker_capability_mismatch")
        if action.target != task.objective:
            raise ValueError("worker_action_target_mismatch")
        expected_parameters = {
            "task_id": task.task_id,
            "task_type": task.task_type,
            "risk_class": task.risk_class,
            "execution_id": task.execution_id,
        }
        if any(action.parameters.get(key) != value for key, value in expected_parameters.items()):
            raise ValueError("worker_action_task_binding_mismatch")
