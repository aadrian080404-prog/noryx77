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
