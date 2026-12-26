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


def test_runtime_forwards_distinct_authenticated_user_principal_to_kernel():
    from core.contracts import AuthenticatedUserPrincipal

    runtime = HypersynthRuntime(wall_clock=lambda: 150)
    user = AuthenticatedUserPrincipal._from_verified_gateway_session(
        principal_id="user:alice", key_id="device-key-1", key_version=1,
        challenge_id="challenge-1", audience="noryx7-gateway",
        session_client_id="browser-1", method="POST", target="/v1/session",
        body_sha256="a" * 64, issued_at=100, expires_at=200,
    )
    seen = {}

    def kernel_run(task, **kwargs):
        seen.update(kwargs)
        return {
            "status": "rejected",
            "verification": VerificationResult(False, "test", "stop_after_user_binding"),
        }

    runtime.kernel.run = kernel_run
    task = TaskSpec(
        "browser:execution-user-1", "browser_request", "hello", "hello",
        {"_noryx7_origin": "noryx-browser", "_noryx7_client_id": "browser-1"},
        execution_id="execution-user-1",
    )
    result = runtime.run(
        task,
        session_client_id="browser-1",
        authenticated_user_principal=user,
    )
    assert result["status"] == "rejected"
    assert seen["authenticated_user_principal"] is user
    assert seen["session_client_id"] == "browser-1"


def test_strict_browser_profile_rejects_missing_authenticated_user_principal():
    from core.identity import IdentityRegistry
    from core.router import ResourceRouter
    from core.skill_qualification import SkillQualificationRegistry

    worker_registry = IdentityRegistry()
    principal_registry = IdentityRegistry()
    qualifications = SkillQualificationRegistry()
    runtime = HypersynthRuntime(
        router=ResourceRouter(identity_registry=worker_registry),
        qualification_registry=qualifications,
        principal_registry=principal_registry,
        require_worker_envelope=True,
    )
    task = TaskSpec(
        "browser:execution-user-2", "browser_request", "hello", "hello",
        {"_noryx7_origin": "noryx-browser", "_noryx7_client_id": "browser-2"},
        execution_id="execution-user-2",
    )
    result = runtime.run(task, session_client_id="browser-2")
    assert result["status"] == "rejected"
    assert result["verification"].reason == "authenticated_user_principal_required"


def test_runtime_forwards_explicit_provider_approval_resolver_to_kernel():
    runtime = HypersynthRuntime()
    resolver = lambda action, principal, user_principal: None
    seen = {}

    def kernel_run(task, **kwargs):
        seen.update(kwargs)
        return {
            "status": "rejected",
            "verification": VerificationResult(False, "test", "stop_after_approval_binding"),
        }

    runtime.kernel.run = kernel_run
    task = TaskSpec(
        "task-approval", "compute", "inspect input", {"value": 1},
        execution_id="execution-approval",
    )
    result = runtime.run(task, authorization_grant_resolver=resolver)

    assert result["status"] == "rejected"
    assert seen["authorization_grant_resolver"] is resolver


def test_runtime_rejects_non_callable_provider_approval_resolver():
    runtime = HypersynthRuntime()
    task = TaskSpec(
        "task-approval-invalid", "compute", "inspect input", {"value": 1},
        execution_id="execution-approval-invalid",
    )
    result = runtime.run(task, authorization_grant_resolver=object())

    assert result["status"] == "rejected"
    assert result["phase"] == "authorization"
    assert result["verification"].reason == "authorization_grant_resolver_invalid"


def test_runtime_rejects_expired_authenticated_user_principal_before_kernel():
    runtime = HypersynthRuntime(wall_clock=lambda: 200)
    calls = []
    runtime.kernel.run = lambda task, **kwargs: calls.append(task.task_id) or {"status": "completed"}
    user = __import__("core.contracts", fromlist=["AuthenticatedUserPrincipal"]).AuthenticatedUserPrincipal._from_verified_gateway_session(
        principal_id="user:alice", key_id="device-key-1", key_version=1,
        challenge_id="challenge-expired", audience="noryx7-gateway",
        session_client_id="browser-expired", method="POST", target="/v1/session",
        body_sha256="a" * 64, issued_at=100, expires_at=200,
    )
    task = TaskSpec(
        "browser:expired", "browser_request", "hello", "hello",
        {"_noryx7_origin": "noryx-browser", "_noryx7_client_id": "browser-expired"},
        execution_id="execution-expired",
    )
    result = runtime.run(
        task, session_client_id="browser-expired",
        authenticated_user_principal=user,
    )
    assert result["status"] == "rejected"
    assert result["verification"].reason == "authenticated_user_principal_expired"
    assert calls == []


def test_runtime_rejects_future_authenticated_user_proof_before_kernel():
    runtime = HypersynthRuntime(wall_clock=lambda: 99)
    calls = []
    runtime.kernel.run = lambda task, **kwargs: calls.append(task.task_id) or {"status": "completed"}
    from core.contracts import AuthenticatedUserPrincipal
    user = AuthenticatedUserPrincipal._from_verified_gateway_session(
        principal_id="user:alice", key_id="device-key-1", key_version=1,
        challenge_id="challenge-future", audience="noryx7-gateway",
        session_client_id="browser-future", method="POST", target="/v1/session",
        body_sha256="a" * 64, issued_at=100, expires_at=200,
    )
    task = TaskSpec(
        "browser:future", "browser_request", "hello", "hello",
        {"_noryx7_origin": "noryx-browser", "_noryx7_client_id": "browser-future"},
        execution_id="execution-future",
    )
    result = runtime.run(
        task, session_client_id="browser-future",
        authenticated_user_principal=user,
    )
    assert result["status"] == "rejected"
    assert result["verification"].reason == "authenticated_user_principal_expired"
    assert calls == []


def test_runtime_rejects_caller_constructed_user_principal_before_kernel():
    from core.contracts import AuthenticatedUserPrincipal

    runtime = HypersynthRuntime(wall_clock=lambda: 150)
    calls = []
    runtime.kernel.run = lambda task, **kwargs: calls.append(task.task_id) or {"status": "completed"}
    forged = AuthenticatedUserPrincipal(
        "user:alice", "device-key-1", 1, "challenge-forged",
        "noryx7-gateway", "browser-forged", "POST", "/v1/session",
        "a" * 64, 100, 200,
    )
    task = TaskSpec(
        "browser:forged", "browser_request", "hello", "hello",
        {"_noryx7_origin": "noryx-browser", "_noryx7_client_id": "browser-forged"},
        execution_id="execution-forged",
    )
    result = runtime.run(
        task, session_client_id="browser-forged",
        authenticated_user_principal=forged,
    )
    assert result["status"] == "rejected"
    assert result["verification"].reason == "authenticated_user_principal_unverified"
    assert calls == []
