from __future__ import annotations

from uuid import uuid4
import math
import time

from core.contracts import AuthenticatedUserPrincipal, TaskSpec, VerificationResult
from core.operational_runtime import OperationalNORYXRuntime


def _utf8_length(value: str, error_code: str) -> int:
    try:
        return len(value.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError(error_code) from None


class RuntimeAdapter:
    """Translate a session-bound browser request; client_id is a label, not a principal."""

    def __init__(self, runtime: OperationalNORYXRuntime | None = None, *, wall_clock=None):
        self.runtime = runtime if runtime is not None else OperationalNORYXRuntime()
        self.wall_clock = wall_clock if wall_clock is not None else time.time

    @property
    def protected_profile_enabled(self) -> bool:
        """Report whether the concrete runtime requires complete worker envelopes."""
        explicit = getattr(self.runtime, "protected_profile_enabled", None)
        if type(explicit) is bool:
            return explicit
        hypersynth = getattr(self.runtime, "hypersynth", None)
        kernel = getattr(hypersynth, "kernel", None)
        return getattr(kernel, "require_worker_envelope", False) is True

    def execute(
        self,
        *,
        client_id: str,
        text: str,
        execution_id: str | None = None,
        user_principal: AuthenticatedUserPrincipal | None = None,
    ) -> dict:
        if type(client_id) is not str or not client_id.strip():
            raise PermissionError("client_identity_required")
        if _utf8_length(client_id, "client_identity_invalid_unicode") > 256:
            raise PermissionError("client_identity_invalid")
        if user_principal is not None and (
            type(user_principal) is not AuthenticatedUserPrincipal
            or not user_principal.is_well_formed()
            or user_principal.session_client_id != client_id
        ):
            raise PermissionError("authenticated_user_principal_binding_invalid")
        if user_principal is not None and user_principal.is_gateway_verified() is not True:
            raise PermissionError("authenticated_user_principal_unverified")
        if user_principal is not None:
            now = self.wall_clock()
            if (
                isinstance(now, bool)
                or not isinstance(now, (int, float))
                or not math.isfinite(float(now))
                or now < user_principal.issued_at
                or now >= user_principal.expires_at
            ):
                raise PermissionError("authenticated_user_principal_expired")
        if type(text) is not str or not text.strip():
            raise ValueError("browser_input_required")
        input_size = _utf8_length(text, "browser_input_invalid_unicode")
        if input_size > 8192:
            raise ValueError("browser_input_too_large")

        if execution_id is None:
            execution_id = uuid4().hex
        if type(execution_id) is not str or not execution_id.strip():
            raise ValueError("invalid_execution_id")
        if _utf8_length(execution_id, "invalid_execution_id") > 256:
            raise ValueError("invalid_execution_id")
        task = TaskSpec(
            task_id="browser:" + execution_id,
            task_type="browser_request",
            objective=text.strip(),
            input=text,
            constraints={
                "_noryx7_origin": "noryx-browser",
                "_noryx7_client_id": client_id,
            },
            verification_requirements=("runtime_result",),
            risk_class="normal",
            execution_id=execution_id,
        )

        self.runtime.heartbeat_agents()
        runtime_kwargs = {"session_client_id": client_id}
        if user_principal is not None:
            runtime_kwargs["authenticated_user_principal"] = user_principal
        result = self.runtime.run_hypersynth(task, **runtime_kwargs)
        if type(result) is not dict:
            raise RuntimeError("runtime_result_malformed")
        status = result.get("status")
        if type(status) is not str or status not in {"completed", "completed_uncommitted"}:
            reason = result.get("reason")
            verification = result.get("verification")
            if type(verification) is VerificationResult and VerificationResult.is_well_formed(verification):
                reason = verification.reason or reason
            if type(reason) is not str or not reason:
                reason = "runtime_rejected"
            raise PermissionError(reason)
        if status == "completed_uncommitted" and (
            result.get("state_commit") is not None
            or result.get("memory_persisted") is not False
        ):
            raise PermissionError("runtime_uncommitted_state_claim_mismatch")

        if type(result.get("task_id")) is not str or result["task_id"] != task.task_id:
            raise PermissionError("runtime_task_identity_mismatch")
        if type(result.get("execution_id")) is not str or result["execution_id"] != execution_id:
            raise PermissionError("runtime_execution_identity_mismatch")

        answer = result.get("result")
        if type(answer) is not str or not answer.strip():
            raise RuntimeError("runtime_answer_invalid")
        verification = result.get("verification")
        if (
            type(verification) is not VerificationResult
            or not VerificationResult.is_well_formed(verification)
            or verification.valid is not True
            or verification.stage != "runtime_result"
        ):
            raise PermissionError("runtime_result_unverified")

        return {
            "status": status,
            "task_id": result.get("task_id"),
            "execution_id": result.get("execution_id"),
            "result": answer,
            "commit_state": (
                "not_committed" if status == "completed_uncommitted"
                else ("committed" if result.get("state_commit") is not None else "not_reported")
            ),
            "verification": {
                "stage": verification.stage,
                "valid": verification.valid,
                "reason": verification.reason,
            },
        }
