from __future__ import annotations

import base64
import binascii
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from core.contracts import AuthenticatedUserPrincipal

from .auth import SessionAuthority, SessionError
from .runtime_adapter import RuntimeAdapter


class NoryxGateway:
    """HTTP API boundary. Production deployment must terminate TLS."""

    def __init__(
        self,
        *,
        runtime_adapter: RuntimeAdapter | None = None,
        bootstrap_token: str | None = None,
        signing_secret: str | None = None,
        principal_proof_authority=None,
    ):
        bootstrap_token = bootstrap_token if bootstrap_token is not None else os.environ.get("NORYX_GATEWAY_BOOTSTRAP_TOKEN", "")
        signing_secret = signing_secret if signing_secret is not None else os.environ.get("NORYX_GATEWAY_SIGNING_SECRET", "")
        self.auth = SessionAuthority(bootstrap_token=bootstrap_token, signing_secret=signing_secret)
        self.runtime = runtime_adapter if runtime_adapter is not None else RuntimeAdapter()
        if principal_proof_authority is not None:
            from .principal_proof import PrincipalProofAuthority
            if (
                type(principal_proof_authority) is not PrincipalProofAuthority
                or not principal_proof_authority.durable
            ):
                raise ValueError("durable_principal_proof_authority_required")
        protected_profile_enabled = getattr(self.runtime, "protected_profile_enabled", None)
        if principal_proof_authority is not None and (
            type(protected_profile_enabled) is not bool
            or protected_profile_enabled is not True
        ):
            raise ValueError("protected_worker_envelope_runtime_required")
        if protected_profile_enabled is True and principal_proof_authority is None:
            raise ValueError("principal_proof_authority_required_for_protected_profile")
        self.principal_proof_authority = principal_proof_authority

    def health(self) -> dict:
        runtime = self.runtime.runtime
        statuses = runtime.heartbeat_agents()
        posture_reader = getattr(runtime, "security_posture", None)
        posture = posture_reader() if callable(posture_reader) else {}
        proof_authority_durable = (
            self.principal_proof_authority is not None
            and getattr(self.principal_proof_authority, "durable", False) is True
        )
        protected_profile_enabled = (
            getattr(self.runtime, "protected_profile_enabled", False) is True
            and proof_authority_durable
        )
        return {
            "status": "ok",
            "service": "noryx7-gateway",
            "runtime": "connected",
            "auth": "enabled",
            "identity_mode": (
                "proof_bound_principal"
                if self.principal_proof_authority is not None
                else "untrusted_client_label"
            ),
            "principal_proof_authority_configured": self.principal_proof_authority is not None,
            "principal_proof_authority_durable": proof_authority_durable,
            "protected_profile_enabled": protected_profile_enabled,
            "security_status": "protected" if protected_profile_enabled else "unprotected",
            "security_posture": posture,
            "agents": [
                {"agent_id": item.agent_id, "role": item.role, "state": item.state}
                for item in statuses
            ],
        }

    def create_session(self, *, bootstrap_token: str, client_id: str) -> dict:
        if self.principal_proof_authority is not None:
            raise SessionError("authenticated_session_proof_required")
        if getattr(self.runtime, "protected_profile_enabled", False) is True:
            raise SessionError("principal_proof_authority_unavailable")
        token = self.auth.issue(bootstrap_token, client_id)
        return {"status": "session_issued", "client_id": client_id, "identity_kind": "untrusted_client_label", "session_token": token}

    def create_authenticated_session(
        self, *, challenge_id: str, signature: bytes,
        client_id: str, request_body: bytes,
    ) -> dict:
        if self.principal_proof_authority is None:
            raise SessionError("principal_proof_authority_unavailable")
        token = self.auth.issue_authenticated(
            self.principal_proof_authority,
            challenge_id=challenge_id,
            signature=signature,
            client_id=client_id,
            request_body=request_body,
        )
        return {
            "status": "session_issued",
            "client_id": client_id,
            "identity_kind": "authenticated_user_principal",
            "authenticated": True,
            "session_token": token,
        }

    def execute(self, *, session_token: str, text: str, execution_id: str | None = None) -> dict:
        identity = self.auth.verify(session_token)
        if (
            getattr(self.runtime, "protected_profile_enabled", False) is True
            and identity["identity_kind"] != "authenticated_user_principal"
        ):
            raise SessionError("authenticated_session_proof_required")
        if identity["identity_kind"] == "authenticated_user_principal":
            if self.principal_proof_authority is None:
                raise SessionError("principal_proof_authority_unavailable")
            try:
                with self.principal_proof_authority.active_principal_lease(
                    principal_id=identity["principal_id"],
                    key_id=identity["key_id"],
                    key_version=identity["key_version"],
                ):
                    user_principal = AuthenticatedUserPrincipal._from_verified_gateway_session(
                        principal_id=identity["principal_id"],
                        key_id=identity["key_id"],
                        key_version=identity["key_version"],
                        challenge_id=identity["challenge_id"],
                        audience=identity["audience"],
                        session_client_id=identity["client_id"],
                        method=identity["request_method"],
                        target=identity["request_target"],
                        body_sha256=identity["request_body_sha256"],
                        issued_at=identity["proof_issued_at"],
                        expires_at=identity["proof_expires_at"],
                    )
                    if not user_principal.is_well_formed():
                        raise SessionError("authenticated_principal_claims_malformed")
                    return self.runtime.execute(
                        client_id=identity["client_id"], text=text,
                        execution_id=execution_id,
                        user_principal=user_principal,
                    )
            except PermissionError as exc:
                if str(exc) in {
                    "principal_key_not_active",
                    "principal_session_key_binding_mismatch",
                }:
                    raise SessionError("authenticated_principal_revoked") from exc
                raise
        return self.runtime.execute(client_id=identity["client_id"], text=text, execution_id=execution_id)

    def handler_class(self):
        gateway = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "NORYX7Gateway/1"

            def _json(self, status: int, payload: dict):
                data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def _raw_body(self) -> bytes:
                try:
                    raw_length = self.headers.get("Content-Length", "")
                    if not raw_length or not raw_length.isascii() or not raw_length.isdecimal():
                        raise ValueError("invalid_json_body")
                    length = int(raw_length)
                    if length <= 0 or length > 16384:
                        raise ValueError("invalid_json_body")
                    data = self.rfile.read(length)
                    if len(data) != length:
                        raise ValueError("invalid_json_body")
                    return data
                except ValueError:
                    raise
                except Exception as exc:
                    raise ValueError("invalid_json_body") from exc

            @staticmethod
            def _decode_json(raw: bytes) -> dict:
                def unique_object(pairs):
                    result = {}
                    for key, value in pairs:
                        if key in result:
                            raise ValueError("duplicate_json_key")
                        result[key] = value
                    return result

                def reject_constant(_value):
                    raise ValueError("non_finite_json_number")

                try:
                    body = json.loads(
                        raw.decode("utf-8"),
                        object_pairs_hook=unique_object,
                        parse_constant=reject_constant,
                    )
                    if type(body) is not dict:
                        raise ValueError("invalid_json_body")
                    return body
                except (UnicodeError, ValueError, TypeError) as exc:
                    if str(exc) == "invalid_json_body":
                        raise
                    raise ValueError("invalid_json_body") from exc

            @staticmethod
            def _decode_signature(value: str) -> bytes:
                if type(value) is not str or not value or any(
                    char not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
                    for char in value
                ):
                    raise SessionError("principal_proof_invalid")
                try:
                    decoded = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
                except (ValueError, binascii.Error):
                    raise SessionError("principal_proof_invalid") from None
                if base64.urlsafe_b64encode(decoded).decode("ascii").rstrip("=") != value:
                    raise SessionError("principal_proof_invalid")
                return decoded

            def do_GET(self):
                if self.path == "/v1/health":
                    try:
                        self._json(200, gateway.health())
                    except Exception:
                        self._json(503, {"status": "degraded", "service": "noryx7-gateway"})
                    return
                self._json(404, {"status": "rejected", "reason": "not_found"})

            def do_POST(self):
                try:
                    raw = self._raw_body()
                    body = self._decode_json(raw)

                    if self.path == "/v1/session/challenge":
                        authority = gateway.principal_proof_authority
                        if authority is None:
                            raise SessionError("principal_proof_authority_unavailable")
                        encoded_body = body.get("session_body_b64")
                        if type(encoded_body) is not str or not encoded_body:
                            raise ValueError("session_body_required")
                        try:
                            session_body = base64.b64decode(encoded_body, validate=True)
                        except (ValueError, binascii.Error):
                            raise ValueError("session_body_encoding_invalid") from None
                        if not session_body or len(session_body) > 8192:
                            raise ValueError("session_body_invalid")
                        session_payload = self._decode_json(session_body)
                        client_id = session_payload.get("client_id")
                        if type(client_id) is not str or not client_id.strip():
                            raise ValueError("client_identity_required")
                        key_id = body.get("key_id")
                        key_version = body.get("key_version")
                        challenge = authority.issue_challenge(
                            key_id=key_id,
                            key_version=key_version,
                            method="POST",
                            target="/v1/session",
                            body=session_body,
                            session_client_id=client_id,
                        )
                        self._json(200, {
                            "status": "challenge_issued",
                            "challenge_id": challenge.challenge_id,
                            "statement_b64": base64.b64encode(challenge.statement).decode("ascii"),
                            "expires_at": challenge.expires_at,
                            "body_sha256": challenge.body_sha256,
                        })
                        return

                    if self.path == "/v1/session":
                        if gateway.principal_proof_authority is not None:
                            challenge_id = self.headers.get("X-NORYX7-Challenge-ID", "")
                            signature = self._decode_signature(
                                self.headers.get("X-NORYX7-Signature", ""),
                            )
                            result = gateway.create_authenticated_session(
                                challenge_id=challenge_id,
                                signature=signature,
                                client_id=body.get("client_id"),
                                request_body=raw,
                            )
                        else:
                            result = gateway.create_session(
                                bootstrap_token=body.get("bootstrap_token", ""),
                                client_id=body.get("client_id", ""),
                            )
                        self._json(200, result)
                        return

                    if self.path == "/v1/execute":
                        authorization = self.headers.get("Authorization", "")
                        if not authorization.startswith("Bearer "):
                            raise SessionError("authorization_required")
                        result = gateway.execute(
                            session_token=authorization[7:],
                            text=body.get("input", ""),
                            execution_id=body.get("execution_id"),
                        )
                        self._json(200, result)
                        return

                    self._json(404, {"status": "rejected", "reason": "not_found"})
                except SessionError as exc:
                    self._json(401, {"status": "rejected", "reason": str(exc)})
                except ValueError as exc:
                    self._json(400, {"status": "rejected", "reason": str(exc)})
                except PermissionError as exc:
                    self._json(403, {"status": "rejected", "reason": str(exc)})
                except Exception:
                    self._json(500, {"status": "rejected", "reason": "gateway_runtime_failure"})

            def log_message(self, *_args):
                return

        return Handler

    def serve(self, *, host: str = "127.0.0.1", port: int = 8787):
        server = ThreadingHTTPServer((host, port), self.handler_class())
        print(f"NORYX7 Gateway listening on {host}:{port}")
        server.serve_forever()
