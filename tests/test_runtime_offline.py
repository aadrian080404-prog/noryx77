import hashlib
import json

from core.contracts import TaskSpec
from core.crypto import AuthenticatedCipher, InMemoryKeyProvider
from core.offline import OfflineSnapshot
from core.runtime import NORYXRuntime


def _snapshot(principal: str, issued_at: int = 100) -> OfflineSnapshot:
    body = {
        "snapshot_id": "snap-1",
        "principal_id": principal,
        "issued_at": issued_at,
        "policy_version": "policy-1",
        "artifact_version": "artifact-1",
        "capabilities": ("compute_local",),
        "state_version": "0",
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    return OfflineSnapshot(**body, integrity_digest=hashlib.sha256(canonical).hexdigest())


def _runtime(queue_path: str | None = None) -> NORYXRuntime:
    runtime = NORYXRuntime()
    provider = InMemoryKeyProvider({"offline-1": b"K" * 32})
    runtime.configure_offline(
        cipher=AuthenticatedCipher(provider),
        key_id="offline-1",
        snapshot_authenticator=lambda snapshot: snapshot.snapshot_id == "snap-1",
        clock=lambda: 100,
        queue_path=queue_path,
    )
    return runtime


def test_runtime_offline_uses_shared_policy_verification_recovery_and_state():
    runtime = _runtime()
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")

    result = runtime.run_offline(task, capability="compute_local", local_executor=lambda task: "local-result")

    assert result["status"] == "completed"
    assert result["state_commit"].verification_stage == "runtime_result"
    assert result["state_commit"].state.status == "committed"
    assert result["state_commit"].state.confidence == 0.0
    assert result["state_commit"].state.verification_results == [
        {"stage": "runtime_result", "valid": True, "reason": "output_present"}
    ]
    assert result["sync_envelope"].ciphertext != b""
    assert runtime.offline is not None
    assert runtime.offline.state.value == "sync_pending"


def test_runtime_offline_rejects_unconfigured_execution():
    runtime = NORYXRuntime()
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")

    result = runtime.run_offline(task, capability="compute_local", local_executor=lambda task: "ok")

    assert result["status"] == "rejected"
    assert result["reason"] == "offline_not_configured"


def test_runtime_offline_does_not_commit_unverified_result():
    runtime = _runtime()
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")

    result = runtime.run_offline(task, capability="compute_local", local_executor=lambda task: object())

    assert result["status"] == "rejected"
    assert len(runtime.state) == 0
    assert len(runtime.offline.queue) == 0



def test_runtime_offline_durable_queue_survives_runtime_restart(tmp_path):
    queue_path = str(tmp_path / "offline-outbox.sqlite3")
    runtime = _runtime(queue_path)
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    task = TaskSpec("task-1", "local-analysis", "analyze", {"x": 1}, execution_id="exec-1")

    result = runtime.run_offline(task, capability="compute_local", local_executor=lambda task: "local-result")
    assert result["status"] == "completed"
    assert len(runtime.offline.queue.snapshot()) == 1
    runtime.close()

    reopened = _runtime(queue_path)
    pending = reopened.offline.queue.snapshot()
    assert len(pending) == 1
    assert pending[0].execution.execution_id == "exec-1"
    assert reopened.offline.queue.decrypt("exec-1") != b""
    reopened.close()



def test_runtime_reconciles_prepared_queue_records_against_state_store(tmp_path):
    queue_path = str(tmp_path / "offline-reconcile.sqlite3")
    runtime = _runtime(queue_path)
    runtime.install_offline_snapshot(_snapshot("exec-1"))
    from core.offline import OfflineExecution

    payload = b"prepared"
    execution = OfflineExecution(
        "exec-1", "exec-1", "local-analysis", "compute_local",
        hashlib.sha256(payload).hexdigest(), "0",
    )
    runtime.offline.queue.enqueue(execution, payload)

    result = runtime.reconcile_offline_queue()
    assert result == {"promoted": 0, "discarded": 1}
    assert len(runtime.offline.queue) == 0
    runtime.close()
