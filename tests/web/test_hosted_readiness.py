from fastapi.testclient import TestClient

from gateway.runtime_adapter import RuntimeAdapter
from gateway.server import NoryxGateway
from web import app as web_app


class LiveUnprotectedRuntime:
    online = True

    def heartbeat_agents(self):
        return ()

    def security_posture(self):
        return {}

    def run_hypersynth(self, task, *, session_client_id=None):
        return {"status": "rejected", "task_id": task.task_id, "execution_id": task.execution_id}


def test_hosted_readiness_is_distinct_from_liveness_and_fails_closed(monkeypatch):
    gateway = NoryxGateway(
        runtime_adapter=RuntimeAdapter(LiveUnprotectedRuntime()),
        bootstrap_token="readiness-bootstrap-test",
        signing_secret="readiness-signing-test",
    )
    monkeypatch.setattr(web_app, "get_gateway", lambda: gateway)
    client = TestClient(web_app.app)

    health = client.get("/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = client.get("/ready")
    assert ready.status_code == 503
    payload = ready.json()
    assert payload["status"] == "not_ready"
    assert payload["ready"] is False
    assert payload["scope"] == "single_device_protected_local_execution"
    assert "identity_mode" in payload["missing_requirements"]
    assert "protected_commit_verification_configured" in payload["missing_requirements"]
    assert payload["external_effects_ready"] is False

def test_robots_fallback_uses_real_line_breaks(monkeypatch, tmp_path):
    monkeypatch.setattr(web_app, "ROBOTS_FILE", tmp_path / "missing-robots.txt")
    response = TestClient(web_app.app).get("/robots.txt")

    assert response.status_code == 200
    assert response.text.splitlines() == [
        "User-agent: *",
        "Allow: /",
        "Disallow: /api/",
        "Sitemap: /sitemap.xml",
    ]
