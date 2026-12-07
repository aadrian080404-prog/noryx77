from core.contracts import TaskSpec, VerificationResult
from core.hypersynth_runtime import HypersynthRuntime
from core.identity import AgentIdentityAuthority


def test_runtime_forwards_verified_authenticated_principal_to_kernel():
    runtime = HypersynthRuntime()
    principal, _ = AgentIdentityAuthority.generate("caller-1")
    seen = {}

    def kernel_run(task, **kwargs):
        seen.update(kwargs)
        return {
            "status": "rejected",
            "verification": VerificationResult(False, "test", "stop_after_binding"),
        }

    runtime.kernel.run = kernel_run
    task = TaskSpec(
        "task-1", "compute", "inspect input", {"value": 1},
        execution_id="execution-1",
    )
    result = runtime.run(task, authenticated_principal=principal)

    assert result["status"] == "rejected"
    assert seen["authenticated_principal"] is principal
    assert "session_client_id" in seen


def test_runtime_rejects_malformed_authenticated_principal_before_kernel():
    runtime = HypersynthRuntime()
    calls = []

    def kernel_run(task, **kwargs):
        calls.append(task.task_id)
        return {"status": "rejected"}

    runtime.kernel.run = kernel_run
    task = TaskSpec(
        "task-2", "compute", "inspect input", {"value": 1},
        execution_id="execution-2",
    )
    result = runtime.run(task, authenticated_principal="caller-2")

    assert result["status"] == "rejected"
    assert result["phase"] == "identity"
    assert result["verification"].reason == "authenticated_principal_invalid"
    assert calls == []
