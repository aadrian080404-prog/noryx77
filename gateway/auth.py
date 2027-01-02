from __future__ import annotations

import base64
import hashlib
import hmac
import hashlib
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

    def issue_authenticated(
        self, proof_authority, *, challenge_id: str, signature: bytes,
        client_id: str, request_body: bytes,
    ) -> str:
        """Consume an Ed25519 request proof before issuing a user session.

        The caller cannot supply an AuthenticatedPrincipal object: the
        PrincipalProofAuthority is invoked here so claims are derived from a
        consumed, currently authorized one-time challenge.
        """
        from .principal_proof import PrincipalProofAuthority

        if type(proof_authority) is not PrincipalProofAuthority:
            raise SessionError("principal_proof_authority_required")
        if type(client_id) is not str or not client_id.strip():
            raise SessionError("client_identity_required")
        if type(request_body) is not bytes:
            raise SessionError("session_request_body_invalid")
        principal = proof_authority.verify_and_consume(
            challenge_id=challenge_id, signature=signature,
        )
        if (
            not principal.is_well_formed()
            or principal.session_client_id != client_id
            or principal.method != "POST"
            or principal.target != "/v1/session"
            or principal.audience != "noryx7-gateway"
            or hashlib.sha256(request_body).hexdigest() != principal.body_sha256
        ):
            raise SessionError("authenticated_principal_request_binding_mismatch")
        now = int(time.time())
        if now < principal.authenticated_at or now >= principal.expires_at:
            raise SessionError("authenticated_principal_expired")
        expires_at = min(now + self._ttl, principal.expires_at)
        payload = {
            "client_id": client_id,
            "identity_kind": "authenticated_user_principal",
            "principal_id": principal.principal_id,
            "key_id": principal.key_id,
            "key_version": principal.key_version,
            "challenge_id": principal.challenge_id,
            "audience": principal.audience,
            "authenticated_at": principal.authenticated_at,
            "request_method": principal.method,
            "request_target": principal.target,
            "request_body_sha256": principal.body_sha256,
            "proof_issued_at": principal.issued_at,
            "proof_expires_at": principal.expires_at,
            "exp": expires_at,
            "nonce": secrets.token_urlsafe(18),
        }
        encoded = self._b64(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        )
        return encoded + "." + self._sign(encoded)

    def verify(self, token: str) -> dict:
        if type(token) is not str or "." not in token:
            raise SessionError("session_token_required")

        encoded, signature = token.split(".", 1)
        if not hmac.compare_digest(signature, self._sign(encoded)):
            raise SessionError("session_token_invalid")

        try:
            payload = json.loads(self._unb64(encoded).decode("utf-8"))
        except Exception as exc:
            raise SessionError("session_token_malformed") from exc
        if type(payload) is not dict:
            raise SessionError("session_token_malformed")

        identity_kind = payload.get("identity_kind")
        if identity_kind == "untrusted_client_label":
            expected = {"client_id", "identity_kind", "exp", "nonce"}
            if set(payload) != expected:
                raise SessionError("session_token_malformed")
            client_id = payload.get("client_id")
            nonce = payload.get("nonce")
            exp = payload.get("exp")
            if (
                type(client_id) is not str or not client_id.strip()
                or type(nonce) is not str or not nonce
                or type(exp) is not int
            ):
                raise SessionError("session_token_malformed")
        elif identity_kind == "authenticated_user_principal":
            expected = {
                "client_id", "identity_kind", "principal_id", "key_id",
                "key_version", "challenge_id", "audience", "authenticated_at",
                "request_method", "request_target", "request_body_sha256",
                "proof_issued_at", "proof_expires_at", "exp", "nonce",
            }
            if set(payload) != expected:
                raise SessionError("session_token_malformed")
            text_fields = (
                "client_id", "principal_id", "key_id", "challenge_id",
                "audience", "request_method", "request_target",
                "request_body_sha256", "nonce",
            )
            if any(type(payload.get(field)) is not str or not payload[field] for field in text_fields):
                raise SessionError("session_token_malformed")
            integer_fields = (
                "key_version", "authenticated_at", "proof_issued_at",
                "proof_expires_at", "exp",
            )
            if any(type(payload.get(field)) is not int for field in integer_fields):
                raise SessionError("session_token_malformed")
            if (
                payload["key_version"] <= 0
                or payload["request_method"] != "POST"
                or payload["request_target"] != "/v1/session"
                or payload["audience"] != "noryx7-gateway"
                or len(payload["request_body_sha256"]) != 64
                or any(char not in "0123456789abcdef" for char in payload["request_body_sha256"])
                or payload["proof_expires_at"] <= payload["proof_issued_at"]
                or not payload["proof_issued_at"] <= payload["authenticated_at"] < payload["proof_expires_at"]
                or payload["exp"] > payload["proof_expires_at"]
            ):
                raise SessionError("session_token_malformed")
        else:
            raise SessionError("session_token_malformed")

        exp = payload["exp"]
        if exp <= int(time.time()):
            raise SessionError("session_token_expired")
        return payload
