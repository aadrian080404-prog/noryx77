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


def test_web_gateway_exposes_proof_challenge_route_and_binds_exact_session_body(monkeypatch):
    import base64
    import hashlib
    import json
    from types import SimpleNamespace

    class ProofAuthority:
        def __init__(self):
            self.calls = []

        def issue_challenge(self, **kwargs):
            self.calls.append(kwargs)
            return SimpleNamespace(
                challenge_id="challenge-1",
                statement=b"exact challenge statement",
                expires_at=2000000000,
                body_sha256=hashlib.sha256(kwargs["body"]).hexdigest(),
            )

    class ProofGateway:
        def __init__(self):
            self.principal_proof_authority = ProofAuthority()

    gateway = ProofGateway()
    monkeypatch.setattr(web_app, "get_gateway", lambda: gateway)
    session_body = b'{"client_id":"android-install-1"}'
    response = TestClient(web_app.app).post(
        "/v1/session/challenge",
        json={
            "key_id": "android-key-1",
            "key_version": 1,
            "session_body_b64": base64.b64encode(session_body).decode("ascii"),
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "challenge_issued"
    assert base64.b64decode(response.json()["statement_b64"]) == b"exact challenge statement"
    assert gateway.principal_proof_authority.calls == [{
        "key_id": "android-key-1",
        "key_version": 1,
        "method": "POST",
        "target": "/v1/session",
        "body": session_body,
        "session_client_id": "android-install-1",
    }]


def test_web_gateway_proof_session_forwards_exact_raw_body_and_signature(monkeypatch):
    import base64

    class ProofGateway:
        principal_proof_authority = object()

        def __init__(self):
            self.calls = []

        def create_authenticated_session(self, **kwargs):
            self.calls.append(kwargs)
            return {
                "status": "session_issued",
                "client_id": kwargs["client_id"],
                "identity_kind": "authenticated_user_principal",
                "authenticated": True,
                "session_token": "proof-bound-token",
            }

    gateway = ProofGateway()
    monkeypatch.setattr(web_app, "get_gateway", lambda: gateway)
    raw_body = b'{"client_id":"android-install-1"}'
    signature = bytes(range(64))
    encoded_signature = base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")
    response = TestClient(web_app.app).post(
        "/v1/session",
        content=raw_body,
        headers={
            "Content-Type": "application/json",
            "X-NORYX7-Challenge-ID": "challenge-1",
            "X-NORYX7-Signature": encoded_signature,
        },
    )

    assert response.status_code == 200
    assert response.json()["authenticated"] is True
    assert gateway.calls == [{
        "challenge_id": "challenge-1",
        "signature": signature,
        "client_id": "android-install-1",
        "request_body": raw_body,
    }]


def test_web_gateway_rejects_noncanonical_proof_signature_header(monkeypatch):
    from types import SimpleNamespace

    gateway = SimpleNamespace(principal_proof_authority=object())
    monkeypatch.setattr(web_app, "get_gateway", lambda: gateway)
    response = TestClient(web_app.app).post(
        "/v1/session",
        content=b'{"client_id":"android-install-1"}',
        headers={
            "Content-Type": "application/json",
            "X-NORYX7-Challenge-ID": "challenge-1",
            "X-NORYX7-Signature": "not+base64",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "principal_proof_invalid"


def test_web_gateway_rejects_oversized_proof_session_bodies_before_gateway_access(monkeypatch):
    def forbidden_gateway():
        raise AssertionError("oversized proof requests must be rejected before gateway access")

    monkeypatch.setattr(web_app, "get_gateway", forbidden_gateway)
    client = TestClient(web_app.app)

    challenge_response = client.post(
        "/v1/session/challenge",
        content=b"x" * (16 * 1024 + 1),
        headers={"Content-Type": "application/json"},
    )
    assert challenge_response.status_code == 400
    assert challenge_response.json()["detail"] == "request_body_too_large"

    session_response = client.post(
        "/v1/session",
        content=b"x" * (8192 + 1),
        headers={"Content-Type": "application/json"},
    )
    assert session_response.status_code == 400
    assert session_response.json()["detail"] == "request_body_too_large"


def test_web_gateway_proof_challenge_fails_closed_when_authority_is_not_composed(monkeypatch):
    from types import SimpleNamespace

    gateway = SimpleNamespace(principal_proof_authority=None)
    monkeypatch.setattr(web_app, "get_gateway", lambda: gateway)
    response = TestClient(web_app.app).post(
        "/v1/session/challenge",
        json={
            "key_id": "android-key-1",
            "key_version": 1,
            "session_body_b64": "eyJjbGllbnRfaWQiOiJhbmRyb2lkLWluc3RhbGwtMSJ9",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "principal_proof_authority_unavailable"
