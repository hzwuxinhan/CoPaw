# -*- coding: utf-8 -*-
"""API endpoints for managing optional skill dependencies (system tools)."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..tools_installer import get_tool_status, install_tool, get_deps_for_skill

router = APIRouter(prefix="/tools", tags=["tools"])


class InstallRequest(BaseModel):
    tool_id: str = Field(..., description="Tool identifier (e.g. 'pandoc', 'poppler')")


@router.get("/deps")
async def list_tool_deps() -> list[dict]:
    """Return installation status for all optional tool dependencies."""
    return get_tool_status()


@router.get("/deps/{skill_name}")
async def get_skill_deps(skill_name: str) -> list[dict]:
    """Return dependency status for a specific skill."""
    return get_deps_for_skill(skill_name)


@router.post("/deps/install")
async def install_tool_dep(request: InstallRequest) -> dict:
    """Download and install a tool dependency into the runtime."""
    try:
        result = await install_tool(request.tool_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    return result
