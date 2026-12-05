from __future__ import annotations

from uuid import uuid4

from core.contracts import TaskSpec
from core.operational_runtime import OperationalNORYXRuntime


class RuntimeAdapter:
    """Translate an authenticated browser request into the canonical operational runtime."""

    def __init__(self, runtime: OperationalNORYXRuntime | None = None):
        self.runtime = runtime or OperationalNORYXRuntime()

    def execute(
        self,
        *,
        client_id: str,
        text: str,
        execution_id: str | None = None,
    ) -> dict:
        if not isinstance(client_id, str) or not client_id.strip():
            raise PermissionError("client_identity_required")
        if not isinstance(text, str) or not text.strip():
            raise ValueError("browser_input_required")
        if len(text.encode("utf-8")) > 8192:
            raise ValueError("browser_input_too_large")

        if execution_id is None:
            execution_id = uuid4().hex
        if (
            not isinstance(execution_id, str)
            or not execution_id.strip()
            or len(execution_id.encode("utf-8")) > 256
        ):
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
        result = self.runtime.run_hypersynth(
            task,
            authenticated_principal_id=client_id,
        )
        if not isinstance(result, dict):
            raise RuntimeError("runtime_result_malformed")
        if result.get("status") != "completed":
            verification = result.get("verification")
            reason = getattr(verification, "reason", None) or result.get("reason") or "runtime_rejected"
            raise PermissionError(str(reason))

        if result.get("task_id") != task.task_id:
            raise PermissionError("runtime_task_identity_mismatch")
        if result.get("execution_id") != execution_id:
            raise PermissionError("runtime_execution_identity_mismatch")

        answer = result.get("result")
        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("runtime_answer_invalid")
        verification = result.get("verification")
        if (
            verification is None
            or not callable(getattr(verification, "is_well_formed", None))
            or not verification.is_well_formed()
            or getattr(verification, "valid", None) is not True
            or getattr(verification, "stage", None) != "runtime_result"
        ):
            raise PermissionError("runtime_result_unverified")

        return {
            "status": "completed",
            "task_id": result.get("task_id"),
            "execution_id": result.get("execution_id"),
            "result": answer,
            "verification": {
                "stage": getattr(verification, "stage", ""),
                "valid": bool(getattr(verification, "valid", False)),
                "reason": getattr(verification, "reason", ""),
            },
        }
