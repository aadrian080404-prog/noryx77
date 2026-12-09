import json
import time

import pytest

from gateway.auth import SessionAuthority, SessionError


def authority(**overrides):
    values = {
        "bootstrap_token": "bootstrap-secret",
        "signing_secret": "session-signing-secret",
        "ttl_seconds": 300,
    }
    values.update(overrides)
    return SessionAuthority(**values)


def test_session_issues_and_verifies_only_a_client_label():
    sessions = authority()
    token = sessions.issue("bootstrap-secret", "browser-1")
    claims = sessions.verify(token)
    assert claims["client_id"] == "browser-1"
    assert claims["identity_kind"] == "untrusted_client_label"
    assert type(claims["exp"]) is int
    assert type(claims["nonce"]) is str
    assert "principal_id" not in claims


def test_bootstrap_value_must_be_exact_builtin_string():
    class HostileString(str):
        def __str__(self):
            raise AssertionError("untrusted_string_coercion")

    with pytest.raises(SessionError, match="bootstrap_auth_failed"):
        authority().issue(HostileString("bootstrap-secret"), "browser-1")


def test_client_label_must_be_exact_builtin_string():
    class HostileString(str):
        def strip(self, *args, **kwargs):
            raise AssertionError("untrusted_string_method_called")

    with pytest.raises(SessionError, match="client_identity_required"):
        authority().issue("bootstrap-secret", HostileString("browser-1"))


def test_session_token_must_be_exact_builtin_string():
    class HostileString(str):
        def __contains__(self, value):
            raise AssertionError("untrusted_string_method_called")

    with pytest.raises(SessionError, match="session_token_required"):
        authority().verify(HostileString("token.signature"))


@pytest.mark.parametrize("ttl", [True, 300.0, "300"])
def test_constructor_rejects_noncanonical_ttl(ttl):
    with pytest.raises(ValueError, match="invalid_session_ttl"):
        authority(ttl_seconds=ttl)


def signed_payload(sessions, payload):
    encoded = sessions._b64(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    return encoded + "." + sessions._sign(encoded)


@pytest.mark.parametrize(
    "payload",
    [
        {"client_id": "browser-1", "exp": True, "nonce": "n"},
        {"client_id": "browser-1", "exp": int(time.time()) + 300, "nonce": ""},
        {"client_id": "browser-1", "exp": int(time.time()) + 300},
        {"client_id": "browser-1", "exp": int(time.time()) + 300, "nonce": "n", "principal_id": "forged"},
    ],
)
def test_verify_rejects_noncanonical_or_unexpected_session_claims(payload):
    sessions = authority()
    token = signed_payload(sessions, payload)
    with pytest.raises(SessionError, match="session_token_malformed"):
        sessions.verify(token)



@pytest.mark.parametrize("identity_kind", ["authenticated_principal", "principal", "", None, 7])
def test_verify_rejects_identity_kind_escalation(identity_kind):
    sessions = authority()
    token = signed_payload(
        sessions,
        {
            "client_id": "browser-1",
            "identity_kind": identity_kind,
            "exp": int(time.time()) + 300,
            "nonce": "n",
        },
    )
    with pytest.raises(SessionError, match="session_token_malformed"):
        sessions.verify(token)

def test_verify_rejects_expired_exact_integer_claim():
    sessions = authority()
    token = signed_payload(
        sessions,
        {"client_id": "browser-1", "identity_kind": "untrusted_client_label", "exp": int(time.time()) - 1, "nonce": "n"},
    )
    with pytest.raises(SessionError, match="session_token_expired"):
        sessions.verify(token)



def test_authenticated_session_requires_complete_proof_and_preserves_signed_request_bindings(monkeypatch):
    from gateway.principal_proof import AuthenticatedPrincipal

    now = 2_000_000_000
    monkeypatch.setattr("gateway.auth.time.time", lambda: now)
    sessions = authority()
    principal = AuthenticatedPrincipal(
        "principal:alice", "device-key-1", 3, "challenge-1",
        "noryx7-gateway", now, "browser-1", "POST", "/v1/session",
        "a" * 64, now - 1, now + 120,
    )
    token = sessions.issue_authenticated(principal, client_id="browser-1")
    claims = sessions.verify(token)

    assert claims["identity_kind"] == "authenticated_user_principal"
    assert claims["principal_id"] == "principal:alice"
    assert claims["key_id"] == "device-key-1"
    assert claims["key_version"] == 3
    assert claims["challenge_id"] == "challenge-1"
    assert claims["request_method"] == "POST"
    assert claims["request_target"] == "/v1/session"
    assert claims["request_body_sha256"] == "a" * 64
    assert claims["proof_expires_at"] == now + 120
    assert claims["exp"] == now + 120


@pytest.mark.parametrize(
    "principal,client_id,reason",
    [
        (None, "browser-1", "authenticated_principal_required"),
        (
            __import__("gateway.principal_proof", fromlist=["AuthenticatedPrincipal"]).AuthenticatedPrincipal(
                "principal:alice", "key-1", 1, "challenge-1",
                "noryx7-gateway", 2_000_000_000,
            ),
            "browser-1",
            "authenticated_principal_required",
        ),
    ],
)
def test_authenticated_session_rejects_missing_or_incomplete_proof(principal, client_id, reason):
    with pytest.raises(SessionError, match=reason):
        authority().issue_authenticated(principal, client_id=client_id)


def test_authenticated_session_rejects_client_label_substitution(monkeypatch):
    from gateway.principal_proof import AuthenticatedPrincipal

    now = 2_000_000_000
    monkeypatch.setattr("gateway.auth.time.time", lambda: now)
    principal = AuthenticatedPrincipal(
        "principal:alice", "device-key-1", 1, "challenge-1",
        "noryx7-gateway", now, "browser-1", "POST", "/v1/session",
        "b" * 64, now - 1, now + 60,
    )
    with pytest.raises(SessionError, match="request_binding_mismatch"):
        authority().issue_authenticated(principal, client_id="browser-substitute")


def test_authenticated_session_rejects_expired_proof(monkeypatch):
    from gateway.principal_proof import AuthenticatedPrincipal

    now = 2_000_000_000
    monkeypatch.setattr("gateway.auth.time.time", lambda: now)
    principal = AuthenticatedPrincipal(
        "principal:alice", "device-key-1", 1, "challenge-1",
        "noryx7-gateway", now - 10, "browser-1", "POST", "/v1/session",
        "c" * 64, now - 20, now - 1,
    )
    with pytest.raises(SessionError, match="authenticated_principal_expired"):
        authority().issue_authenticated(principal, client_id="browser-1")
