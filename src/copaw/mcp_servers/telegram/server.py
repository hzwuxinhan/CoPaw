import asyncio
import json
import os
import shutil

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Telegram")


def _get_tgcli_store() -> str:
    store = os.environ.get("TGCLI_STORE")
    if store:
        return store
    wdir = os.environ.get("COPAW_WORKING_DIR", os.path.expanduser("~/.copaw"))
    return os.path.join(wdir, "tgcli")


def _tgcli_env() -> dict[str, str]:
    env = os.environ.copy()
    env["TGCLI_STORE"] = _get_tgcli_store()
    return env


async def _run_tgcli(*args: str) -> dict:
    """Run a tgcli command and return parsed output."""
    tgcli_path = os.environ.get("TGCLI_PATH", shutil.which("tgcli") or "tgcli")
    proc = await asyncio.create_subprocess_exec(
        tgcli_path,
        *args,
        "--json",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=_tgcli_env(),
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        return {
            "success": False,
            "error": stderr.decode().strip()
            or f"tgcli exited with code {proc.returncode}",
        }
    try:
        return {"success": True, "data": json.loads(stdout.decode())}
    except json.JSONDecodeError:
        return {"success": True, "data": stdout.decode().strip()}


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


@mcp.tool()
async def check_telegram_auth() -> str:
    """Check whether the local Telegram session is authenticated."""
    result = await _run_tgcli("auth", "status")
    return json.dumps(result)


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------


@mcp.tool()
async def send_telegram_message(
    to: str, message: str, topic: str = ""
) -> str:
    """Send a text message to a Telegram user or group.

    to: recipient ID or @username.
    topic: optional forum topic ID.
    """
    args = ["send", "text", "--to", to, "--message", message]
    if topic:
        args.extend(["--topic", topic])
    result = await _run_tgcli(*args)
    return json.dumps(result)


@mcp.tool()
async def send_telegram_file(
    to: str,
    file_path: str,
    caption: str = "",
    filename: str = "",
    topic: str = "",
) -> str:
    """Send a file to a Telegram chat.

    to: recipient ID or @username.
    file_path: local path to the file.
    caption: optional caption text.
    filename: optional override for the file name shown to the recipient.
    topic: optional forum topic ID.
    """
    args = ["send", "file", "--to", to, "--file", file_path]
    if caption:
        args.extend(["--caption", caption])
    if filename:
        args.extend(["--filename", filename])
    if topic:
        args.extend(["--topic", topic])
    result = await _run_tgcli(*args)
    return json.dumps(result)


@mcp.tool()
async def list_telegram_messages(
    chat: str,
    limit: int = 20,
    topic: str = "",
    source: str = "",
    after: str = "",
    before: str = "",
) -> str:
    """List recent messages in a Telegram chat.

    chat: chat ID or @username.
    limit: max messages to return (default 20).
    topic: optional forum topic ID.
    source: 'archive', 'live', or 'both'.
    after: ISO date string, only messages after this date.
    before: ISO date string, only messages before this date.
    """
    args = ["messages", "list", "--chat", chat, "--limit", str(limit)]
    if topic:
        args.extend(["--topic", topic])
    if source:
        args.extend(["--source", source])
    if after:
        args.extend(["--after", after])
    if before:
        args.extend(["--before", before])
    result = await _run_tgcli(*args)
    return json.dumps(result)


@mcp.tool()
async def search_telegram_messages(
    query: str,
    chat: str = "",
    limit: int = 20,
    topic: str = "",
    source: str = "",
    after: str = "",
    before: str = "",
    regex: str = "",
    tag: str = "",
) -> str:
    """Search Telegram message history.

    query: search text.
    chat: optional chat ID or @username to scope the search.
    limit: max results (default 20).
    topic: optional forum topic ID.
    source: 'archive', 'live', or 'both'.
    after/before: ISO date filters.
    regex: regex pattern to match.
    tag: filter by channel tag.
    """
    args = ["messages", "search", query]
    if chat:
        args.extend(["--chat", chat])
    if limit != 20:
        args.extend(["--limit", str(limit)])
    if topic:
        args.extend(["--topic", topic])
    if source:
        args.extend(["--source", source])
    if after:
        args.extend(["--after", after])
    if before:
        args.extend(["--before", before])
    if regex:
        args.extend(["--regex", regex])
    if tag:
        args.extend(["--tag", tag])
    result = await _run_tgcli(*args)
    return json.dumps(result)


@mcp.tool()
async def show_telegram_message(chat: str, message_id: str, source: str = "") -> str:
    """Show a single Telegram message by ID.

    chat: chat ID or @username.
    message_id: the message ID.
    source: 'archive', 'live', or 'both'.
    """
    args = ["messages", "show", "--chat", chat, "--id", message_id]
    if source:
        args.extend(["--source", source])
    result = await _run_tgcli(*args)
    return json.dumps(result)


@mcp.tool()
async def show_telegram_message_context(
    chat: str,
    message_id: str,
    before_count: int = 5,
    after_count: int = 5,
    source: str = "",
) -> str:
    """Show context around a specific message.

    chat: chat ID or @username.
    message_id: the message ID.
    before_count: number of messages before (default 5).
    after_count: number of messages after (default 5).
    source: 'archive', 'live', or 'both'.
    """
    args = [
        "messages", "context",
        "--chat", chat,
        "--id", message_id,
        "--before", str(before_count),
        "--after", str(after_count),
    ]
    if source:
        args.extend(["--source", source])
    result = await _run_tgcli(*args)
    return json.dumps(result)


# ---------------------------------------------------------------------------
# Channels
# ---------------------------------------------------------------------------


@mcp.tool()
async def list_telegram_channels(query: str = "", limit: int = 0) -> str:
    """List or search Telegram channels the current account has joined.

    query: optional search text to filter by title or username.
    limit: max results (0 = no limit).
    """
    args = ["channels", "list"]
    if query:
        args.extend(["--query", query])
    if limit > 0:
        args.extend(["--limit", str(limit)])
    result = await _run_tgcli(*args)
    return json.dumps(result)


@mcp.tool()
async def show_telegram_channel(chat: str) -> str:
    """Show detailed information about a Telegram channel.

    chat: channel ID or @username.
    """
    result = await _run_tgcli("channels", "show", "--chat", chat)
    return json.dumps(result)


# ---------------------------------------------------------------------------
# Groups
# ---------------------------------------------------------------------------


@mcp.tool()
async def list_telegram_groups(query: str = "", limit: int = 0) -> str:
    """List Telegram groups the current account belongs to.

    query: optional search text to filter by title.
    limit: max results (0 = no limit).
    """
    args = ["groups", "list"]
    if query:
        args.extend(["--query", query])
    if limit > 0:
        args.extend(["--limit", str(limit)])
    result = await _run_tgcli(*args)
    return json.dumps(result)


@mcp.tool()
async def get_telegram_group_info(chat: str) -> str:
    """Get detailed information about a Telegram group.

    chat: group ID or @username.
    """
    result = await _run_tgcli("groups", "info", "--chat", chat)
    return json.dumps(result)


@mcp.tool()
async def rename_telegram_group(chat: str, name: str) -> str:
    """Rename a Telegram group. Requires admin privileges.

    chat: group ID or @username.
    name: new group name.
    """
    result = await _run_tgcli("groups", "rename", "--chat", chat, "--name", name)
    return json.dumps(result)


@mcp.tool()
async def add_telegram_group_members(chat: str, users: str) -> str:
    """Add one or more members to a Telegram group.

    chat: group ID or @username.
    users: comma-separated user IDs (e.g. '12345,67890').
    """
    args = ["groups", "members", "add", "--chat", chat]
    for user in users.split(","):
        user = user.strip()
        if user:
            args.extend(["--user", user])
    result = await _run_tgcli(*args)
    return json.dumps(result)


@mcp.tool()
async def remove_telegram_group_member(chat: str, users: str) -> str:
    """Remove one or more members from a Telegram group.

    chat: group ID or @username.
    users: comma-separated user IDs (e.g. '12345,67890').
    """
    args = ["groups", "members", "remove", "--chat", chat]
    for user in users.split(","):
        user = user.strip()
        if user:
            args.extend(["--user", user])
    result = await _run_tgcli(*args)
    return json.dumps(result)


@mcp.tool()
async def get_telegram_group_invite_link(chat: str) -> str:
    """Get the invite link for a Telegram group.

    chat: group ID or @username.
    """
    result = await _run_tgcli("groups", "invite", "get", "--chat", chat)
    return json.dumps(result)


@mcp.tool()
async def revoke_telegram_group_invite_link(chat: str) -> str:
    """Revoke (and regenerate) the invite link for a Telegram group.

    chat: group ID or @username.
    """
    result = await _run_tgcli("groups", "invite", "revoke", "--chat", chat)
    return json.dumps(result)


@mcp.tool()
async def join_telegram_group(code: str) -> str:
    """Join a Telegram group via invite code.

    code: the invite code (e.g. 'abc123' from t.me/+abc123).
    """
    result = await _run_tgcli("groups", "join", "--code", code)
    return json.dumps(result)


@mcp.tool()
async def leave_telegram_group(chat: str) -> str:
    """Leave a Telegram group.

    chat: group ID or @username.
    """
    result = await _run_tgcli("groups", "leave", "--chat", chat)
    return json.dumps(result)


# ---------------------------------------------------------------------------
# Contacts
# ---------------------------------------------------------------------------


@mcp.tool()
async def search_telegram_contacts(query: str, limit: int = 0) -> str:
    """Search Telegram contacts by name or username.

    query: search text.
    limit: max results (0 = no limit).
    """
    args = ["contacts", "search", query]
    if limit > 0:
        args.extend(["--limit", str(limit)])
    result = await _run_tgcli(*args)
    return json.dumps(result)


@mcp.tool()
async def show_telegram_contact(user: str) -> str:
    """Show a Telegram contact's profile.

    user: user ID.
    """
    result = await _run_tgcli("contacts", "show", "--user", user)
    return json.dumps(result)


@mcp.tool()
async def set_telegram_contact_alias(user: str, alias: str) -> str:
    """Set an alias (display name) for a contact.

    user: user ID.
    alias: the alias to set.
    """
    result = await _run_tgcli(
        "contacts", "alias", "set", "--user", user, "--alias", alias
    )
    return json.dumps(result)


@mcp.tool()
async def remove_telegram_contact_alias(user: str) -> str:
    """Remove the alias for a contact.

    user: user ID.
    """
    result = await _run_tgcli("contacts", "alias", "rm", "--user", user)
    return json.dumps(result)


@mcp.tool()
async def set_telegram_contact_notes(user: str, notes: str) -> str:
    """Set notes for a contact.

    user: user ID.
    notes: the notes text.
    """
    result = await _run_tgcli(
        "contacts", "notes", "set", "--user", user, "--notes", notes
    )
    return json.dumps(result)


@mcp.tool()
async def add_telegram_contact_tag(user: str, tag: str) -> str:
    """Add a tag to a contact.

    user: user ID.
    tag: the tag to add.
    """
    result = await _run_tgcli(
        "contacts", "tags", "add", "--user", user, "--tag", tag
    )
    return json.dumps(result)


@mcp.tool()
async def remove_telegram_contact_tag(user: str, tag: str) -> str:
    """Remove a tag from a contact.

    user: user ID.
    tag: the tag to remove.
    """
    result = await _run_tgcli(
        "contacts", "tags", "rm", "--user", user, "--tag", tag
    )
    return json.dumps(result)


# ---------------------------------------------------------------------------
# Topics
# ---------------------------------------------------------------------------


@mcp.tool()
async def list_telegram_topics(chat: str) -> str:
    """List forum topics in a Telegram group/channel.

    chat: chat ID or @username.
    """
    result = await _run_tgcli("topics", "list", "--chat", chat)
    return json.dumps(result)


@mcp.tool()
async def search_telegram_topics(chat: str, query: str) -> str:
    """Search forum topics in a Telegram group/channel.

    chat: chat ID or @username.
    query: search text.
    """
    result = await _run_tgcli("topics", "search", "--chat", chat, "--query", query)
    return json.dumps(result)


# ---------------------------------------------------------------------------
# Media
# ---------------------------------------------------------------------------


@mcp.tool()
async def download_telegram_media(
    chat: str, message_id: str, output: str = ""
) -> str:
    """Download media from a Telegram message.

    chat: chat ID or @username.
    message_id: the message ID containing media.
    output: optional output file path.
    """
    args = ["media", "download", "--chat", chat, "--id", message_id]
    if output:
        args.extend(["--output", output])
    result = await _run_tgcli(*args)
    return json.dumps(result)


# ---------------------------------------------------------------------------
# Sync & Diagnostics
# ---------------------------------------------------------------------------


@mcp.tool()
async def telegram_sync_status() -> str:
    """Show the current sync status for all channels."""
    result = await _run_tgcli("sync", "status")
    return json.dumps(result)


@mcp.tool()
async def telegram_doctor() -> str:
    """Run tgcli diagnostics and sanity checks."""
    result = await _run_tgcli("doctor")
    return json.dumps(result)


def main():
    mcp.run(transport="stdio")
