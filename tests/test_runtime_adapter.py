from dataclasses import dataclass

import pytest

from gateway.runtime_adapter import RuntimeAdapter


@dataclass
class Verification:
    valid: bool = True
    stage: str = "runtime_result"
    reason: str = "output_present"

    def is_well_formed(self):
        return isinstance(self.valid, bool) and isinstance(self.stage, str) and bool(self.stage)


class FakeRuntime:
    def __init__(self, transform=None):
        self.transform = transform
        self.last_task = None
        self.last_authenticated_principal_id = None

    def heartbeat_agents(self):
        return ()

    def run_hypersynth(self, task, *, authenticated_principal_id=None):
        self.last_task = task
        self.last_authenticated_principal_id = authenticated_principal_id
        result = {
            "status": "completed",
            "task_id": task.task_id,
            "execution_id": task.execution_id,
            "result": "verified response",
            "verification": Verification(),
        }
        return self.transform(result) if self.transform else result


def test_browser_adapter_binds_result_to_task_and_execution():
    runtime = FakeRuntime()
    adapter = RuntimeAdapter(runtime)
    result = adapter.execute(client_id="client-1", text="hello", execution_id="exec-1")
    assert result["status"] == "completed"
    assert result["task_id"] == runtime.last_task.task_id
    assert result["execution_id"] == "exec-1"
    assert result["verification"]["stage"] == "runtime_result"
    assert runtime.last_authenticated_principal_id == "client-1"
    assert runtime.last_task.constraints["_noryx7_client_id"] == "client-1"


@pytest.mark.parametrize(
    ("transform", "reason"),
    [
        (lambda r: {**r, "task_id": "forged-task"}, "runtime_task_identity_mismatch"),
        (lambda r: {**r, "execution_id": "forged-execution"}, "runtime_execution_identity_mismatch"),
        (lambda r: {**r, "verification": Verification(stage="agent_result")}, "runtime_result_unverified"),
        (lambda r: {**r, "verification": Verification(valid=False)}, "runtime_result_unverified"),
        (lambda r: {**r, "verification": Verification(valid="yes")}, "runtime_result_unverified"),
    ],
)
def test_browser_adapter_rejects_identity_or_verification_mismatch(transform, reason):
    adapter = RuntimeAdapter(FakeRuntime(transform))
    with pytest.raises(PermissionError, match=reason):
        adapter.execute(client_id="client-1", text="hello", execution_id="exec-2")


@pytest.mark.parametrize("execution_id", ["", " ", "x" * 257, 42])
def test_browser_adapter_rejects_invalid_execution_id(execution_id):
    adapter = RuntimeAdapter(FakeRuntime())
    with pytest.raises(ValueError, match="invalid_execution_id"):
        adapter.execute(client_id="client-1", text="hello", execution_id=execution_id)
