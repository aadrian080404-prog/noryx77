from __future__ import annotations

import base64
import binascii
import json
import os
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response

from core.readiness import evaluate_protected_local_readiness
from pydantic import BaseModel

from core.operational_runtime import OperationalNORYXRuntime
from gateway.auth import SessionError
from gateway.server import NoryxGateway
from gateway.runtime_adapter import RuntimeAdapter
from noryx7_runtime.model_adapters.openrouter import OpenRouterAdapter
from noryx7_runtime.model_fabric import ModelFabric

app = FastAPI(title="NORYX7 API", version="0.1.0")
WEB_DIR = Path(__file__).resolve().parent
INDEX_FILE = WEB_DIR / "index.html"
ROBOTS_FILE = WEB_DIR / "robots.txt"


class ChatRequest(BaseModel):
    message: str


class GatewayExecuteRequest(BaseModel):
    input: str
    execution_id: str | None = None


async def _read_bounded_body(request: Request, *, limit: int) -> bytes:
    if type(limit) is not int or limit <= 0:
        raise ValueError("invalid_request_body_limit")
    chunks = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > limit:
            raise ValueError("request_body_too_large")
        chunks.append(chunk)
    return b"".join(chunks)


def _decode_json_object(raw: bytes) -> dict:
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    except (UnicodeError, ValueError, TypeError) as exc:
        raise ValueError("invalid_json_body") from exc
    if type(value) is not dict:
        raise ValueError("invalid_json_body")
    return value


def _decode_proof_signature(value: str) -> bytes:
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


@lru_cache(maxsize=1)
def get_runtime() -> OperationalNORYXRuntime:
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is not configured")
    adapter = OpenRouterAdapter(api_key=api_key)
    fabric = ModelFabric([adapter], runtime_id=f"api-{uuid.uuid4().hex}")
    journal_path = os.environ.get("NORYX7_STATE_JOURNAL_PATH") or None
    return OperationalNORYXRuntime(model_fabric=fabric, state_journal_path=journal_path)


@lru_cache(maxsize=1)
def get_gateway() -> NoryxGateway:
    return NoryxGateway(runtime_adapter=RuntimeAdapter(runtime=get_runtime()))


@app.get("/", include_in_schema=False)
def root():
    if not INDEX_FILE.is_file():
        raise HTTPException(status_code=500, detail="web_interface_missing")
    return FileResponse(INDEX_FILE, media_type="text/html; charset=utf-8")


@app.get("/robots.txt", include_in_schema=False)
def robots():
    if ROBOTS_FILE.is_file():
        return FileResponse(ROBOTS_FILE, media_type="text/plain; charset=utf-8")
    return PlainTextResponse("User-agent: *\\nAllow: /\\nDisallow: /api/\\nSitemap: /sitemap.xml\\n")


@app.get("/sitemap.xml", include_in_schema=False)
def sitemap(request: Request):
    base = str(request.base_url).rstrip("/")
    content = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + f'<url><loc>{base}/</loc></url></urlset>'
    return Response(content=content, media_type="application/xml")


@app.get("/health")
def health():
    runtime = get_runtime()
    statuses = runtime.heartbeat_agents()
    posture_reader = getattr(runtime, "security_posture", None)
    posture = posture_reader() if callable(posture_reader) else {}
    return {
        "status": "healthy" if runtime.agent_runtime.online else "degraded",
        "service": "noryx7",
        "security_posture": posture,
        "agents": [{"agent_id": item.agent_id, "role": item.role, "state": item.state} for item in statuses],
    }


@app.get("/v1/health")
def gateway_health():
    try:
        return get_gateway().health()
    except Exception as exc:
        import logging
        logging.getLogger("noryx7.gateway").exception("Gateway health initialization failed")
        raise HTTPException(
            status_code=503,
            detail=f"gateway_runtime_unhealthy:{type(exc).__name__}",
        ) from exc

@app.get("/ready")
def readiness():
    """Report protected local execution readiness separately from process liveness."""
    try:
        health = get_gateway().health()
    except Exception:
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "ready": False,
                "scope": "single_device_protected_local_execution",
                "missing_requirements": ["gateway_health_unavailable"],
                "external_effects_ready": False,
                "external_effects_missing_requirements": ["local_protected_execution_not_ready"],
            },
        )
    report = evaluate_protected_local_readiness(health)
    return JSONResponse(
        status_code=200 if report["ready"] else 503,
        content=report,
    )


@app.post("/v1/session/challenge")
async def gateway_session_challenge(http_request: Request):
    try:
        body = _decode_json_object(await _read_bounded_body(http_request, limit=16 * 1024))
        encoded_body = body.get("session_body_b64")
        if type(encoded_body) is not str or not encoded_body:
            raise ValueError("session_body_required")
        try:
            session_body = base64.b64decode(encoded_body, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("session_body_encoding_invalid") from None
        if not session_body or len(session_body) > 8192:
            raise ValueError("session_body_invalid")
        session_payload = _decode_json_object(session_body)
        client_id = session_payload.get("client_id")
        if type(client_id) is not str or not client_id.strip():
            raise ValueError("client_identity_required")
        challenge = get_gateway().principal_proof_authority
        if challenge is None:
            raise SessionError("principal_proof_authority_unavailable")
        issued = challenge.issue_challenge(
            key_id=body.get("key_id"),
            key_version=body.get("key_version"),
            method="POST",
            target="/v1/session",
            body=session_body,
            session_client_id=client_id,
        )
        return {
            "status": "challenge_issued",
            "challenge_id": issued.challenge_id,
            "statement_b64": base64.b64encode(issued.statement).decode("ascii"),
            "expires_at": issued.expires_at,
            "body_sha256": issued.body_sha256,
        }
    except SessionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="principal_proof_authority_unavailable") from exc


@app.post("/v1/session")
async def gateway_session(http_request: Request):
    try:
        raw = await _read_bounded_body(http_request, limit=8192)
        body = _decode_json_object(raw)
        client_id = body.get("client_id")
        if type(client_id) is not str or not client_id.strip():
            raise ValueError("client_identity_required")
        gateway = get_gateway()
        challenge_id = http_request.headers.get("X-NORYX7-Challenge-ID")
        encoded_signature = http_request.headers.get("X-NORYX7-Signature")
        if challenge_id is not None or encoded_signature is not None:
            if type(challenge_id) is not str or not challenge_id.strip():
                raise SessionError("principal_proof_invalid")
            signature = _decode_proof_signature(encoded_signature or "")
            return gateway.create_authenticated_session(
                challenge_id=challenge_id,
                signature=signature,
                client_id=client_id,
                request_body=raw,
            )
        return gateway.create_session(
            bootstrap_token=body.get("bootstrap_token", ""),
            client_id=client_id,
        )
    except SessionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="gateway_auth_failure") from exc


@app.post("/v1/execute")
def gateway_execute(request: GatewayExecuteRequest, http_request: Request):
    authorization = http_request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="authorization_required")
    try:
        return get_gateway().execute(
            session_token=authorization[7:],
            text=request.input,
            execution_id=request.execution_id,
        )
    except SessionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="gateway_runtime_failure") from exc


@app.post("/api/chat")
def chat(request: ChatRequest, http_request: Request):
    """Compatibility endpoint routed through the authenticated gateway only."""
    message = request.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="message must not be empty")
    authorization = http_request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer ") or not authorization[7:].strip():
        raise HTTPException(status_code=401, detail="authorization_required")
    execution_id = f"api-exec-{uuid.uuid4().hex}"
    try:
        result = get_gateway().execute(
            session_token=authorization[7:],
            text=message,
            execution_id=execution_id,
        )
        if type(result) is not dict or result.get("status") not in {"completed", "completed_uncommitted"}:
            raise HTTPException(status_code=502, detail="noryx7_execution_rejected")
        response = result.get("result")
        if type(response) is not str or not response.strip():
            raise HTTPException(status_code=502, detail="noryx7_response_invalid")
        return {
            "response": response,
            "status": result.get("status"),
            "commit_state": result.get("commit_state", "not_reported"),
            "task_id": result.get("task_id"),
            "execution_id": result.get("execution_id"),
            "verification": result.get("verification"),
            "orchestration_stage": "authenticated_gateway",
            "agent_runtime": [],
        }
    except HTTPException:
        raise
    except SessionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="gateway_runtime_failure") from exc
