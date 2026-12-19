from __future__ import annotations

import os
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, Response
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


class GatewaySessionRequest(BaseModel):
    bootstrap_token: str
    client_id: str


class GatewayExecuteRequest(BaseModel):
    input: str
    execution_id: str | None = None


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
    return PlainTextResponse("User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: /sitemap.xml\n")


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


@app.post("/v1/session")
def gateway_session(request: GatewaySessionRequest):
    try:
        return get_gateway().create_session(
            bootstrap_token=request.bootstrap_token,
            client_id=request.client_id,
        )
    except SessionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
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
