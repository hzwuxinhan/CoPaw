# -*- coding: utf-8 -*-
"""WhatsApp authentication routes.

Provides QR-based auth via wacli CLI, streaming QR codes as parsed
binary matrices over SSE for the console UI to render.
"""
import asyncio
import io
import json
import logging
import os
import platform
import shutil
import tarfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from ...config.config import _get_runtime_bin_dir
from ...constant import WORKING_DIR

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/whatsapp", tags=["whatsapp"])

_auth_lock = asyncio.Lock()
_auth_proc: Optional[asyncio.subprocess.Process] = None

FULL = "\u2588"  # █
UPPER = "\u2580"  # ▀
LOWER = "\u2584"  # ▄


def _get_wacli_store() -> str:
    return str(WORKING_DIR / "wacli")


def _get_wacli_path() -> str:
    env_path = os.environ.get("WACLI_PATH")
    if env_path and os.path.isfile(env_path):
        return env_path
    runtime = _get_runtime_bin_dir() / "wacli"
    if runtime.is_file():
        return str(runtime)
    found = shutil.which("wacli")
    if found:
        return found
    return str(runtime)


def _parse_qr_lines(lines: list[str]) -> Optional[dict]:
    """Parse wacli terminal QR art into a boolean matrix.

    wacli renders QR with inverted colors (█ = white/quiet zone).
    We invert during parsing so that True = dark QR module.
    """
    qr_lines: list[str] = []
    in_qr = False
    for line in lines:
        stripped = line.rstrip()
        if not stripped:
            if in_qr:
                break
            continue
        if FULL in stripped or UPPER in stripped or LOWER in stripped:
            in_qr = True
            qr_lines.append(stripped)
        elif in_qr:
            break

    if not qr_lines:
        return None

    max_width = max(len(line) for line in qr_lines)
    matrix: list[list[bool]] = []

    for line in qr_lines:
        top_row: list[bool] = []
        bottom_row: list[bool] = []
        for ch in line:
            if ch == FULL:
                top_row.append(False)
                bottom_row.append(False)
            elif ch == UPPER:
                top_row.append(False)
                bottom_row.append(True)
            elif ch == LOWER:
                top_row.append(True)
                bottom_row.append(False)
            else:
                top_row.append(True)
                bottom_row.append(True)
        # Pad to uniform width
        while len(top_row) < max_width:
            top_row.append(False)
        while len(bottom_row) < max_width:
            bottom_row.append(False)
        matrix.append(top_row)
        matrix.append(bottom_row)

    if not matrix:
        return None

    return {
        "width": len(matrix[0]),
        "height": len(matrix),
        "modules": matrix,
    }


async def _run_wacli_json(*args: str) -> dict:
    wacli = _get_wacli_path()
    proc = await asyncio.create_subprocess_exec(
        wacli, *args, "--json", "--store", _get_wacli_store(),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        return {
            "success": False,
            "error": stderr.decode().strip()
            or f"wacli exited with code {proc.returncode}",
        }
    try:
        parsed = json.loads(stdout.decode())
        if isinstance(parsed, dict) and "success" in parsed:
            return parsed
        return {"success": True, "data": parsed}
    except json.JSONDecodeError:
        return {"success": True, "data": stdout.decode().strip()}


@router.get("/auth/status")
async def get_whatsapp_auth_status():
    """Check WhatsApp authentication status via wacli."""
    wacli = _get_wacli_path()
    if not os.path.isfile(wacli):
        return {"authenticated": False, "connected": False, "wacli_installed": False}

    result = await _run_wacli_json("auth", "status")
    if not result.get("success"):
        return {"authenticated": False, "connected": False, "wacli_installed": True,
                "error": result.get("error", "")}

    data = result.get("data", {})
    return {
        "authenticated": data.get("authenticated", False),
        "connected": data.get("connected", False),
        "wacli_installed": True,
    }


@router.get("/auth/qr")
async def stream_whatsapp_qr(request: Request):
    """SSE endpoint: start wacli auth and stream QR codes as parsed matrices."""
    global _auth_proc

    if _auth_lock.locked():
        async def error_stream():
            yield 'event: error\ndata: {"error": "Another auth session is in progress"}\n\n'
        return StreamingResponse(error_stream(), media_type="text/event-stream")

    wacli = _get_wacli_path()
    if not os.path.isfile(wacli):
        async def missing_stream():
            yield 'event: error\ndata: {"error": "wacli not installed"}\n\n'
        return StreamingResponse(missing_stream(), media_type="text/event-stream")

    async def generate():
        global _auth_proc
        async with _auth_lock:
            # Check if already authenticated before starting auth flow
            pre_check = await _run_wacli_json("auth", "status")
            pre_data = pre_check.get("data", {})
            if isinstance(pre_data, dict) and pre_data.get("authenticated"):
                yield f'event: authenticated\ndata: {json.dumps({"authenticated": True})}\n\n'
                return

            logger.info("Starting wacli auth process: %s", wacli)
            proc = await asyncio.create_subprocess_exec(
                wacli, "auth", "--idle-exit", "120s",
                "--store", _get_wacli_store(),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
            _auth_proc = proc
            try:
                collected_lines: list[str] = []
                in_qr_block = False
                qr_sent = False
                keepalive_count = 0

                while True:
                    if await request.is_disconnected():
                        break

                    try:
                        raw = await asyncio.wait_for(
                            proc.stdout.readline(), timeout=2.0,
                        )
                    except asyncio.TimeoutError:
                        if collected_lines:
                            logger.info("Flushing %d collected QR lines", len(collected_lines))
                            qr = _parse_qr_lines(collected_lines)
                            if qr:
                                logger.info("Parsed QR: %dx%d", qr["width"], qr["height"])
                                yield f"event: qr\ndata: {json.dumps(qr)}\n\n"
                                qr_sent = True
                            else:
                                logger.warning("Failed to parse QR from %d lines", len(collected_lines))
                            collected_lines.clear()
                            in_qr_block = False

                        keepalive_count += 1

                        if qr_sent and keepalive_count % 3 == 0:
                            check = await _run_wacli_json("auth", "status")
                            check_data = check.get("data", {})
                            if isinstance(check_data, dict) and check_data.get("authenticated"):
                                yield f'event: authenticated\ndata: {json.dumps({"authenticated": True})}\n\n'
                                break

                        yield ": keepalive\n\n"
                        if proc.returncode is not None:
                            break
                        continue

                    if not raw:
                        break

                    line = raw.decode("utf-8", errors="replace").rstrip()
                    logger.info("wacli stdout line (%d chars): %r", len(line), line[:200])

                    has_blocks = FULL in line or UPPER in line or LOWER in line
                    if has_blocks:
                        in_qr_block = True
                        collected_lines.append(line)
                        continue

                    if in_qr_block and not has_blocks:
                        qr = _parse_qr_lines(collected_lines)
                        if qr:
                            yield f"event: qr\ndata: {json.dumps(qr)}\n\n"
                            qr_sent = True
                        collected_lines.clear()
                        in_qr_block = False

                    if line.startswith("{"):
                        try:
                            data = json.loads(line)
                            if data.get("success") and data.get("data", {}).get("authenticated"):
                                yield f'event: authenticated\ndata: {json.dumps({"authenticated": True})}\n\n'
                                break
                        except json.JSONDecodeError:
                            pass

                    if qr_sent and not in_qr_block and line:
                        check = await _run_wacli_json("auth", "status")
                        check_data = check.get("data", {})
                        if isinstance(check_data, dict) and check_data.get("authenticated"):
                            logger.info("Auth confirmed after QR scan")
                            yield f'event: authenticated\ndata: {json.dumps({"authenticated": True})}\n\n'
                            break

                # Flush any remaining QR block
                if collected_lines:
                    qr = _parse_qr_lines(collected_lines)
                    if qr:
                        yield f"event: qr\ndata: {json.dumps(qr)}\n\n"

                # Check final status
                if proc.returncode is None:
                    await asyncio.wait_for(proc.wait(), timeout=5.0)

                status = await _run_wacli_json("auth", "status")
                data = status.get("data", {})
                if isinstance(data, dict) and data.get("authenticated"):
                    yield f'event: authenticated\ndata: {json.dumps({"authenticated": True})}\n\n'
                else:
                    yield f'event: timeout\ndata: {json.dumps({"error": "Auth session ended"})}\n\n'

            except Exception as exc:
                logger.exception("WhatsApp auth stream error")
                yield f'event: error\ndata: {json.dumps({"error": str(exc)})}\n\n'
            finally:
                if proc.returncode is None:
                    try:
                        proc.terminate()
                        await asyncio.wait_for(proc.wait(), timeout=5.0)
                    except (ProcessLookupError, asyncio.TimeoutError):
                        proc.kill()
                _auth_proc = None

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/auth/logout")
async def whatsapp_logout():
    """Logout from WhatsApp (invalidate wacli session)."""
    result = await _run_wacli_json("auth", "logout")
    return {"ok": result.get("success", False)}


async def ensure_wacli(bin_dir: Optional[Path] = None) -> Path:
    """Download wacli to bin_dir if not already present. Returns binary path."""
    if bin_dir is None:
        bin_dir = _get_runtime_bin_dir()
    wacli = bin_dir / "wacli"
    if wacli.exists():
        return wacli

    version = "0.2.0"
    system = platform.system().lower()
    if system != "darwin":
        raise RuntimeError(f"wacli is only available for macOS, got {system}")

    url = f"https://github.com/steipete/wacli/releases/download/v{version}/wacli-macos-universal.tar.gz"
    logger.info("Downloading wacli v%s from %s", version, url)

    import httpx
    bin_dir.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(follow_redirects=True, timeout=120) as client:
        resp = await client.get(url)
        resp.raise_for_status()

    with tarfile.open(fileobj=io.BytesIO(resp.content), mode="r:gz") as tf:
        for member in tf.getmembers():
            if member.name.split("/")[-1] == "wacli" and member.isfile():
                with tf.extractfile(member) as src:
                    wacli.write_bytes(src.read())
                break
        else:
            raise RuntimeError("wacli binary not found inside the downloaded archive")

    wacli.chmod(0o755)
    logger.info("wacli installed to %s", wacli)
    return wacli
