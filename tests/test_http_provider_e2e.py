import json
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from core.http_provider import HttpProviderConfig, build_http_provider
from core.provider_router import Provider
from core.provider_resilience import ResilientProviderExecutor, ProviderOutcomeIndeterminate


@contextmanager
def _json_server(*, response, delay=0.0):
    received = []
    received_idempotency_keys = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            received.append(json.loads(self.rfile.read(length)))
            received_idempotency_keys.append(self.headers.get("Idempotency-Key"))
            if delay:
                time.sleep(delay)
            body = json.dumps(response).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/provider", received, received_idempotency_keys
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _authorize(principal, capability, target):
    return principal == "user" and capability == "provider_execute" and target == "provider:chat"


def test_http_provider_executes_json_through_resilience_boundary():
    with _json_server(response={"reply": "HTTP-OK"}) as (endpoint, received, idempotency_keys):
        runtime = ResilientProviderExecutor(max_attempts=2)
        runtime.register(
            build_http_provider(
                name="http-primary",
                capabilities=frozenset({"chat"}),
                config=HttpProviderConfig(endpoint=endpoint, timeout_seconds=2.0, allow_insecure_http=True),
            )
        )

        result = runtime.execute(
            "chat",
            {"message": "NORYX7-HTTP-E2E"},
            principal_id="user",
            logical_target="provider:chat",
            authorize=_authorize,
        )

        assert result.provider == "http-primary"
        assert result.output == {"reply": "HTTP-OK"}
        assert len(result.attempts) == 1
        assert result.attempts[0].success is True
        assert received == [{"message": "NORYX7-HTTP-E2E"}]
        assert len(idempotency_keys) == 1
        assert isinstance(idempotency_keys[0], str) and idempotency_keys[0]


def test_http_provider_timeout_is_indeterminate_and_never_fails_over():
    secondary_calls = []
    with _json_server(response={"reply": "too-late"}, delay=0.25) as (endpoint, received, idempotency_keys):
        runtime = ResilientProviderExecutor(max_attempts=2)
        runtime.register(
            build_http_provider(
                name="http-primary",
                capabilities=frozenset({"chat"}),
                config=HttpProviderConfig(endpoint=endpoint, timeout_seconds=0.05, allow_insecure_http=True),
            )
        )
        runtime.register(
            Provider(
                "secondary",
                frozenset({"chat"}),
                lambda parameters: secondary_calls.append(parameters) or {"reply": "secondary"},
            )
        )

        import pytest
        with pytest.raises(ProviderOutcomeIndeterminate) as raised:
            runtime.execute(
                "chat",
                {"message": "NORYX7-TIMEOUT-E2E"},
                principal_id="user",
                logical_target="provider:chat",
                authorize=_authorize,
                operation_id="timeout-operation-1",
            )

        assert raised.value.provider == "http-primary"
        assert raised.value.operation_id == "timeout-operation-1"
        assert raised.value.effect_status == "unknown"
        # The request reached the primary. Retrying could duplicate its side effect.
        assert received == [{"message": "NORYX7-TIMEOUT-E2E"}]
        assert idempotency_keys == ["timeout-operation-1"]
        assert secondary_calls == []


def test_http_provider_does_not_accept_credentials_in_endpoint():
    try:
        HttpProviderConfig("https://user:secret@example.invalid/v1")
    except ValueError as exc:
        assert str(exc) == "http_provider_credentials_must_not_be_in_url"
    else:
        raise AssertionError("credentials in endpoint must be rejected")


def test_http_provider_preserves_explicit_effect_contract_metadata():
    provider = build_http_provider(
        name="http-pure",
        capabilities=frozenset({"lookup"}),
        config=HttpProviderConfig(
            endpoint="https://provider.example/v1",
        ),
        effect_class="pure",
        contract_version="2026-01",
    )
    assert provider.effect_class == "pure"
    assert provider.contract_version == "2026-01"
    assert provider.supports_idempotency_key is True

