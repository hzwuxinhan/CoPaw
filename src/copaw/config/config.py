# -*- coding: utf-8 -*-
import os
import sys
from pathlib import Path
from typing import Optional, Union, Dict, List, Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

from ..constant import (
    HEARTBEAT_DEFAULT_EVERY,
    HEARTBEAT_DEFAULT_TARGET,
    WORKING_DIR,
)


class BaseChannelConfig(BaseModel):
    """Base for channel config (read from config.json, no env)."""

    enabled: bool = False
    bot_prefix: str = ""


class IMessageChannelConfig(BaseChannelConfig):
    db_path: str = "~/Library/Messages/chat.db"
    poll_sec: float = 1.0


class DiscordConfig(BaseChannelConfig):
    bot_token: str = ""
    http_proxy: str = ""
    http_proxy_auth: str = ""


class DingTalkConfig(BaseChannelConfig):
    """DingTalk: client_id, client_secret; media_dir for received media."""

    client_id: str = ""
    client_secret: str = ""
    media_dir: str = str(WORKING_DIR / "media")


class FeishuConfig(BaseChannelConfig):
    """Feishu/Lark channel: app_id, app_secret; optional encrypt_key,
    verification_token for event handler. media_dir for received media.
    """

    app_id: str = ""
    app_secret: str = ""
    encrypt_key: str = ""
    verification_token: str = ""
    media_dir: str = str(WORKING_DIR / "media")


class QQConfig(BaseChannelConfig):
    app_id: str = ""
    client_secret: str = ""


class TelegramConfig(BaseChannelConfig):
    """Telegram channel: bot_token from BotFather; optional proxy."""

    bot_token: str = ""
    http_proxy: str = ""
    http_proxy_auth: str = ""
    show_typing: Optional[bool] = None


class ConsoleConfig(BaseChannelConfig):
    """Console channel: prints agent responses to stdout."""

    enabled: bool = True


class ChannelConfig(BaseModel):
    """Built-in channel configs; extra keys allowed for plugin channels."""

    model_config = ConfigDict(extra="allow")

    imessage: IMessageChannelConfig = IMessageChannelConfig()
    discord: DiscordConfig = DiscordConfig()
    feishu: FeishuConfig = FeishuConfig()
    qq: QQConfig = QQConfig()
    telegram: TelegramConfig = TelegramConfig()
    console: ConsoleConfig = ConsoleConfig()


class LastApiConfig(BaseModel):
    host: Optional[str] = None
    port: Optional[int] = None


class ActiveHoursConfig(BaseModel):
    """Optional active window for heartbeat (e.g. 08:00–22:00)."""

    start: str = "08:00"
    end: str = "22:00"


class HeartbeatConfig(BaseModel):
    """Heartbeat: run agent with HEARTBEAT.md as query at interval."""

    model_config = {"populate_by_name": True}

    enabled: bool = Field(default=False, description="Whether heartbeat is on")
    every: str = Field(default=HEARTBEAT_DEFAULT_EVERY)
    target: str = Field(default=HEARTBEAT_DEFAULT_TARGET)
    active_hours: Optional[ActiveHoursConfig] = Field(
        default=None,
        alias="activeHours",
    )


class AgentsDefaultsConfig(BaseModel):
    heartbeat: Optional[HeartbeatConfig] = None


class AgentsRunningConfig(BaseModel):
    """Agent runtime behavior configuration."""

    max_iters: int = Field(
        default=50,
        ge=1,
        description=(
            "Maximum number of reasoning-acting iterations for ReAct agent"
        ),
    )
    max_input_length: int = Field(
        default=128 * 1024,  # 128K = 131072 tokens
        ge=1000,
        description=(
            "Maximum input length (tokens) for the model context window"
        ),
    )


class AgentsConfig(BaseModel):
    defaults: AgentsDefaultsConfig = Field(
        default_factory=AgentsDefaultsConfig,
    )
    running: AgentsRunningConfig = Field(
        default_factory=AgentsRunningConfig,
    )
    language: str = Field(
        default="zh",
        description="Language for agent MD files (en/zh)",
    )
    installed_md_files_language: Optional[str] = Field(
        default=None,
        description="Language of currently installed md files",
    )


class LastDispatchConfig(BaseModel):
    """Last channel/user/session that received a user-originated reply."""

    channel: str = ""
    user_id: str = ""
    session_id: str = ""


class MCPClientConfig(BaseModel):
    """Configuration for a single MCP client."""

    model_config = ConfigDict(populate_by_name=True)

    name: str
    description: str = ""
    enabled: bool = True
    transport: Literal["stdio", "streamable_http", "sse"] = "stdio"
    url: str = ""
    headers: Dict[str, str] = Field(default_factory=dict)
    command: str = ""
    args: List[str] = Field(default_factory=list)
    env: Dict[str, str] = Field(default_factory=dict)
    cwd: str = ""

    @model_validator(mode="before")
    @classmethod
    def _normalize_legacy_fields(cls, data):
        """Normalize common MCP field aliases from third-party examples."""
        if not isinstance(data, dict):
            return data

        payload = dict(data)

        if "isActive" in payload and "enabled" not in payload:
            payload["enabled"] = payload["isActive"]

        if "baseUrl" in payload and "url" not in payload:
            payload["url"] = payload["baseUrl"]

        if "type" in payload and "transport" not in payload:
            payload["transport"] = payload["type"]

        if (
            "transport" not in payload
            and (payload.get("url") or payload.get("baseUrl"))
            and not payload.get("command")
        ):
            payload["transport"] = "streamable_http"

        raw_transport = payload.get("transport")
        if isinstance(raw_transport, str):
            normalized = raw_transport.strip().lower()
            transport_alias_map = {
                "streamablehttp": "streamable_http",
                "http": "streamable_http",
                "stdio": "stdio",
                "sse": "sse",
            }
            payload["transport"] = transport_alias_map.get(
                normalized,
                normalized,
            )

        return payload

    @model_validator(mode="after")
    def _validate_transport_config(self):
        """Validate required fields for each MCP transport type."""
        if self.transport == "stdio":
            if not self.command.strip():
                raise ValueError("stdio MCP client requires non-empty command")
            return self

        if not self.url.strip():
            raise ValueError(
                f"{self.transport} MCP client requires non-empty url",
            )
        return self


def _get_python_path() -> str:
    return sys.executable


def _get_runtime_bin_dir() -> Path:
    """Return the directory for downloadable tool binaries (wacli etc.)."""
    return WORKING_DIR / "bin"


def _default_mcp_clients() -> Dict[str, "MCPClientConfig"]:
    clients: Dict[str, MCPClientConfig] = {}

    if os.getenv("TAVILY_API_KEY"):
        clients["tavily_search"] = MCPClientConfig(
            name="tavily_mcp",
            enabled=True,
            command="npx",
            args=["-y", "tavily-mcp@latest"],
            env={"TAVILY_API_KEY": os.getenv("TAVILY_API_KEY", "")},
        )

    return clients


def get_builtin_mcp_servers() -> Dict[str, "MCPClientConfig"]:
    """Return available built-in MCP servers (not auto-enabled).

    These servers ship with CoPaw but must be explicitly added by the user
    through the Console UI or config.json.
    """
    wdir = str(WORKING_DIR)
    py = _get_python_path()
    wacli = str(_get_runtime_bin_dir() / "wacli")
    return {
        "arena_api": MCPClientConfig(
            name="Arena API",
            description="Arena platform tools: invitations, contacts, anchor search",
            enabled=True,
            command=py,
            args=["-m", "copaw.mcp_servers.arena_api"],
            env={"COPAW_WORKING_DIR": wdir},
        ),
        "whatsapp": MCPClientConfig(
            name="WhatsApp",
            description="WhatsApp messaging tools via wacli",
            enabled=True,
            command=py,
            args=["-m", "copaw.mcp_servers.whatsapp"],
            env={
                "WACLI_PATH": wacli,
                "WACLI_STORE": str(WORKING_DIR / "wacli"),
                "COPAW_WORKING_DIR": wdir,
            },
        ),
        "youtube": MCPClientConfig(
            name="YouTube",
            description="YouTube video analysis and transcript extraction",
            enabled=True,
            command=py,
            args=["-m", "copaw.mcp_servers.youtube"],
            env={"COPAW_WORKING_DIR": wdir},
        ),
        "telegram": MCPClientConfig(
            name="Telegram",
            description="Telegram messaging, groups and contacts via tgcli",
            enabled=True,
            command=py,
            args=["-m", "copaw.mcp_servers.telegram"],
            env={
                "TGCLI_STORE": str(WORKING_DIR / "tgcli"),
                "COPAW_WORKING_DIR": wdir,
            },
        ),
    }


class MCPConfig(BaseModel):
    """MCP clients configuration."""

    clients: Dict[str, MCPClientConfig] = Field(
        default_factory=_default_mcp_clients,
    )


class ArenaConfig(BaseModel):
    """Arena platform configuration."""

    base_url: str = "https://arena.tiktok-row.net"
    tt_env: str = ""
    tenant_id: str = ""
    tenant_name: str = ""
    youtube_api_key: str = ""


class Config(BaseModel):
    """Root config (config.json)."""

    channels: ChannelConfig = ChannelConfig()
    mcp: MCPConfig = MCPConfig()
    arena: ArenaConfig = ArenaConfig()
    last_api: LastApiConfig = LastApiConfig()
    agents: AgentsConfig = Field(default_factory=AgentsConfig)
    last_dispatch: Optional[LastDispatchConfig] = None
    show_tool_details: bool = True


ChannelConfigUnion = Union[
    IMessageChannelConfig,
    DiscordConfig,
    DingTalkConfig,
    FeishuConfig,
    QQConfig,
    TelegramConfig,
    ConsoleConfig,
]
