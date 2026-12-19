from fastapi.testclient import TestClient

from web import app as web_app


class GatewayStub:
    def __init__(self):
        self.calls = []

    def execute(self, *, session_token, text, execution_id=None):
        self.calls.append((session_token, text, execution_id))
        return {
            "status": "completed",
            "task_id": "gateway-task",
            "execution_id": execution_id,
            "result": "gateway-routed response",
            "verification": {"stage": "runtime_result", "valid": True, "reason": "verified"},
        }


def test_web_chat_rejects_requests_without_gateway_session(monkeypatch):
    def forbidden_gateway():
        raise AssertionError("gateway must not be called without a bearer token")

    monkeypatch.setattr(web_app, "get_gateway", forbidden_gateway)
    response = TestClient(web_app.app).post("/api/chat", json={"message": "hello"})

    assert response.status_code == 401
    assert response.json()["detail"] == "authorization_required"


def test_web_chat_uses_gateway_and_never_calls_runtime_directly(monkeypatch):
    gateway = GatewayStub()
    monkeypatch.setattr(web_app, "get_gateway", lambda: gateway)

    def forbidden_runtime():
        raise AssertionError("web chat must not bypass the authenticated gateway")

    monkeypatch.setattr(web_app, "get_runtime", forbidden_runtime)
    response = TestClient(web_app.app).post(
        "/api/chat",
        headers={"Authorization": "Bearer test-session"},
        json={"message": "hello"},
    )

    assert response.status_code == 200
    assert response.json()["response"] == "gateway-routed response"
    assert gateway.calls == [("test-session", "hello", response.json()["execution_id"])]



def test_web_health_exposes_runtime_security_posture_without_claiming_unconfigured_controls(monkeypatch):
    from types import SimpleNamespace

    expected_posture = {
        "worker_envelope_required": False,
        "state_journal_persistent": False,
        "state_journal_encrypted": False,
        "provider_operation_ledger_configured": False,
        "independent_verifier_configured": False,
        "external_kms_attested": False,
    }
    runtime = SimpleNamespace(
        heartbeat_agents=lambda: (),
        agent_runtime=SimpleNamespace(online=True),
        security_posture=lambda: expected_posture,
    )
    monkeypatch.setattr(web_app, "get_runtime", lambda: runtime)

    response = TestClient(web_app.app).get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["security_posture"] == expected_posture
