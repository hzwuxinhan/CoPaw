# -*- coding: utf-8 -*-
"""Tool that queries MCP server installation and enabled status."""

import logging

from agentscope.message import TextBlock
from agentscope.tool import ToolResponse

logger = logging.getLogger(__name__)


async def list_mcp_servers() -> ToolResponse:
    """List all MCP servers and their current status.

    Returns the installation and enabled status of both built-in
    and user-configured MCP servers. Use this tool to check whether
    required MCP services (e.g. Arena API, WhatsApp, YouTube) are
    available before attempting to use their tools.

    Returns:
        `ToolResponse`:
            A formatted text listing each MCP server's name,
            description, installation status, and enabled status.
    """
    from ...config import load_config
    from ...config.config import get_builtin_mcp_servers

    try:
        config = load_config()
        installed_clients = config.mcp.clients
        builtin_servers = get_builtin_mcp_servers()
    except Exception as e:
        logger.warning("Failed to load MCP config: %s", e)
        return ToolResponse(
            content=[
                TextBlock(
                    type="text",
                    text=f"Error: Failed to load MCP configuration: {e}",
                ),
            ],
        )

    lines = []

    lines.append("## Built-in MCP Servers\n")
    for key, server_config in builtin_servers.items():
        installed = key in installed_clients
        enabled = installed_clients[key].enabled if installed else False
        if installed and enabled:
            status = "installed, enabled"
        elif installed and not enabled:
            status = "installed, DISABLED"
        else:
            status = "NOT installed"
        lines.append(
            f"- **{server_config.name}** (`{key}`): {status}"
            f"\n  {server_config.description}"
        )

    extra_clients = {
        k: v for k, v in installed_clients.items()
        if k not in builtin_servers
    }
    if extra_clients:
        lines.append("\n## Additional MCP Clients\n")
        for key, client_config in extra_clients.items():
            status = "enabled" if client_config.enabled else "DISABLED"
            desc = client_config.description or client_config.name
            lines.append(f"- **{client_config.name}** (`{key}`): {status}\n  {desc}")

    lines.append(
        "\n---\n"
        "To install or enable a built-in MCP server, "
        "go to **Settings > MCP Tools** in the Console UI. "
        "Changes take effect within a few seconds (hot-reload)."
    )

    return ToolResponse(
        content=[
            TextBlock(
                type="text",
                text="\n".join(lines),
            ),
        ],
    )
