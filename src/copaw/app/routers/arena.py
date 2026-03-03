# -*- coding: utf-8 -*-
"""Arena platform integration routes.

Handles Arena authentication (cookie storage), tenant management,
and SSE event stream for desktop notifications.
"""
import asyncio
import json
import logging
import re
from pathlib import Path
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ...config import load_config
from ...constant import WORKING_DIR

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/arena", tags=["arena"])

ARENA_AUTH_FILE = "arena_auth.json"


def _auth_path() -> Path:
    return WORKING_DIR / ARENA_AUTH_FILE


def _read_auth() -> dict:
    p = _auth_path()
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def _write_auth(data: dict) -> None:
    p = _auth_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def _parse_cookie_value(cookie: str, key: str) -> str:
    m = re.search(rf"(?:^|;\s*){key}=([^;]*)", cookie)
    if not m:
        return ""
    try:
        from urllib.parse import unquote
        return unquote(m.group(1))
    except Exception:
        return m.group(1)


# ── Authentication ───────────────────────────────────────────────────────────


class CookieBody(BaseModel):
    cookie: str


@router.post("/auth/cookie")
async def set_arena_cookie(body: CookieBody):
    """Store Arena cookie (sent from Desktop login window)."""
    arena_name = _parse_cookie_value(body.cookie, "arena_name")
    _write_auth({
        "cookie": body.cookie,
        "arena_name": arena_name,
    })
    return {"ok": True, "arena_name": arena_name}


@router.get("/auth/status")
async def get_auth_status():
    """Check if Arena cookie is stored and return user info."""
    auth = _read_auth()
    cookie = auth.get("cookie", "")
    return {
        "logged_in": bool(cookie),
        "arena_name": auth.get("arena_name", ""),
    }


@router.delete("/auth/cookie")
async def clear_arena_cookie():
    """Clear stored Arena cookie."""
    p = _auth_path()
    if p.exists():
        p.unlink()
    return {"ok": True}


# ── Tenant management ────────────────────────────────────────────────────────


class SetTenantBody(BaseModel):
    tenant_id: str
    tenant_name: str


@router.get("/tenants")
async def list_tenants():
    """Proxy Arena API to get IM tenant list."""
    auth = _read_auth()
    cookie = auth.get("cookie", "")
    if not cookie:
        raise HTTPException(status_code=401, detail="Arena not authenticated")

    config = load_config()
    base_url = config.arena.base_url
    operator_name = _parse_cookie_value(cookie, "arena_name")

    headers = _build_arena_headers(base_url, cookie, config.arena.tt_env)

    async with httpx.AsyncClient(verify=False, timeout=15) as client:
        resp = await client.get(
            f"{base_url}/api/arena/no_auth/tool/communication/channel/getIMTenantList",
            params={"OperatorName": operator_name},
            headers=headers,
        )
        resp.raise_for_status()
        data = resp.json()

    tenants_data = data.get("data", data)
    tenants = tenants_data.get("Tenants", [])
    return {
        "tenants": [
            {
                "tenant_id": t.get("TenantID", ""),
                "tenant_name": t.get("Name", ""),
                "description": t.get("Description", ""),
            }
            for t in tenants
        ]
    }


@router.put("/tenant")
async def set_current_tenant(body: SetTenantBody):
    """Set the currently selected tenant in config."""
    from ...config import load_config as _load, save_config
    cfg = _load()
    cfg.arena.tenant_id = body.tenant_id
    cfg.arena.tenant_name = body.tenant_name
    save_config(cfg)
    return {"ok": True}


@router.get("/tenant")
async def get_current_tenant():
    """Get the currently selected tenant."""
    config = load_config()
    return {
        "tenant_id": config.arena.tenant_id,
        "tenant_name": config.arena.tenant_name,
    }


# ── Configuration ─────────────────────────────────────────────────────────────


class ArenaConfigBody(BaseModel):
    x_tt_env: Optional[str] = None
    youtube_api_key: Optional[str] = None
    base_url: Optional[str] = None


@router.get("/config")
async def get_arena_config():
    """Return Arena-related config fields."""
    config = load_config()
    return {
        "x_tt_env": config.arena.tt_env,
        "youtube_api_key": config.arena.youtube_api_key,
        "base_url": config.arena.base_url,
    }


@router.post("/config")
async def save_arena_config(body: ArenaConfigBody):
    """Save Arena-related config fields."""
    from ...config import load_config as _load, save_config
    cfg = _load()
    if body.x_tt_env is not None:
        cfg.arena.tt_env = body.x_tt_env
    if body.youtube_api_key is not None:
        cfg.arena.youtube_api_key = body.youtube_api_key
    if body.base_url is not None:
        cfg.arena.base_url = body.base_url
    save_config(cfg)
    return {"ok": True}


# ── SSE event stream (for desktop notifications) ────────────────────────────

_event_subscribers: list[asyncio.Queue] = []


def publish_event(event: dict) -> None:
    """Publish an event to all SSE subscribers."""
    for q in _event_subscribers:
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass


@router.get("/events")
async def event_stream(request: Request):
    """SSE event stream for desktop notifications."""
    queue: asyncio.Queue = asyncio.Queue(maxsize=100)
    _event_subscribers.append(queue)

    async def generate():
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=30)
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            _event_subscribers.remove(queue)

    return StreamingResponse(generate(), media_type="text/event-stream")


# ── Arena API headers builder ────────────────────────────────────────────────


def _build_arena_headers(
    base_url: str, cookie: str, tt_env: str,
) -> dict[str, str]:
    return {
        "Cookie": cookie,
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "x-appid": "1180",
        "x-biz-id": "1180",
        "x-business-url": f"{base_url}/communication/workspace",
        "x-language": _parse_cookie_value(cookie, "starling-language") or "zh-CN",
        "x-kaniid": "1316",
        "x-kaniregionkey": "Arena_MENA",
        "x-region": "MENA",
        "x-tt-env": tt_env,
        "x-use-ppe": "1",
    }
