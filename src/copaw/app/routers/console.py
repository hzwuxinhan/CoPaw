# -*- coding: utf-8 -*-
"""Console API: push messages and file uploads for the console channel."""

from __future__ import annotations

import re
import tempfile
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, UploadFile, File


router = APIRouter(prefix="/console", tags=["console"])

_MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MB
_SAFE_FILENAME_RE = re.compile(r"[^\w\-. ]", re.ASCII)


def _uploads_dir() -> Path:
    d = Path(tempfile.gettempdir()) / "copaw_uploads"
    d.mkdir(parents=True, exist_ok=True)
    return d


@router.get("/push-messages")
async def get_push_messages(
    session_id: str | None = Query(None, description="Optional session id"),
):
    """
    Return pending push messages. Without session_id: recent messages
    (all sessions, last 60s), not consumed so every tab sees them.
    """
    from ..console_push_store import get_recent, take

    if session_id:
        messages = await take(session_id)
    else:
        messages = await get_recent()
    return {"messages": messages}


@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Save an uploaded file and return a ``file://`` URL the agent can read."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    data = await file.read()
    if len(data) > _MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File too large (max {_MAX_UPLOAD_BYTES // (1024 * 1024)} MB)",
        )

    safe_name = _SAFE_FILENAME_RE.sub("_", file.filename.split("/")[-1].split("\\")[-1])
    if not safe_name:
        safe_name = "upload"
    dest_name = f"{int(time.time() * 1000)}_{safe_name}"
    dest = _uploads_dir() / dest_name
    dest.write_bytes(data)

    return {
        "file_url": dest.as_uri(),
        "file_name": safe_name,
        "file_size": len(data),
    }
