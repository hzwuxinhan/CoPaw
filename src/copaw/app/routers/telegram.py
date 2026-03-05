# -*- coding: utf-8 -*-
"""Telegram authentication routes.

Manages tgcli installation and multi-step phone-number-based
authentication for the Telegram MCP integration.
"""

import asyncio
import json
import logging
import os
import shutil
from pathlib import Path
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from ...constant import WORKING_DIR

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/telegram", tags=["telegram"])

_auth_lock = asyncio.Lock()
_auth_proc: Optional[asyncio.subprocess.Process] = None


def _get_tgcli_path() -> str:
    """Locate the tgcli binary."""
    found = shutil.which("tgcli")
    if found:
        return found
    return "tgcli"


def _get_tgcli_store() -> str:
    return str(WORKING_DIR / "tgcli")


def _tgcli_env() -> dict[str, str]:
    env = os.environ.copy()
    env["TGCLI_STORE"] = _get_tgcli_store()
    return env


async def _run_tgcli(*args: str, timeout: float = 30.0) -> dict:
    """Run a tgcli command and return parsed output."""
    tgcli = _get_tgcli_path()
    try:
        proc = await asyncio.create_subprocess_exec(
            tgcli, *args, "--json",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=_tgcli_env(),
        )
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=timeout
        )
    except asyncio.TimeoutError:
        return {"success": False, "error": "tgcli command timed out"}
    except FileNotFoundError:
        return {"success": False, "error": "tgcli not found"}

    if proc.returncode != 0:
        return {
            "success": False,
            "error": stderr.decode().strip()
            or stdout.decode().strip()
            or f"tgcli exited with code {proc.returncode}",
        }
    try:
        parsed = json.loads(stdout.decode())
        if isinstance(parsed, dict) and "success" in parsed:
            return parsed
        return {"success": True, "data": parsed}
    except json.JSONDecodeError:
        return {"success": True, "data": stdout.decode().strip()}


def _clear_stale_lock() -> None:
    """Remove the tgcli LOCK file if the owning process is no longer alive."""
    lock_path = Path(_get_tgcli_store()) / "LOCK"
    if not lock_path.exists():
        return
    try:
        data = json.loads(lock_path.read_text())
        pid = data.get("pid")
        if pid is not None:
            try:
                os.kill(pid, 0)
                return  # process is still alive, don't remove
            except OSError:
                pass  # process is gone
        lock_path.unlink(missing_ok=True)
        logger.info("Removed stale tgcli LOCK (pid=%s)", pid)
    except Exception:
        lock_path.unlink(missing_ok=True)
        logger.info("Removed unparseable tgcli LOCK file")


async def ensure_tgcli() -> None:
    """Install tgcli via npm if not already available."""
    if shutil.which("tgcli"):
        return
    from ..tools_installer import _install_tgcli
    await _install_tgcli()


# ---------------------------------------------------------------------------
# Auth endpoints
# ---------------------------------------------------------------------------


class TelegramAuthStartRequest(BaseModel):
    phone: str
    api_id: str
    api_hash: str


class TelegramCodeRequest(BaseModel):
    code: str


class TelegramPasswordRequest(BaseModel):
    password: str


@router.get("/auth/status")
async def get_telegram_auth_status():
    """Check Telegram authentication status."""
    installed = shutil.which("tgcli") is not None
    if not installed:
        return {
            "authenticated": False,
            "tgcli_installed": False,
            "server_running": False,
        }

    _clear_stale_lock()

    auth_result = await _run_tgcli("auth", "status")
    auth_data = auth_result.get("data", {})
    authenticated = (
        isinstance(auth_data, dict) and auth_data.get("authenticated", False)
    )

    return {
        "authenticated": authenticated,
        "tgcli_installed": True,
        "server_running": True,
    }


@router.post("/auth/start")
async def start_telegram_auth(req: TelegramAuthStartRequest):
    """Configure API credentials and start the auth flow.

    We pipe the phone number to stdin so tgcli can send the verification code.
    """
    global _auth_proc

    if _auth_lock.locked():
        return {"success": False, "error": "Another auth session is in progress"}

    async with _auth_lock:
        _clear_stale_lock()

        await _run_tgcli("config", "set", "apiId", req.api_id)
        await _run_tgcli("config", "set", "apiHash", req.api_hash)

        try:
            tgcli = _get_tgcli_path()
            proc = await asyncio.create_subprocess_exec(
                tgcli, "auth",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env=_tgcli_env(),
            )
            _auth_proc = proc

            proc.stdin.write(f"{req.phone}\n".encode())
            await proc.stdin.drain()

            output = ""
            try:
                while True:
                    raw = await asyncio.wait_for(
                        proc.stdout.readline(), timeout=15.0
                    )
                    if not raw:
                        break
                    line = raw.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    output += line + "\n"
                    logger.info("tgcli auth: %s", line)

                    lower = line.lower()
                    if "code" in lower or "verification" in lower:
                        return {
                            "success": True,
                            "step": "waiting_code",
                            "message": "Verification code sent",
                        }
                    if "password" in lower or "2fa" in lower:
                        return {
                            "success": True,
                            "step": "waiting_password",
                            "message": "Two-factor password required",
                        }
                    if "error" in lower or "locked" in lower:
                        _cleanup_auth_proc()
                        return {"success": False, "error": line}
            except asyncio.TimeoutError:
                pass

            if proc.returncode is None:
                return {
                    "success": True,
                    "step": "waiting_code",
                    "message": "Verification code sent",
                }

            check = await _run_tgcli("auth", "status")
            check_data = check.get("data", {})
            if isinstance(check_data, dict) and check_data.get("authenticated"):
                return {"success": True, "step": "authenticated"}

            return {
                "success": False,
                "error": output.strip() or "Authentication failed",
            }

        except Exception as exc:
            logger.exception("Telegram auth start failed")
            _cleanup_auth_proc()
            return {"success": False, "error": str(exc)}


@router.post("/auth/code")
async def submit_telegram_code(req: TelegramCodeRequest):
    """Submit the verification code received via SMS/Telegram."""
    global _auth_proc

    if _auth_proc is None or _auth_proc.returncode is not None:
        return {"success": False, "error": "No active auth session"}

    try:
        _auth_proc.stdin.write(f"{req.code}\n".encode())
        await _auth_proc.stdin.drain()

        output = ""
        try:
            while True:
                raw = await asyncio.wait_for(
                    _auth_proc.stdout.readline(), timeout=15.0
                )
                if not raw:
                    break
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                output += line + "\n"
                logger.info("tgcli auth: %s", line)

                lower = line.lower()
                if "password" in lower or "2fa" in lower:
                    return {
                        "success": True,
                        "step": "waiting_password",
                        "message": "Two-factor authentication required",
                    }
        except asyncio.TimeoutError:
            pass

        if _auth_proc.returncode is None:
            try:
                await asyncio.wait_for(_auth_proc.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                pass

        _cleanup_auth_proc()

        check = await _run_tgcli("auth", "status")
        check_data = check.get("data", {})
        if isinstance(check_data, dict) and check_data.get("authenticated"):
            return {"success": True, "step": "authenticated"}

        return {
            "success": False,
            "error": output.strip() or "Code verification failed",
        }
    except Exception as exc:
        logger.exception("Telegram code submission failed")
        _cleanup_auth_proc()
        return {"success": False, "error": str(exc)}


@router.post("/auth/password")
async def submit_telegram_password(req: TelegramPasswordRequest):
    """Submit the two-factor authentication password."""
    global _auth_proc

    if _auth_proc is None or _auth_proc.returncode is not None:
        return {"success": False, "error": "No active auth session"}

    try:
        _auth_proc.stdin.write(f"{req.password}\n".encode())
        await _auth_proc.stdin.drain()

        try:
            await asyncio.wait_for(_auth_proc.wait(), timeout=15.0)
        except asyncio.TimeoutError:
            pass

        _cleanup_auth_proc()

        check = await _run_tgcli("auth", "status")
        check_data = check.get("data", {})
        if isinstance(check_data, dict) and check_data.get("authenticated"):
            return {"success": True, "step": "authenticated"}

        return {"success": False, "error": "Password verification failed"}
    except Exception as exc:
        logger.exception("Telegram password submission failed")
        _cleanup_auth_proc()
        return {"success": False, "error": str(exc)}


@router.post("/auth/logout")
async def telegram_logout():
    """Logout from Telegram (invalidate tgcli session)."""
    result = await _run_tgcli("auth", "logout")
    return {"ok": result.get("success", False)}


def _cleanup_auth_proc() -> None:
    """Terminate any lingering auth process."""
    global _auth_proc
    if _auth_proc is not None and _auth_proc.returncode is None:
        try:
            _auth_proc.terminate()
        except ProcessLookupError:
            pass
    _auth_proc = None
