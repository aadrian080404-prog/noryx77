from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time


class SessionError(PermissionError):
    pass


class SessionAuthority:
    """Fail-closed bootstrap + short-lived browser session authority."""

    def __init__(
        self,
        *,
        bootstrap_token: str,
        signing_secret: str,
        ttl_seconds: int = 3600,
    ):
        if (
            type(bootstrap_token) is not str or not bootstrap_token
            or type(signing_secret) is not str or not signing_secret
        ):
            raise ValueError("gateway_auth_secrets_required")
        if type(ttl_seconds) is not int:
            raise ValueError("invalid_session_ttl")
        if ttl_seconds <= 0:
            raise ValueError("invalid_session_ttl")
        self._bootstrap = bootstrap_token
        self._secret = signing_secret.encode("utf-8")
        self._ttl = ttl_seconds

    @staticmethod
    def _b64(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")

    @staticmethod
    def _unb64(value: str) -> bytes:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

    def _sign(self, payload: str) -> str:
        return self._b64(
            hmac.new(
                self._secret,
                payload.encode("utf-8"),
                hashlib.sha256,
            ).digest()
        )

    def issue(self, presented_bootstrap: str, client_id: str) -> str:
        if type(presented_bootstrap) is not str or not hmac.compare_digest(
            presented_bootstrap,
            self._bootstrap,
        ):
            raise SessionError("bootstrap_auth_failed")

        if type(client_id) is not str or not client_id.strip():
            raise SessionError("client_identity_required")

        payload = {
            "client_id": client_id,
            "identity_kind": "untrusted_client_label",
            "exp": int(time.time()) + self._ttl,
            "nonce": secrets.token_urlsafe(18),
        }

        encoded = self._b64(
            json.dumps(
                payload,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )

        return encoded + "." + self._sign(encoded)

    def verify(self, token: str) -> dict:
        if type(token) is not str or "." not in token:
            raise SessionError("session_token_required")

        encoded, signature = token.split(".", 1)

        if not hmac.compare_digest(
            signature,
            self._sign(encoded),
        ):
            raise SessionError("session_token_invalid")

        try:
            payload = json.loads(self._unb64(encoded).decode("utf-8"))
        except Exception as exc:
            raise SessionError("session_token_malformed") from exc

        if not isinstance(payload, dict):
            raise SessionError("session_token_malformed")

        if set(payload) != {"client_id", "identity_kind", "exp", "nonce"}:
            raise SessionError("session_token_malformed")

        exp = payload.get("exp")
        client_id = payload.get("client_id")
        nonce = payload.get("nonce")
        identity_kind = payload.get("identity_kind")
        if type(identity_kind) is not str or identity_kind != "untrusted_client_label":
            raise SessionError("session_token_malformed")
        if type(exp) is not int:
            raise SessionError("session_token_malformed")
        if type(client_id) is not str or not client_id.strip():
            raise SessionError("session_identity_invalid")
        if type(nonce) is not str or not nonce:
            raise SessionError("session_token_malformed")
        if exp <= int(time.time()):
            raise SessionError("session_token_expired")

        return payload
