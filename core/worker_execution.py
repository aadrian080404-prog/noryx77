"""Immutable identity envelope for the canonical HYPERSYNTH worker boundary.

This is a data contract only. It deliberately performs no dispatch, authorization,
provider call, recovery transition, or commit on its own.
"""
from __future__ import annotations

from dataclasses import dataclass
import inspect
import re
from typing import ClassVar

from .contracts import AuthenticatedUserPrincipal, AgentResult, ActionSpec, TaskSpec, VerificationResult


@dataclass(frozen=True, slots=True)
class WorkerExecutionEnvelope:
    """Bound execution identity and immutable references for one worker step.

    Mutable runtime objects are represented by stable identifiers/digests rather
    than embedded references. `principal_id` identifies the trusted runtime
    execution principal, `agent_id` identifies the worker, and the optional
    `user_*` fields bind the distinct authenticated end-user session. These
    identities must never be coerced into one another. Registries must re-resolve
    and revalidate bindings at dispatch and result admission; this object is not
    an authority token and does not itself prove that referenced evidence is trusted.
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
    user_principal_id: str | None = None
    user_key_id: str | None = None
    user_key_version: int | None = None
    user_challenge_id: str | None = None
    user_session_client_id: str | None = None
    user_request_body_sha256: str | None = None
    user_audience: str | None = None
    user_method: str | None = None
    user_target: str | None = None
    user_issued_at: int | None = None
    user_expires_at: int | None = None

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
            if type(value) is not str or not value.strip():
                raise ValueError(f"{field_name}_required")
            try:
                encoded_length = len(value.encode("utf-8"))
            except UnicodeEncodeError:
                raise ValueError(f"{field_name}_invalid_unicode") from None
            if encoded_length > self.MAX_TEXT_BYTES:
                raise ValueError(f"{field_name}_too_long")

        for field_name in (
            "qualification_evidence_digest",
            "interaction_context_digest",
            "action_spec_digest",
        ):
            value = getattr(self, field_name)
            if re.fullmatch(r"[0-9a-f]{64}", value) is None:
                raise ValueError(f"{field_name}_invalid_digest")

        if type(self.recovery_epoch) is not int:
            raise ValueError("invalid_recovery_epoch")
        if self.recovery_epoch < 0:
            raise ValueError("invalid_recovery_epoch")
        if type(self.effect_class) is not str or self.effect_class not in self.VALID_EFFECT_CLASSES:
            raise ValueError("invalid_effect_class")

        user_fields = (
            self.user_principal_id, self.user_key_id, self.user_key_version,
            self.user_challenge_id, self.user_session_client_id,
            self.user_request_body_sha256, self.user_audience, self.user_method,
            self.user_target, self.user_issued_at, self.user_expires_at,
        )
        if any(value is not None for value in user_fields):
            if (
                type(self.user_principal_id) is not str or not self.user_principal_id.strip()
                or type(self.user_key_id) is not str or not self.user_key_id.strip()
                or type(self.user_key_version) is not int or self.user_key_version < 1
                or type(self.user_challenge_id) is not str or not self.user_challenge_id.strip()
                or type(self.user_session_client_id) is not str or not self.user_session_client_id.strip()
            ):
                raise ValueError("worker_user_principal_binding_invalid")
            if (
                type(self.user_request_body_sha256) is not str
                or re.fullmatch(r"[0-9a-f]{64}", self.user_request_body_sha256) is None
            ):
                raise ValueError("worker_user_principal_body_digest_invalid")
            if (
                type(self.user_audience) is not str or not self.user_audience.strip()
                or type(self.user_method) is not str or not self.user_method.isascii()
                or not self.user_method.isalpha() or self.user_method != self.user_method.upper()
                or type(self.user_target) is not str or not self.user_target.startswith("/")
                or self.user_target.startswith("//")
                or type(self.user_issued_at) is not int
                or type(self.user_expires_at) is not int
                or self.user_issued_at < 1 or self.user_expires_at <= self.user_issued_at
            ):
                raise ValueError("worker_user_principal_request_binding_invalid")
            for name in ("user_audience", "user_method", "user_target"):
                value = getattr(self, name)
                try:
                    size = len(value.encode("utf-8"))
                except UnicodeEncodeError:
                    raise ValueError("worker_user_principal_binding_invalid_unicode") from None
                if size > self.MAX_TEXT_BYTES:
                    raise ValueError("worker_user_principal_binding_too_long")
            for name in ("user_principal_id", "user_key_id", "user_challenge_id", "user_session_client_id"):
                value = getattr(self, name)
                try:
                    size = len(value.encode("utf-8"))
                except UnicodeEncodeError:
                    raise ValueError("worker_user_principal_binding_invalid_unicode") from None
                if size > self.MAX_TEXT_BYTES:
                    raise ValueError("worker_user_principal_binding_too_long")

        if self.effect_class != "pure":
            operation_id = self.provider_operation_id
            if type(operation_id) is not str or not operation_id.strip():
                raise ValueError("provider_operation_id_required_for_effect")
            try:
                encoded_length = len(operation_id.encode("utf-8"))
            except UnicodeEncodeError:
                raise ValueError("provider_operation_id_invalid_unicode") from None
            if encoded_length > self.MAX_TEXT_BYTES:
                raise ValueError("provider_operation_id_too_long")
        elif self.provider_operation_id is not None:
            if type(self.provider_operation_id) is not str or not self.provider_operation_id.strip():
                raise ValueError("invalid_provider_operation_id")
            try:
                encoded_length = len(self.provider_operation_id.encode("utf-8"))
            except UnicodeEncodeError:
                raise ValueError("provider_operation_id_invalid_unicode") from None
            if encoded_length > self.MAX_TEXT_BYTES:
                raise ValueError("provider_operation_id_too_long")

    def validate_runtime_bindings(
        self, task, action, *, principal_id, context_snapshot=None, capability_metadata=None,
        identity=None, identity_registry=None, recovery_epoch=None,
        specialist_route=None, qualification_snapshot=None, qualification_registry=None,
    ) -> None:
        """Revalidate supplied runtime evidence against this immutable envelope.

        Optional authorities are checked only when supplied. This method never
        manufactures missing qualification, identity, route, or provider proof.
        It does not replace ActionGate, supervisor admission, qualification
        registry checks, recovery fencing or provider reconciliation.
        """
        from .contracts import ActionSpec, TaskSpec
        from .evidence_digest import action_spec_digest, context_snapshot_digest
        from .identity import AgentIdentity, IdentityRegistry
        from .universal_intelligence import SpecialistRoute
        from .skill_qualification import SkillQualification, SkillQualificationRegistry

        if type(task) is not TaskSpec or not task.is_well_formed():
            raise ValueError("worker_task_invalid")
        if type(action) is not ActionSpec or not action.is_well_formed():
            raise ValueError("worker_action_invalid")
        if type(principal_id) is not str or not principal_id.strip():
            raise ValueError("worker_principal_binding_required")
        if principal_id != self.principal_id:
            raise ValueError("worker_principal_identity_mismatch")
        if context_snapshot is not None:
            if context_snapshot_digest(context_snapshot) != self.interaction_context_digest:
                raise ValueError("worker_context_digest_mismatch")
        if specialist_route is not None:
            if (
                type(specialist_route) is not SpecialistRoute
                or not specialist_route.is_well_formed()
                or specialist_route.route_id != self.uif_route_id
            ):
                raise ValueError("worker_uif_route_mismatch")
        if qualification_snapshot is not None or qualification_registry is not None:
            if (
                type(qualification_snapshot) is not SkillQualification
                or type(qualification_registry) is not SkillQualificationRegistry
                or type(qualification_snapshot.agent_id) is not str
                or type(qualification_snapshot.skill_name) is not str
                or type(qualification_snapshot.version) is not str
                or type(qualification_snapshot.status) is not str
                or type(qualification_snapshot.evidence_digest) is not str
                or type(qualification_snapshot.revision) is not int
                or qualification_snapshot.revision < 1
                or qualification_snapshot.agent_id != self.agent_id
                or qualification_snapshot.skill_name != self.required_skill
                or qualification_snapshot.version != self.skill_version
                or str(qualification_snapshot.revision) != self.qualification_revision
                or qualification_snapshot.evidence_digest != self.qualification_evidence_digest
                or qualification_snapshot.status not in {"approved", "monitored"}
            ):
                raise ValueError("worker_qualification_snapshot_mismatch")
            try:
                current_qualification = qualification_registry.get(
                    self.agent_id, self.required_skill, self.skill_version,
                )
            except Exception as exc:
                raise ValueError("worker_qualification_registry_unavailable") from exc
            if type(current_qualification) is not SkillQualification:
                raise ValueError("worker_qualification_registry_unavailable")
            if current_qualification != qualification_snapshot:
                raise ValueError("worker_qualification_changed")
        if capability_metadata is not None:
            from .tools import CapabilityMetadata

            if (
                type(capability_metadata) is not CapabilityMetadata
                or type(capability_metadata.name) is not str
                or type(capability_metadata.version) is not str
                or type(capability_metadata.effect_class) is not str
                or type(capability_metadata.risk_class) is not str
                or capability_metadata.name != self.capability_id
                or capability_metadata.version != self.capability_version
                or capability_metadata.effect_class != self.effect_class
                or capability_metadata.risk_class != action.risk_class
            ):
                raise ValueError("worker_capability_metadata_mismatch")
        if identity is not None or identity_registry is not None:
            if (
                type(identity) is not AgentIdentity
                or identity.agent_id != self.agent_id
                or type(identity_registry) is not IdentityRegistry
                or identity_registry.is_trusted(identity) is not True
            ):
                raise ValueError("worker_identity_not_trusted")
        if recovery_epoch is not None:
            if isinstance(recovery_epoch, bool) or type(recovery_epoch) is not int:
                raise ValueError("worker_recovery_epoch_invalid")
            if recovery_epoch != self.recovery_epoch:
                raise ValueError("worker_recovery_epoch_mismatch")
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
        if action_spec_digest(action) != self.action_spec_digest:
            raise ValueError("worker_action_digest_mismatch")
        from .tools import provider_operation_id
        if self.effect_class == "pure":
            if self.provider_operation_id is not None:
                raise ValueError("worker_provider_operation_identity_unexpected")
        elif self.provider_operation_id != provider_operation_id(
            self.execution_id, action.action_id,
        ):
            raise ValueError("worker_provider_operation_identity_mismatch")



    def validate_complete_runtime_bindings(
        self, task, action, *, principal_id, parent_task=None,
        context_snapshot=None, capability_metadata=None, identity=None,
        identity_registry=None, recovery_epoch=None, specialist_route=None,
        qualification_snapshot=None, qualification_registry=None,
        user_principal_binding=None,
    ) -> None:
        """Require every runtime authority/evidence binding before canonical dispatch.

        This is stricter than validate_runtime_bindings(), which remains useful
        for isolated component tests. A complete worker boundary must never
        silently omit context, capability, identity, recovery, UIF, or
        qualification evidence.
        """
        from .context import ContextSnapshot
        from .identity import AgentIdentity, IdentityRegistry
        from .skill_qualification import SkillQualification, SkillQualificationRegistry
        from .tools import CapabilityMetadata
        from .universal_intelligence import SpecialistRoute

        required = (
            (type(context_snapshot) is ContextSnapshot, "worker_context_binding_required"),
            (type(capability_metadata) is CapabilityMetadata, "worker_capability_binding_required"),
            (type(identity) is AgentIdentity, "worker_identity_binding_required"),
            (type(identity_registry) is IdentityRegistry, "worker_identity_registry_required"),
            (type(recovery_epoch) is int, "worker_recovery_epoch_required"),
            (type(specialist_route) is SpecialistRoute, "worker_uif_route_required"),
            (type(qualification_snapshot) is SkillQualification, "worker_qualification_snapshot_required"),
            (type(qualification_registry) is SkillQualificationRegistry, "worker_qualification_registry_required"),
        )
        for present, reason in required:
            if not present:
                raise ValueError(reason)

        if (
            type(parent_task) is not TaskSpec
            or not parent_task.is_well_formed()
            or parent_task.task_id != self.task_id
            or parent_task.execution_id != self.execution_id
        ):
            raise ValueError("worker_parent_task_binding_mismatch")

        has_user_binding = self.user_principal_id is not None
        if has_user_binding:
            if (
                type(user_principal_binding) is not AuthenticatedUserPrincipal
                or not user_principal_binding.is_well_formed()
                or user_principal_binding.is_gateway_verified() is not True
                or user_principal_binding.principal_id != self.user_principal_id
                or user_principal_binding.key_id != self.user_key_id
                or user_principal_binding.key_version != self.user_key_version
                or user_principal_binding.challenge_id != self.user_challenge_id
                or user_principal_binding.session_client_id != self.user_session_client_id
                or user_principal_binding.body_sha256 != self.user_request_body_sha256
                or user_principal_binding.audience != self.user_audience
                or user_principal_binding.method != self.user_method
                or user_principal_binding.target != self.user_target
                or user_principal_binding.issued_at != self.user_issued_at
                or user_principal_binding.expires_at != self.user_expires_at
            ):
                raise ValueError("worker_user_principal_binding_mismatch")
        elif user_principal_binding is not None:
            raise ValueError("worker_user_principal_binding_unexpected")

        self.validate_runtime_bindings(
            task, action, principal_id=principal_id,
            context_snapshot=context_snapshot,
            capability_metadata=capability_metadata,
            identity=identity, identity_registry=identity_registry,
            recovery_epoch=recovery_epoch,
            specialist_route=specialist_route,
            qualification_snapshot=qualification_snapshot,
            qualification_registry=qualification_registry,
        )


@dataclass(frozen=True, slots=True)
class WorkerStepExecution:
    result: AgentResult | None
    verification: VerificationResult


class CanonicalWorkerAdapter:
    """Single-step adapter preserving HYPERSYNTH's existing guarded execution paths.

    It centralizes dispatch mechanics only. Qualification, identity, ActionGate,
    recovery, provider reconciliation and result admission remain enforced by
    their existing authorities at their existing boundaries.
    """

    def __init__(self, action_gate, *, tool_executor=None, recovery=None, identity_registry=None):
        from .identity import IdentityRegistry

        if identity_registry is not None and type(identity_registry) is not IdentityRegistry:
            raise ValueError("invalid_worker_identity_registry")
        if tool_executor is not None and getattr(tool_executor, "action_gate", None) is not action_gate:
            raise ValueError("worker_tool_action_gate_mismatch")
        self.action_gate = action_gate
        self.tool_executor = tool_executor
        self.recovery = recovery
        self.identity_registry = identity_registry

    def _run_recovery_guarded(
        self, operation, *, expected_epoch=None, require_serialized=False,
    ):
        """Select only a recovery fence the supplied authority actually supports.

        Strict envelope execution and durable recovery retain run_if_normal.
        Bounded in-process admission is used only for the concrete in-memory
        RecoveryController; test doubles and foreign adapters keep their
        established serialized contract.
        """
        if self.recovery is None:
            return operation()
        from .recovery import RecoveryController
        if (
            not require_serialized
            and type(self.recovery) is RecoveryController
            and not self.recovery.durable
        ):
            return self.recovery.run_concurrent_if_normal(
                operation, expected_epoch=expected_epoch,
            )
        return self.recovery.run_if_normal(
            operation, expected_epoch=expected_epoch,
        )

    def execute(
        self, agent, task: TaskSpec, action: ActionSpec, *,
        calls_used: int, execution_id: str, recovery_epoch=None,
        interaction_context=None, session_client_id: str | None = None,
        authenticated_principal=None, authorization_grant=None,
        execution_envelope=None, envelope_bindings=None,
    ) -> WorkerStepExecution:
        if type(task) is not TaskSpec or not task.is_well_formed():
            return WorkerStepExecution(None, VerificationResult(False, "execution", "worker_task_invalid"))
        if type(action) is not ActionSpec or not action.is_well_formed():
            return WorkerStepExecution(None, VerificationResult(False, "execution", "worker_action_invalid"))
        if type(execution_id) is not str or not execution_id.strip():
            return WorkerStepExecution(None, VerificationResult(False, "execution", "worker_execution_identity_required"))
        if task.execution_id != execution_id or action.execution_id != execution_id:
            return WorkerStepExecution(None, VerificationResult(False, "execution", "worker_execution_identity_mismatch"))
        agent_id = getattr(agent, "agent_id", None)
        if type(agent_id) is not str or not agent_id.strip():
            return WorkerStepExecution(None, VerificationResult(False, "execution", "worker_agent_identity_required"))
        try:
            agent_identity = getattr(agent, "identity", None)
        except Exception:
            return WorkerStepExecution(None, VerificationResult(False, "identity", "worker_agent_identity_unavailable"))
        from .identity import AgentIdentity
        if authenticated_principal is not None and (
            type(authenticated_principal) is not AgentIdentity
            or not authenticated_principal.is_well_formed()
        ):
            return WorkerStepExecution(
                None,
                VerificationResult(False, "identity", "worker_authenticated_principal_invalid"),
            )
        if self.identity_registry is not None:

            if (
                type(agent_identity) is not AgentIdentity
                or agent_identity.agent_id != agent_id
                or self.identity_registry.is_trusted(agent_identity) is not True
            ):
                return WorkerStepExecution(None, VerificationResult(False, "identity", "worker_agent_identity_not_trusted"))
        # Strict envelope mode is opt-in for callers that can supply every
        # runtime authority. Incomplete evidence is rejected before dispatch.
        if execution_envelope is not None or envelope_bindings is not None:
            if type(execution_envelope) is not WorkerExecutionEnvelope or type(envelope_bindings) is not dict:
                return WorkerStepExecution(None, VerificationResult(False, "execution", "worker_envelope_binding_required"))
            principal_id = envelope_bindings.get("principal_id")
            principal_registry = envelope_bindings.get("principal_registry")
            if (
                authenticated_principal is None
                or type(authenticated_principal) is not AgentIdentity
                or not authenticated_principal.is_well_formed()
                or principal_id != authenticated_principal.agent_id
            ):
                return WorkerStepExecution(None, VerificationResult(False, "identity", "worker_authenticated_principal_binding_mismatch"))
            from .identity import IdentityRegistry
            if (
                type(principal_registry) is not IdentityRegistry
                or principal_registry.is_trusted(authenticated_principal) is not True
            ):
                return WorkerStepExecution(None, VerificationResult(False, "identity", "worker_authenticated_principal_not_trusted"))
            # A caller-supplied epoch is only a claim. Strict mode requires the
            # live recovery authority that can fence dispatch and state changes.
            from .recovery import RecoveryController
            if type(self.recovery) is not RecoveryController:
                return WorkerStepExecution(None, VerificationResult(False, "recovery", "worker_recovery_authority_required"))
            try:
                self.recovery.require_normal(expected_epoch=execution_envelope.recovery_epoch)
            except Exception:
                return WorkerStepExecution(None, VerificationResult(False, "recovery", "worker_recovery_authority_unavailable"))
            def validate_envelope_bindings():
                current_bindings = dict(envelope_bindings)
                current_principal_registry = current_bindings.get("principal_registry")
                if (
                    type(current_principal_registry) is not IdentityRegistry
                    or current_principal_registry.is_trusted(authenticated_principal) is not True
                ):
                    raise ValueError("worker_authenticated_principal_revoked")
                if self.recovery is not None:
                    current_epoch = self.recovery.epoch
                    if current_epoch != execution_envelope.recovery_epoch:
                        raise ValueError("worker_recovery_epoch_mismatch")
                    current_bindings["recovery_epoch"] = current_epoch
                execution_envelope.validate_complete_runtime_bindings(
                    task, action, principal_id=principal_id,
                    parent_task=current_bindings.get("parent_task"),
                    context_snapshot=current_bindings.get("context_snapshot"),
                    capability_metadata=current_bindings.get("capability_metadata"),
                    identity=agent_identity, identity_registry=self.identity_registry,
                    recovery_epoch=current_bindings.get("recovery_epoch"),
                    specialist_route=current_bindings.get("specialist_route"),
                    qualification_snapshot=current_bindings.get("qualification_snapshot"),
                    qualification_registry=current_bindings.get("qualification_registry"),
                    user_principal_binding=current_bindings.get("user_principal_binding"),
                )
            try:
                validate_envelope_bindings()
            except Exception as exc:
                reason = str(exc).strip() or "worker_envelope_validation_failed"
                return WorkerStepExecution(None, VerificationResult(False, "execution", reason))

        # In strict envelope mode, the immutable envelope is the source of truth
        # for the recovery fence; a caller-supplied epoch must never weaken it.
        expected_recovery_epoch = (
            execution_envelope.recovery_epoch
            if execution_envelope is not None else recovery_epoch
        )

        constraints = task.constraints
        browser_origin = (
            type(constraints) is dict
            and constraints.get("_noryx7_origin") == "noryx-browser"
        )
        if session_client_id is not None and (
            type(session_client_id) is not str
            or not session_client_id.strip()
        ):
            return WorkerStepExecution(None, VerificationResult(False, "identity", "session_client_id_invalid"))
        if browser_origin and (
            session_client_id is None
            or session_client_id != constraints.get("_noryx7_client_id")
        ):
            return WorkerStepExecution(None, VerificationResult(False, "identity", "session_client_binding_mismatch"))

        principal_kwargs = (
            {"principal": authenticated_principal}
            if authenticated_principal is not None else {}
        )
        try:
            capability = (
                self.tool_executor is not None
                and self.tool_executor.capabilities.resolve(action.action_type) is not None
            )
            if capability:
                tool_authorization = (
                    {"grant": authorization_grant}
                    if authorization_grant is not None else {}
                )
                operation = lambda: self.tool_executor.execute(
                    action, calls_used=calls_used, execution_id=execution_id,
                    principal=authenticated_principal, **tool_authorization,
                )
                capability_output, capability_check = self._run_recovery_guarded(
                    operation, expected_epoch=expected_recovery_epoch,
                    require_serialized=execution_envelope is not None,
                )
                if type(capability_check) is not VerificationResult or not capability_check.is_well_formed() or not capability_check.valid:
                    check = capability_check if type(capability_check) is VerificationResult and capability_check.is_well_formed() else VerificationResult(False, "execution", "invalid_capability_verification")
                    return WorkerStepExecution(None, check)
                result = AgentResult(
                    agent_id, task.task_id, "completed", capability_output,
                    VerificationResult(True, "agent_result", "capability_result_verified"),
                    execution_id,
                )
                result_check = self._verify_result_identity(
                    result, agent_id=agent_id, task_id=task.task_id,
                    execution_id=execution_id,
                )
                if not result_check.valid:
                    return WorkerStepExecution(None, result_check)
                if not self._identity_is_current(agent_id, agent_identity):
                    return WorkerStepExecution(None, VerificationResult(False, "identity", "worker_agent_identity_revoked"))
                if execution_envelope is not None:
                    validate_envelope_bindings()
                return WorkerStepExecution(result, VerificationResult(True, "execution", "worker_step_executed"))

            run_parameters = inspect.signature(agent.run).parameters
            accepts_context = (
                "interaction_context" in run_parameters
                or any(parameter.kind is inspect.Parameter.VAR_KEYWORD for parameter in run_parameters.values())
            )
            action_authorization = (
                {"grant": authorization_grant}
                if authorization_grant is not None else {}
            )
            if interaction_context is not None and accepts_context:
                operation = lambda: self.action_gate.authorize_and_execute(
                    action,
                    lambda: agent.run(task, interaction_context=interaction_context),
                    calls_used=calls_used, execution_id=execution_id,
                    **principal_kwargs, **action_authorization,
                )
            else:
                operation = lambda: self.action_gate.authorize_and_execute(
                    action, lambda: agent.run(task),
                    calls_used=calls_used, execution_id=execution_id,
                    **principal_kwargs, **action_authorization,
                )
            decision, result = self._run_recovery_guarded(
                operation, expected_epoch=expected_recovery_epoch,
                require_serialized=execution_envelope is not None,
            )
            decision_allowed = getattr(decision, "allowed", None)
            check = getattr(decision, "verification", None)
            if (
                type(decision_allowed) is not bool
                or type(check) is not VerificationResult
                or not check.is_well_formed()
                or check.valid is not decision_allowed
            ):
                return WorkerStepExecution(
                    None, VerificationResult(False, "execution", "invalid_action_gate_decision"),
                )
            if not decision_allowed:
                if check.reason == "execution_failure":
                    check = VerificationResult(False, "execution", "execution_failure")
                return WorkerStepExecution(None, check)

            # Authorization is not result admission. Reject malformed or
            # misattributed worker output before the caller can aggregate it.
            result_check = self._verify_result_identity(
                result, agent_id=agent_id, task_id=task.task_id,
                execution_id=execution_id,
            )
            if not result_check.valid:
                return WorkerStepExecution(None, result_check)
            if not self._identity_is_current(agent_id, agent_identity):
                return WorkerStepExecution(None, VerificationResult(False, "identity", "worker_agent_identity_revoked"))
            if execution_envelope is not None:
                validate_envelope_bindings()
            return WorkerStepExecution(result, VerificationResult(True, "execution", "worker_step_executed"))

        except PermissionError as exc:
            reason = str(exc).strip() or "recovery_or_authorization_denied"
            return WorkerStepExecution(None, VerificationResult(False, "execution", reason))
        except ValueError as exc:
            reason = str(exc).strip() or "worker_envelope_validation_failed"
            return WorkerStepExecution(None, VerificationResult(False, "execution", reason))
        except Exception:
            return WorkerStepExecution(None, VerificationResult(False, "execution", "agent_execution_failure"))

    def _identity_is_current(self, agent_id, identity) -> bool:
        if self.identity_registry is None:
            return True
        from .identity import AgentIdentity

        return (
            type(identity) is AgentIdentity
            and identity.agent_id == agent_id
            and self.identity_registry.is_trusted(identity) is True
        )

    @staticmethod
    def _verify_result_identity(result, *, agent_id: str, task_id: str, execution_id: str) -> VerificationResult:
        """Validate worker output identity and its own verification claim."""
        if not isinstance(result, AgentResult) or not result.is_well_formed():
            return VerificationResult(False, "execution", "worker_result_malformed")
        if result.verification is None or not isinstance(result.verification, VerificationResult):
            return VerificationResult(False, "execution", "worker_result_verification_invalid")
        if result.output is None:
            return VerificationResult(False, "execution", "worker_result_malformed")
        if result.agent_id != agent_id:
            return VerificationResult(False, "execution", "worker_result_agent_mismatch")
        if result.task_id != task_id:
            return VerificationResult(False, "execution", "worker_result_task_mismatch")
        if result.execution_id != execution_id:
            return VerificationResult(False, "execution", "worker_result_execution_mismatch")
        if result.status != "completed":
            return VerificationResult(False, "execution", "worker_result_not_completed")
        if (
            not isinstance(result.verification, VerificationResult)
            or not result.verification.is_well_formed()
            or not result.verification.valid
            or result.verification.stage != "agent_result"
        ):
            return VerificationResult(False, "execution", "worker_result_verification_invalid")
        return VerificationResult(True, "execution", "worker_result_identity_verified")
