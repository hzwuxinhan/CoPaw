import asyncio
import json
import os
import shutil

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("WhatsApp")


def _get_wacli_store() -> str:
    store = os.environ.get("WACLI_STORE")
    if store:
        return store
    wdir = os.environ.get("COPAW_WORKING_DIR", os.path.expanduser("~/.copaw"))
    return os.path.join(wdir, "wacli")


async def _run_wacli(*args: str) -> dict:
    """Run a wacli command and return parsed output."""
    wacli_path = os.environ.get("WACLI_PATH", shutil.which("wacli") or "wacli")
    proc = await asyncio.create_subprocess_exec(
        wacli_path,
        *args,
        "--json",
        "--store", _get_wacli_store(),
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
        return {"success": True, "data": json.loads(stdout.decode())}
    except json.JSONDecodeError:
        return {"success": True, "data": stdout.decode().strip()}


@mcp.tool()
async def check_whatsapp_auth() -> str:
    """Check whether the local WhatsApp session is authenticated and connected."""
    result = await _run_wacli("auth", "status")
    return json.dumps(result)


@mcp.tool()
async def send_whatsapp_message(phone: str, message: str) -> str:
    """Send a text message to a WhatsApp user by phone number (e.g. '8613800138000')."""
    result = await _run_wacli("send", "text", "--to", phone, "--message", message)
    return json.dumps(result)


@mcp.tool()
async def send_whatsapp_file(phone: str, file_path: str, caption: str = "") -> str:
    """Send a file (image, document, etc.) to a WhatsApp user. Optionally include a caption."""
    args = ["send", "file", "--to", phone, "--file", file_path]
    if caption:
        args.extend(["--caption", caption])
    result = await _run_wacli(*args)
    return json.dumps(result)


@mcp.tool()
async def send_whatsapp_batch(targets_json: str, message: str) -> str:
    """Send the same text message to multiple WhatsApp users in batch.

    targets_json must be a JSON array of objects, each with at least a
    'whatsapp' field (phone number). Optional fields: 'userId', 'nickname'.
    A 3-second delay is inserted between each send to avoid rate-limiting.
    Returns a summary with per-target success/failure status.
    """
    try:
        targets = json.loads(targets_json)
    except json.JSONDecodeError as exc:
        return json.dumps({"success": False, "error": f"Invalid JSON: {exc}"})

    results = []
    for i, target in enumerate(targets):
        phone = target.get("whatsapp", "")
        if not phone:
            results.append({**target, "status": "skipped", "reason": "missing whatsapp number"})
            continue
        result = await _run_wacli("send", "text", "--to", phone, "--message", message)
        results.append({**target, "status": "ok" if result.get("success") else "failed", "detail": result})
        if i < len(targets) - 1:
            await asyncio.sleep(3)

    successes = sum(1 for r in results if r["status"] == "ok")
    failures = len(results) - successes
    return json.dumps({"success": True, "sent": successes, "failed": failures, "details": results})


@mcp.tool()
async def list_whatsapp_groups() -> str:
    """List all WhatsApp groups the current account belongs to."""
    result = await _run_wacli("groups", "list")
    return json.dumps(result)


@mcp.tool()
async def get_whatsapp_group_info(group_jid: str) -> str:
    """Get detailed information about a WhatsApp group by its JID (e.g. '120363XXX@g.us')."""
    result = await _run_wacli("groups", "info", "--jid", group_jid)
    return json.dumps(result)


@mcp.tool()
async def rename_whatsapp_group(group_jid: str, new_name: str) -> str:
    """Rename a WhatsApp group. Requires admin privileges in the group."""
    result = await _run_wacli("groups", "rename", "--jid", group_jid, "--name", new_name)
    return json.dumps(result)


@mcp.tool()
async def add_whatsapp_group_members(group_jid: str, phones: str) -> str:
    """Add one or more members to a WhatsApp group.

    phones: comma-separated phone numbers (e.g. '8613800138000,8613900139000').
    Requires admin privileges in the group.
    """
    args = ["groups", "participants", "add", "--jid", group_jid]
    for phone in phones.split(","):
        phone = phone.strip()
        if phone:
            args.extend(["--user", phone])
    result = await _run_wacli(*args)
    return json.dumps(result)


@mcp.tool()
async def remove_whatsapp_group_member(group_jid: str, phones: str) -> str:
    """Remove one or more members from a WhatsApp group.

    phones: comma-separated phone numbers (e.g. '8613800138000,8613900139000').
    Requires admin privileges in the group.
    """
    args = ["groups", "participants", "remove", "--jid", group_jid]
    for phone in phones.split(","):
        phone = phone.strip()
        if phone:
            args.extend(["--user", phone])
    result = await _run_wacli(*args)
    return json.dumps(result)


@mcp.tool()
async def send_whatsapp_group_message(group_jid: str, message: str) -> str:
    """Send a text message to a WhatsApp group by its JID."""
    result = await _run_wacli("send", "text", "--to", group_jid, "--message", message)
    return json.dumps(result)


@mcp.tool()
async def search_whatsapp_messages(query: str, chat_jid: str = "") -> str:
    """Search WhatsApp message history for a given query string.

    Optionally scope the search to a specific chat by providing chat_jid.
    """
    args = ["messages", "search", query]
    if chat_jid:
        args.extend(["--chat", chat_jid])
    result = await _run_wacli(*args)
    return json.dumps(result)


def main():
    mcp.run(transport="stdio")
