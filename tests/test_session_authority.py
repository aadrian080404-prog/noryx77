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




def _proof_authority(monkeypatch, *, now, target="/v1/session", client_id="browser-1"):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from gateway.principal_proof import (
        PrincipalKeyRecord, PrincipalKeyRegistry, PrincipalProofAuthority,
    )

    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: now)
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw,
    )
    registry = PrincipalKeyRegistry()
    registry.register(PrincipalKeyRecord(
        "principal:alice", "device-key-1", 1, public, "admin-enrollment",
    ))
    proof = PrincipalProofAuthority(registry, audience="noryx7-gateway")
    challenge = proof.issue_challenge(
        key_id="device-key-1", key_version=1, method="POST",
        target=target, body=b'{"client_id":"browser-1"}',
        session_client_id=client_id,
    )
    return private, proof, challenge, registry


def test_authenticated_session_consumes_ed25519_proof_and_preserves_request_bindings(monkeypatch):
    now = 2_000_000_000
    monkeypatch.setattr("gateway.auth.time.time", lambda: now)
    private, proof, challenge, registry = _proof_authority(monkeypatch, now=now)
    sessions = authority()
    token = sessions.issue_authenticated(
        proof, challenge_id=challenge.challenge_id,
        signature=private.sign(challenge.statement), client_id="browser-1",
        request_body=b'{"client_id":"browser-1"}',
    )
    claims = sessions.verify(token)

    assert claims["identity_kind"] == "authenticated_user_principal"
    assert claims["principal_id"] == "principal:alice"
    assert claims["key_id"] == "device-key-1"
    assert claims["key_version"] == 1
    assert claims["challenge_id"] == challenge.challenge_id
    assert claims["request_method"] == "POST"
    assert claims["request_target"] == "/v1/session"
    assert claims["request_body_sha256"] == challenge.body_sha256
    assert claims["proof_expires_at"] == challenge.expires_at
    assert claims["exp"] == challenge.expires_at
    with pytest.raises(PermissionError, match="unknown_or_replayed"):
        proof.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )
    proof.close()
    registry.close()


def test_authenticated_session_rejects_untrusted_or_wrong_authority():
    with pytest.raises(SessionError, match="principal_proof_authority_required"):
        authority().issue_authenticated(
            object(), challenge_id="challenge-1", signature=b"x" * 64,
            client_id="browser-1", request_body=b'{"client_id":"browser-1"}',
        )


def test_authenticated_session_rejects_client_label_substitution(monkeypatch):
    now = 2_000_000_000
    monkeypatch.setattr("gateway.auth.time.time", lambda: now)
    private, proof, challenge, registry = _proof_authority(monkeypatch, now=now)
    with pytest.raises(SessionError, match="request_binding_mismatch"):
        authority().issue_authenticated(
            proof, challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
            client_id="browser-substitute", request_body=b'{"client_id":"browser-1"}',
        )
    with pytest.raises(PermissionError, match="unknown_or_replayed"):
        proof.verify_and_consume(
            challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement),
        )
    proof.close()
    registry.close()


def test_authenticated_session_rejects_wrong_request_target(monkeypatch):
    now = 2_000_000_000
    monkeypatch.setattr("gateway.auth.time.time", lambda: now)
    private, proof, challenge, registry = _proof_authority(
        monkeypatch, now=now, target="/v1/execute",
    )
    with pytest.raises(SessionError, match="request_binding_mismatch"):
        authority().issue_authenticated(
            proof, challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement), client_id="browser-1",
            request_body=b'{"client_id":"browser-1"}',
        )
    proof.close()
    registry.close()


def test_authenticated_session_rejects_expired_proof(monkeypatch):
    now = 2_000_000_000
    private, proof, challenge, registry = _proof_authority(monkeypatch, now=now)
    monkeypatch.setattr("gateway.principal_proof.time.time", lambda: challenge.expires_at)
    with pytest.raises(PermissionError, match="principal_challenge_expired"):
        authority().issue_authenticated(
            proof, challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement), client_id="browser-1",
            request_body=b'{"client_id":"browser-1"}',
        )
    proof.close()
    registry.close()


def test_authenticated_session_rejects_invalid_signature(monkeypatch):
    now = 2_000_000_000
    _, proof, challenge, registry = _proof_authority(monkeypatch, now=now)
    with pytest.raises(PermissionError, match="principal_proof_invalid"):
        authority().issue_authenticated(
            proof, challenge_id=challenge.challenge_id,
            signature=b"x" * 64, client_id="browser-1",
            request_body=b'{"client_id":"browser-1"}',
        )
    proof.close()
    registry.close()


def test_authenticated_session_rejects_body_different_from_signed_digest(monkeypatch):
    now = 2_000_000_000
    monkeypatch.setattr("gateway.auth.time.time", lambda: now)
    private, proof, challenge, registry = _proof_authority(monkeypatch, now=now)
    with pytest.raises(SessionError, match="request_binding_mismatch"):
        authority().issue_authenticated(
            proof, challenge_id=challenge.challenge_id,
            signature=private.sign(challenge.statement), client_id="browser-1",
            request_body=b'{"client_id":"attacker"}',
        )
    proof.close()
    registry.close()


def test_gateway_proof_authority_disables_legacy_bootstrap_session(tmp_path):
    from types import SimpleNamespace

    from gateway.principal_proof import PrincipalKeyRegistry, PrincipalProofAuthority
    from gateway.server import NoryxGateway

    registry_path = str(tmp_path / "principal-proof.sqlite")
    registry = PrincipalKeyRegistry(sqlite_path=registry_path)
    proof = PrincipalProofAuthority(
        registry,
        audience="noryx7-gateway",
        sqlite_path=registry_path,
    )
    gateway = NoryxGateway(
        runtime_adapter=SimpleNamespace(protected_profile_enabled=False),
        bootstrap_token="bootstrap-secret",
        signing_secret="session-signing-secret",
        principal_proof_authority=proof,
    )
    try:
        with pytest.raises(SessionError, match="authenticated_session_proof_required"):
            gateway.create_session(
                bootstrap_token="bootstrap-secret",
                client_id="legacy-browser",
            )
    finally:
        proof.close()
        registry.close()


def test_gateway_protected_runtime_cannot_start_without_durable_proof_authority():
    from types import SimpleNamespace

    from gateway.server import NoryxGateway

    with pytest.raises(ValueError, match="principal_proof_authority_required_for_protected_profile"):
        NoryxGateway(
            runtime_adapter=SimpleNamespace(protected_profile_enabled=True),
            bootstrap_token="bootstrap-secret",
            signing_secret="session-signing-secret",
        )
