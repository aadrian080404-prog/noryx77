from dataclasses import dataclass, replace

import pytest

from core.contracts import AuthenticatedUserPrincipal, VerificationResult
from gateway.runtime_adapter import RuntimeAdapter


class FakeRuntime:
    def __init__(self, transform=None):
        self.transform = transform
        self.last_task = None
        self.last_session_client_id = None
        self.last_user_principal = None

    def heartbeat_agents(self):
        return ()

    def run_hypersynth(self, task, *, session_client_id=None, authenticated_user_principal=None):
        self.last_task = task
        self.last_session_client_id = session_client_id
        self.last_user_principal = authenticated_user_principal
        result = {
            "status": "completed",
            "task_id": task.task_id,
            "execution_id": task.execution_id,
            "result": "verified response",
            "verification": VerificationResult(True, "runtime_result", "output_present"),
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
    assert runtime.last_session_client_id == "client-1"
    assert runtime.last_task.constraints["_noryx7_client_id"] == "client-1"


@pytest.mark.parametrize(
    ("transform", "reason"),
    [
        (lambda r: {**r, "task_id": "forged-task"}, "runtime_task_identity_mismatch"),
        (lambda r: {**r, "execution_id": "forged-execution"}, "runtime_execution_identity_mismatch"),
        (lambda r: {**r, "verification": VerificationResult(True, "agent_result", "wrong_stage")}, "runtime_result_unverified"),
        (lambda r: {**r, "verification": VerificationResult(False, "runtime_result", "invalid")}, "runtime_result_unverified"),
        (lambda r: {**r, "verification": VerificationResult("yes", "runtime_result", "invalid")}, "runtime_result_unverified"),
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



def test_browser_adapter_rejects_derived_verification_result():
    class ForgedVerification(VerificationResult):
        def is_well_formed(self):
            return True

    adapter = RuntimeAdapter(FakeRuntime(
        lambda result: {
            **result,
            "verification": ForgedVerification(True, "runtime_result", "forged"),
        }
    ))
    with pytest.raises(PermissionError, match="runtime_result_unverified"):
        adapter.execute(client_id="client-1", text="hello", execution_id="exec-3")


def test_browser_adapter_rejects_derived_result_mapping():
    class ForgedDict(dict):
        pass

    adapter = RuntimeAdapter(FakeRuntime(lambda result: ForgedDict(result)))
    with pytest.raises(RuntimeError, match="runtime_result_malformed"):
        adapter.execute(client_id="client-1", text="hello", execution_id="exec-4")


@pytest.mark.parametrize("value", [True, 1, "client-1"])
def test_browser_adapter_rejects_noncanonical_client_id(value):
    class DerivedString(str):
        pass

    adapter = RuntimeAdapter(FakeRuntime())
    with pytest.raises(PermissionError, match="client_identity_required"):
        adapter.execute(client_id=DerivedString("client-1"), text="hello", execution_id="exec-5")


def test_browser_adapter_rejects_invalid_unicode_input():
    adapter = RuntimeAdapter(FakeRuntime())
    with pytest.raises(ValueError, match="browser_input_invalid_unicode"):
        adapter.execute(client_id="client-1", text="\ud800", execution_id="exec-6")


@pytest.mark.parametrize(
    ("client_id", "text", "execution_id", "reason"),
    [
        ("\ud800", "hello", "exec-7", "client_identity_invalid_unicode"),
        ("client-1", "hello", "\ud800", "invalid_execution_id"),
    ],
)
def test_browser_adapter_rejects_malformed_unicode_identity_fields(client_id, text, execution_id, reason):
    adapter = RuntimeAdapter(FakeRuntime())
    if reason == "client_identity_invalid_unicode":
        with pytest.raises(ValueError, match=reason):
            adapter.execute(client_id=client_id, text=text, execution_id=execution_id)
    else:
        with pytest.raises(ValueError, match=reason):
            adapter.execute(client_id=client_id, text=text, execution_id=execution_id)


def test_browser_adapter_propagates_distinct_verified_user_principal():
    runtime = FakeRuntime()
    adapter = RuntimeAdapter(runtime, wall_clock=lambda: 150)
    principal = AuthenticatedUserPrincipal._from_verified_gateway_session(
        principal_id="user:alice", key_id="device-key-1", key_version=1,
        challenge_id="challenge-1", audience="noryx7-gateway",
        session_client_id="browser-1", method="POST", target="/v1/session",
        body_sha256="a" * 64, issued_at=100, expires_at=200,
    )
    result = adapter.execute(
        client_id="browser-1", text="hello", execution_id="exec-user-1",
        user_principal=principal,
    )
    assert result["status"] == "completed"
    assert runtime.last_user_principal is principal
    assert runtime.last_session_client_id == "browser-1"


def test_browser_adapter_rejects_user_principal_client_label_substitution():
    runtime = FakeRuntime()
    adapter = RuntimeAdapter(runtime)
    principal = AuthenticatedUserPrincipal(
        "user:alice", "device-key-1", 1, "challenge-1",
        "noryx7-gateway", "browser-A", "POST", "/v1/session",
        "a" * 64, 100, 200,
    )
    with pytest.raises(PermissionError, match="authenticated_user_principal_binding_invalid"):
        adapter.execute(
            client_id="browser-B", text="hello", execution_id="exec-user-2",
            user_principal=principal,
        )
    assert runtime.last_task is None



def test_browser_adapter_preserves_completed_uncommitted_without_claiming_commit():
    runtime = FakeRuntime(
        lambda result: {
            **result,
            "status": "completed_uncommitted",
            "state_commit": None,
            "memory_persisted": False,
        }
    )
    result = RuntimeAdapter(runtime).execute(
        client_id="client-uncommitted",
        text="produce a bounded draft",
        execution_id="exec-uncommitted",
    )
    assert result["status"] == "completed_uncommitted"
    assert result["commit_state"] == "not_committed"
    assert result["verification"]["valid"] is True


def test_browser_adapter_rejects_misreported_uncommitted_commit_state():
    runtime = FakeRuntime(
        lambda result: {
            **result,
            "status": "completed_uncommitted",
            "state_commit": {"forged": True},
            "memory_persisted": False,
        }
    )
    with pytest.raises(PermissionError, match="runtime_uncommitted_state_claim_mismatch"):
        RuntimeAdapter(runtime).execute(
            client_id="client-uncommitted",
            text="produce a bounded draft",
            execution_id="exec-uncommitted-invalid",
        )


def test_browser_adapter_preserves_explicit_falsey_runtime():
    class FalseyRuntime(FakeRuntime):
        def __bool__(self):
            return False

    runtime = FalseyRuntime()
    adapter = RuntimeAdapter(runtime)
    assert adapter.runtime is runtime
    result = adapter.execute(client_id="client-falsey", text="hello", execution_id="exec-falsey")
    assert result["status"] == "completed"
    assert runtime.last_session_client_id == "client-falsey"



def test_browser_adapter_rejects_expired_user_proof_before_runtime_dispatch():
    runtime = FakeRuntime()
    principal = AuthenticatedUserPrincipal._from_verified_gateway_session(
        principal_id="user:alice", key_id="device-key-1", key_version=1,
        challenge_id="challenge-expired", audience="noryx7-gateway",
        session_client_id="browser-expired", method="POST", target="/v1/session",
        body_sha256="a" * 64, issued_at=100, expires_at=200,
    )
    adapter = RuntimeAdapter(runtime, wall_clock=lambda: 200)
    with pytest.raises(PermissionError, match="authenticated_user_principal_expired"):
        adapter.execute(
            client_id="browser-expired", text="must not run",
            execution_id="exec-expired", user_principal=principal,
        )
    assert runtime.last_task is None


def test_browser_adapter_rejects_future_user_proof_before_runtime_dispatch():
    runtime = FakeRuntime()
    principal = AuthenticatedUserPrincipal._from_verified_gateway_session(
        principal_id="user:alice", key_id="device-key-1", key_version=1,
        challenge_id="challenge-future", audience="noryx7-gateway",
        session_client_id="browser-future", method="POST", target="/v1/session",
        body_sha256="a" * 64, issued_at=100, expires_at=200,
    )
    adapter = RuntimeAdapter(runtime, wall_clock=lambda: 99)
    with pytest.raises(PermissionError, match="authenticated_user_principal_expired"):
        adapter.execute(
            client_id="browser-future", text="must not run",
            execution_id="exec-future", user_principal=principal,
        )
    assert runtime.last_task is None


def test_browser_adapter_rejects_caller_constructed_principal_before_dispatch():
    runtime = FakeRuntime()
    forged = AuthenticatedUserPrincipal(
        "user:alice", "device-key-1", 1, "challenge-forged",
        "noryx7-gateway", "browser-forged", "POST", "/v1/session",
        "a" * 64, 100, 200,
    )
    with pytest.raises(PermissionError, match="authenticated_user_principal_unverified"):
        RuntimeAdapter(runtime, wall_clock=lambda: 150).execute(
            client_id="browser-forged", text="must not run",
            execution_id="exec-forged", user_principal=forged,
        )
    assert runtime.last_task is None


def test_browser_adapter_rejects_modified_copy_of_verified_principal():
    runtime = FakeRuntime()
    verified = AuthenticatedUserPrincipal._from_verified_gateway_session(
        principal_id="user:alice", key_id="device-key-1", key_version=1,
        challenge_id="challenge-copy", audience="noryx7-gateway",
        session_client_id="browser-copy", method="POST", target="/v1/session",
        body_sha256="a" * 64, issued_at=100, expires_at=200,
    )
    modified = replace(verified, principal_id="user:mallory")
    with pytest.raises(PermissionError, match="authenticated_user_principal_unverified"):
        RuntimeAdapter(runtime, wall_clock=lambda: 150).execute(
            client_id="browser-copy", text="must not run",
            execution_id="exec-copy", user_principal=modified,
        )
    assert runtime.last_task is None
