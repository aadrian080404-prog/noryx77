import json
import threading
from urllib.request import Request, urlopen

from gateway.runtime_adapter import RuntimeAdapter
from gateway.server import NoryxGateway


class FakeRuntime:
    def __init__(self, *, protected_profile_enabled=False):
        self.protected_profile_enabled = protected_profile_enabled
        self.session_client_ids = []
        self.user_principals = []

    def heartbeat_agents(self):
        return {
            "deterministic": "ONLINE",
            "noryx7-llm": "ONLINE",
            "noryx7-secondary": "ONLINE",
        }

    def run_hypersynth(self, task, *, session_client_id=None, authenticated_user_principal=None):
        from core.contracts import VerificationResult

        self.session_client_ids.append(session_client_id)
        self.user_principals.append(authenticated_user_principal)
        return {
            "status": "completed",
            "task_id": task.task_id,
            "execution_id": task.execution_id,
            "result": "NORYX7: " + task.input,
            "verification": VerificationResult(
                True,
                "runtime_result",
                "gateway_e2e_verified",
            ),
        }


def test_gateway_session_and_runtime_e2e():
    gateway = NoryxGateway(
        runtime_adapter=RuntimeAdapter(FakeRuntime()),
        bootstrap_token="bootstrap-test",
        signing_secret="signing-test",
    )

    session = gateway.create_session(
        bootstrap_token="bootstrap-test",
        client_id="noryx-browser-test",
    )

    result = gateway.execute(
        session_token=session["session_token"],
        text="test browser request",
    )

    assert result["status"] == "completed"
    assert result["result"] == "NORYX7: test browser request"
    assert gateway.runtime.runtime.session_client_ids == ["noryx-browser-test"]


def test_protected_runtime_requires_principal_proof_authority():
    from gateway.auth import SessionError

    runtime = FakeRuntime(protected_profile_enabled=True)
    try:
        NoryxGateway(
            runtime_adapter=RuntimeAdapter(runtime),
            bootstrap_token="bootstrap-test",
            signing_secret="signing-test",
        )
    except ValueError as exc:
        assert str(exc) == "principal_proof_authority_required_for_protected_profile"
    else:
        raise AssertionError("protected runtime accepted without principal proof authority")


def test_protected_runtime_rejects_preexisting_bootstrap_session():
    from gateway.auth import SessionError

    runtime = FakeRuntime()
    gateway = NoryxGateway(
        runtime_adapter=RuntimeAdapter(runtime),
        bootstrap_token="bootstrap-test",
        signing_secret="signing-test",
    )
    session = gateway.create_session(
        bootstrap_token="bootstrap-test",
        client_id="preexisting-bootstrap-session",
    )
    runtime.protected_profile_enabled = True

    try:
        gateway.execute(
            session_token=session["session_token"],
            text="must not dispatch under protected profile",
        )
    except SessionError as exc:
        assert str(exc) == "authenticated_session_proof_required"
    else:
        raise AssertionError("protected runtime accepted a preexisting bootstrap session")

    assert runtime.session_client_ids == []


def test_gateway_rejects_invalid_session():
    gateway = NoryxGateway(
        runtime_adapter=RuntimeAdapter(FakeRuntime()),
        bootstrap_token="bootstrap-test",
        signing_secret="signing-test",
    )

    try:
        gateway.execute(
            session_token="invalid",
            text="test",
        )
    except PermissionError as exc:
        assert str(exc) in {
            "session_token_required",
            "session_token_invalid",
        }
    else:
        raise AssertionError("invalid session was accepted")


def test_gateway_http_e2e():
    gateway = NoryxGateway(
        runtime_adapter=RuntimeAdapter(FakeRuntime()),
        bootstrap_token="bootstrap-test",
        signing_secret="signing-test",
    )

    from http.server import ThreadingHTTPServer

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        gateway.handler_class(),
    )
    thread = threading.Thread(
        target=server.serve_forever,
        daemon=True,
    )
    thread.start()

    base = f"http://127.0.0.1:{server.server_port}"

    try:
        request = Request(
            base + "/v1/session",
            data=json.dumps(
                {
                    "bootstrap_token": "bootstrap-test",
                    "client_id": "browser-e2e",
                }
            ).encode(),
            headers={
                "Content-Type": "application/json",
            },
            method="POST",
        )

        with urlopen(request) as response:
            session = json.loads(
                response.read().decode()
            )

        request = Request(
            base + "/v1/execute",
            data=json.dumps(
                {
                    "input": "hello from browser",
                }
            ).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": (
                    "Bearer "
                    + session["session_token"]
                ),
            },
            method="POST",
        )

        with urlopen(request) as response:
            result = json.loads(
                response.read().decode()
            )

        assert result["status"] == "completed"
        assert result["result"] == "NORYX7: hello from browser"
        assert session["status"] == "session_issued"
        assert session["identity_kind"] == "untrusted_client_label"

    finally:
        server.shutdown()
        server.server_close()


def test_gateway_session_endpoint_does_not_coerce_non_string_identity_fields():
    gateway = NoryxGateway(
        runtime_adapter=RuntimeAdapter(FakeRuntime()),
        bootstrap_token="bootstrap-test",
        signing_secret="signing-test",
    )
    from http.server import ThreadingHTTPServer
    server = ThreadingHTTPServer(("127.0.0.1", 0), gateway.handler_class())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        request = Request(
            base + "/v1/session",
            data=json.dumps({"bootstrap_token": "bootstrap-test", "client_id": 123}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(request)
        except Exception as exc:
            assert getattr(exc, "code", None) == 401
            payload = json.loads(exc.read().decode())
            assert payload["reason"] == "client_identity_required"
        else:
            raise AssertionError("numeric client label was coerced and accepted")
    finally:
        server.shutdown()
        server.server_close()


def _proof_gateway(tmp_path, *, protected_profile_enabled=True):
    import base64
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from gateway.principal_proof import (
        PrincipalKeyRecord, PrincipalKeyRegistry, PrincipalProofAuthority,
    )

    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    path = str(tmp_path / "principal-proof.sqlite3")
    registry = PrincipalKeyRegistry(sqlite_path=path)
    registry.register(PrincipalKeyRecord(
        "principal:browser-user", "browser-key-1", 1, public, "test-enrollment",
    ))
    authority = PrincipalProofAuthority(registry, audience="noryx7-gateway", sqlite_path=path)
    gateway = NoryxGateway(
        runtime_adapter=RuntimeAdapter(FakeRuntime(
            protected_profile_enabled=protected_profile_enabled,
        )),
        bootstrap_token="bootstrap-test",
        signing_secret="signing-test",
        principal_proof_authority=authority,
    )
    return gateway, private, authority


def test_gateway_http_ed25519_challenge_issues_authenticated_session(tmp_path):
    import base64

    from http.server import ThreadingHTTPServer

    gateway, private, authority = _proof_gateway(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), gateway.handler_class())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    session_body = b'{"client_id":"browser-proof-e2e"}'
    try:
        challenge_request = Request(
            base + "/v1/session/challenge",
            data=json.dumps({
                "key_id": "browser-key-1",
                "key_version": 1,
                "session_body_b64": base64.b64encode(session_body).decode("ascii"),
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(challenge_request) as response:
            challenge = json.loads(response.read().decode())
        statement = base64.b64decode(challenge["statement_b64"], validate=True)
        signature = private.sign(statement)
        signature_b64 = base64.urlsafe_b64encode(signature).decode("ascii").rstrip("=")

        session_request = Request(
            base + "/v1/session",
            data=session_body,
            headers={
                "Content-Type": "application/json",
                "X-NORYX7-Challenge-ID": challenge["challenge_id"],
                "X-NORYX7-Signature": signature_b64,
            },
            method="POST",
        )
        with urlopen(session_request) as response:
            session = json.loads(response.read().decode())

        claims = gateway.auth.verify(session["session_token"])
        assert session["identity_kind"] == "authenticated_user_principal"
        assert claims["principal_id"] == "principal:browser-user"
        assert claims["key_id"] == "browser-key-1"
        assert claims["client_id"] == "browser-proof-e2e"
        assert claims["request_body_sha256"] == challenge["body_sha256"]
        execution = gateway.execute(
            session_token=session["session_token"],
            text="authenticated principal propagation",
        )
        assert execution["status"] == "completed"
        user_binding = gateway.runtime.runtime.user_principals[-1]
        assert user_binding.principal_id == "principal:browser-user"
        assert user_binding.key_id == "browser-key-1"
        assert user_binding.challenge_id == challenge["challenge_id"]
        assert user_binding.session_client_id == "browser-proof-e2e"
    finally:
        server.shutdown()
        server.server_close()
        authority.close()


def test_gateway_authenticated_profile_rejects_legacy_bootstrap_session(tmp_path):
    import base64
    from http.server import ThreadingHTTPServer

    gateway, _, authority = _proof_gateway(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), gateway.handler_class())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        request = Request(
            base + "/v1/session",
            data=json.dumps({
                "bootstrap_token": "bootstrap-test",
                "client_id": "downgrade-attempt",
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(request)
        except Exception as exc:
            assert getattr(exc, "code", None) == 401
            payload = json.loads(exc.read().decode())
            assert payload["reason"] == "principal_proof_invalid"
        else:
            raise AssertionError("authenticated profile accepted unsigned legacy session")
    finally:
        server.shutdown()
        server.server_close()
        authority.close()


def test_gateway_rejects_duplicate_json_keys_before_challenge_issue(tmp_path):
    from http.server import ThreadingHTTPServer

    gateway, _, authority = _proof_gateway(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), gateway.handler_class())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        request = Request(
            base + "/v1/session/challenge",
            data=b'{"key_id":"browser-key-1","key_id":"attacker-key","key_version":1,"session_body_b64":"e30="}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urlopen(request)
        except Exception as exc:
            assert getattr(exc, "code", None) == 400
            payload = json.loads(exc.read().decode())
            assert payload["reason"] == "invalid_json_body"
        else:
            raise AssertionError("duplicate JSON key was accepted")
    finally:
        server.shutdown()
        server.server_close()
        authority.close()


def test_gateway_binds_authenticated_session_to_exact_raw_body_bytes(tmp_path):
    import base64
    from http.server import ThreadingHTTPServer

    gateway, private, authority = _proof_gateway(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), gateway.handler_class())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    signed_body = b'{"client_id":"browser-proof-e2e"}'
    altered_body = b'{ "client_id":"browser-proof-e2e"}'
    try:
        challenge_request = Request(
            base + "/v1/session/challenge",
            data=json.dumps({
                "key_id": "browser-key-1",
                "key_version": 1,
                "session_body_b64": base64.b64encode(signed_body).decode("ascii"),
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(challenge_request) as response:
            challenge = json.loads(response.read().decode())
        statement = base64.b64decode(challenge["statement_b64"], validate=True)
        signature = base64.urlsafe_b64encode(private.sign(statement)).decode("ascii").rstrip("=")
        request = Request(
            base + "/v1/session",
            data=altered_body,
            headers={
                "Content-Type": "application/json",
                "X-NORYX7-Challenge-ID": challenge["challenge_id"],
                "X-NORYX7-Signature": signature,
            },
            method="POST",
        )
        try:
            urlopen(request)
        except Exception as exc:
            assert getattr(exc, "code", None) == 401
            payload = json.loads(exc.read().decode())
            assert payload["reason"] == "authenticated_principal_request_binding_mismatch"
        else:
            raise AssertionError("modified raw request body was accepted")
    finally:
        server.shutdown()
        server.server_close()
        authority.close()


def test_revoked_principal_session_is_rejected_before_runtime_dispatch(tmp_path):
    import hashlib

    from gateway.auth import SessionError

    gateway, private, authority = _proof_gateway(tmp_path)
    body = b'{"client_id":"revocation-test"}'
    challenge = authority.issue_challenge(
        key_id="browser-key-1",
        key_version=1,
        method="POST",
        target="/v1/session",
        body=body,
        session_client_id="revocation-test",
    )
    token = gateway.create_authenticated_session(
        challenge_id=challenge.challenge_id,
        signature=private.sign(challenge.statement),
        client_id="revocation-test",
        request_body=body,
    )["session_token"]

    authority._registry.revoke("browser-key-1", 1)

    try:
        gateway.execute(session_token=token, text="must not dispatch")
    except SessionError as exc:
        assert str(exc) == "authenticated_principal_revoked"
    else:
        raise AssertionError("revoked principal session was accepted")
    assert gateway.runtime.runtime.session_client_ids == []
    authority.close()


def test_principal_lease_does_not_relabel_runtime_permission_errors(tmp_path):
    from gateway.auth import SessionError

    gateway, private, authority = _proof_gateway(tmp_path)
    body = b'{"client_id":"runtime-denial"}'
    challenge = authority.issue_challenge(
        key_id="browser-key-1", key_version=1, method="POST",
        target="/v1/session", body=body, session_client_id="runtime-denial",
    )
    token = gateway.create_authenticated_session(
        challenge_id=challenge.challenge_id, signature=private.sign(challenge.statement),
        client_id="runtime-denial", request_body=body,
    )["session_token"]

    def denied(**_kwargs):
        raise PermissionError("worker_action_not_authorized")

    gateway.runtime.execute = denied
    try:
        try:
            gateway.execute(session_token=token, text="denied by worker policy")
        except PermissionError as exc:
            assert str(exc) == "worker_action_not_authorized"
            assert not isinstance(exc, SessionError)
        else:
            raise AssertionError("runtime permission denial was swallowed")
    finally:
        authority.close()


def test_authenticated_gateway_requires_protected_worker_envelope_runtime(tmp_path):
    try:
        _proof_gateway(tmp_path, protected_profile_enabled=False)
    except ValueError as exc:
        assert str(exc) == "protected_worker_envelope_runtime_required"
    else:
        raise AssertionError("proof-authenticated gateway accepted a legacy runtime profile")



def test_gateway_holds_principal_revocation_lease_through_runtime_dispatch(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    import threading

    from gateway.auth import SessionError
    from gateway.principal_proof import PrincipalKeyRegistry

    gateway, private, authority = _proof_gateway(tmp_path)
    body = b'{"client_id":"lease-dispatch-e2e"}'
    challenge = authority.issue_challenge(
        key_id="browser-key-1", key_version=1, method="POST",
        target="/v1/session", body=body, session_client_id="lease-dispatch-e2e",
    )
    token = gateway.create_authenticated_session(
        challenge_id=challenge.challenge_id, signature=private.sign(challenge.statement),
        client_id="lease-dispatch-e2e", request_body=body,
    )["session_token"]

    other_registry = PrincipalKeyRegistry(
        sqlite_path=str(tmp_path / "principal-proof.sqlite3"),
    )
    dispatch_entered = threading.Event()
    release_dispatch = threading.Event()
    revoke_started = threading.Event()
    revoke_completed = threading.Event()
    runtime_calls = []

    def protected_runtime(**_kwargs):
        runtime_calls.append("dispatch")
        dispatch_entered.set()
        if not release_dispatch.wait(timeout=5):
            raise AssertionError("protected_dispatch_release_timeout")
        return {"status": "completed", "result": "lease-held"}

    def revoke():
        revoke_started.set()
        other_registry.revoke("browser-key-1", 1)
        revoke_completed.set()

    gateway.runtime.execute = protected_runtime
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            dispatch = pool.submit(
                gateway.execute, session_token=token, text="protected operation",
            )
            assert dispatch_entered.wait(timeout=5)
            revocation = pool.submit(revoke)
            assert revoke_started.wait(timeout=5)
            assert not revoke_completed.wait(timeout=0.1), (
                "principal_revocation_must_wait_for_protected_dispatch"
            )
            release_dispatch.set()
            result = dispatch.result(timeout=5)
            revocation.result(timeout=5)

        assert result["status"] == "completed"
        assert result["result"] == "lease-held"
        assert revoke_completed.is_set()
        try:
            gateway.execute(session_token=token, text="must now be rejected")
        except SessionError as exc:
            assert str(exc) == "authenticated_principal_revoked"
        else:
            raise AssertionError("revoked principal dispatched after lease release")
        assert runtime_calls == ["dispatch"]
    finally:
        release_dispatch.set()
        authority.close()
        other_registry.close()


def test_gateway_preserves_explicit_falsey_runtime_adapter():
    class FalseyAdapter(RuntimeAdapter):
        def __bool__(self):
            return False

    adapter = FalseyAdapter(FakeRuntime())
    gateway = NoryxGateway(
        runtime_adapter=adapter,
        bootstrap_token="bootstrap-test",
        signing_secret="signing-test",
    )
    assert gateway.runtime is adapter



def test_gateway_health_distinguishes_service_liveness_from_protected_security_posture():
    gateway = NoryxGateway(
        runtime_adapter=RuntimeAdapter(FakeRuntime()),
        bootstrap_token="bootstrap-test",
        signing_secret="signing-test",
    )

    # This fake returns a mapping for heartbeat assertions elsewhere;
    # health serialization expects the runtime's iterable agent records.
    gateway.runtime.runtime.heartbeat_agents = lambda: []
    health = gateway.health()

    assert health["status"] == "ok"
    assert health["runtime"] == "connected"
    assert health["auth"] == "enabled"
    assert health["identity_mode"] == "untrusted_client_label"
    assert health["principal_proof_authority_configured"] is False
    assert health["principal_proof_authority_durable"] is False
    assert health["protected_profile_enabled"] is False
    assert health["security_status"] == "unprotected"

def test_gateway_health_downgrades_identity_when_proof_authority_closes(tmp_path):
    gateway, _private, authority = _proof_gateway(tmp_path)
    try:
        authority.close()
        gateway.runtime.runtime.heartbeat_agents = lambda: []
        health = gateway.health()
        assert health["principal_proof_authority_configured"] is True
        assert health["principal_proof_authority_durable"] is False
        assert health["identity_mode"] == "untrusted_client_label"
        assert health["protected_profile_enabled"] is False
        assert health["security_status"] == "unprotected"
    finally:
        authority._registry.close()

def test_gateway_health_never_labels_bootstrap_identity_as_authenticated():
    gateway = NoryxGateway(
        runtime_adapter=RuntimeAdapter(FakeRuntime()),
        bootstrap_token="bootstrap-test",
        signing_secret="signing-test",
    )
    # The fake returns a mapping for execution tests; health consumes the
    # runtime contract of iterable AgentRuntimeStatus records.
    gateway.runtime.runtime.heartbeat_agents = lambda: []

    health = gateway.health()

    assert health["auth"] == "enabled"
    assert health["identity_mode"] == "untrusted_client_label"
    assert health["principal_proof_authority_configured"] is False
    assert health["principal_proof_authority_durable"] is False
    assert health["protected_profile_enabled"] is False
    assert health["security_status"] == "unprotected"
