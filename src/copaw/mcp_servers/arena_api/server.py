import json
import logging
import os
import time

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Arena API")

logger = logging.getLogger(__name__)

WORKING_DIR = os.environ.get("COPAW_WORKING_DIR", os.path.expanduser("~/.copaw"))


def _load_context() -> tuple[str, str, str, str, dict[str, str]] | str:
    auth_path = os.path.join(WORKING_DIR, "arena_auth.json")
    config_path = os.path.join(WORKING_DIR, "config.json")

    if not os.path.exists(auth_path):
        return "Error: arena_auth.json not found. Please login to Arena first."

    with open(auth_path, "r") as f:
        auth = json.load(f)

    cookie = auth.get("cookie", "")
    if not cookie:
        return "Error: No cookie found in arena_auth.json. Please login to Arena first."

    tenant_id = ""
    base_url = ""
    tt_env = ""
    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            config = json.load(f)
        arena_cfg = config.get("arena", {})
        tenant_id = arena_cfg.get("tenant_id", "")
        tt_env = arena_cfg.get("tt_env", "")
        base_url = arena_cfg.get("base_url", "")

    headers = {
        "Cookie": cookie,
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "x-appid": "1180",
        "x-biz-id": "1180",
        "x-business-url": f"{base_url}/communication/workspace",
        "x-language": "zh-CN",
        "x-kaniid": "1316",
        "x-kaniregionkey": "Arena_MENA",
        "x-region": "MENA",
        "x-tt-env": tt_env,
        "x-use-ppe": "1",
    }

    return cookie, tenant_id, base_url, tt_env, headers


@mcp.tool()
async def get_invitation_list(
    statuses: str,
    region_code: str = "",
    page_size: int = 20,
    days_ago: int = 30,
) -> str:
    """Get invitation list from Arena platform.

    Args:
        statuses: Comma-separated status ints, e.g. "5" or "0,1,2"
        region_code: Region code filter
        page_size: Number of results per page
        days_ago: How many days back to search
    """
    ctx = _load_context()
    if isinstance(ctx, str):
        return ctx
    _cookie, _tenant_id, base_url, _tt_env, headers = ctx

    now = int(time.time())
    status_list = [int(s.strip()) for s in statuses.split(",") if s.strip()]

    body = {
        "HostContactStatuses": status_list,
        "RegionCode": region_code,
        "Inviters": [],
        "InviteTimeBegin": now - days_ago * 86400,
        "InviteTimeEnd": now,
        "NeedBaseInfo": True,
        "PaginationRequest": {"PageSize": page_size, "PageNum": 1},
    }

    async with httpx.AsyncClient(verify=False, timeout=15) as client:
        resp = await client.post(
            f"{base_url}/api/arena/creator/mypool/getInviteList",
            headers=headers,
            json=body,
        )
        return resp.text


@mcp.tool()
async def get_contact_info(user_ids: str) -> str:
    """Get WhatsApp contact info for TikTok user IDs.

    Args:
        user_ids: Comma-separated TikTok user IDs
    """
    logger.warning("[DEBUG] get_contact_info called with user_ids=%r", user_ids)

    ctx = _load_context()
    if isinstance(ctx, str):
        logger.warning("[DEBUG] get_contact_info context error: %s", ctx)
        return ctx
    _cookie, tenant_id, base_url, _tt_env, headers = ctx

    ids = [uid.strip() for uid in user_ids.split(",") if uid.strip()]
    logger.warning("[DEBUG] parsed IDs: %r, tenant_id=%r, base_url=%r", ids, tenant_id, base_url)
    results: dict[str, dict | None] = {}

    async with httpx.AsyncClient(verify=False, timeout=15) as client:
        for uid in ids:
            url = (
                f"{base_url}/api/arena/tool/communication/im/"
                f"getWhatsappAccountByTT?TTInfo={uid}"
                f"&TenantID={tenant_id}&OperatorName="
            )
            logger.warning("[DEBUG] GET %s", url)
            try:
                resp = await client.get(url, headers=headers)
                logger.warning("[DEBUG] Response status=%s body=%s", resp.status_code, resp.text[:500])
                data = resp.json()
                info = data.get("WhatsappAccount") or data.get("Data")
                if info:
                    country_code = info.get("CountryCode", "")
                    number = info.get("Number", "")
                    whatsapp = f"+{country_code}{number}" if country_code and number else ""
                    results[uid] = {"whatsapp": whatsapp, **info}
                else:
                    results[uid] = None
            except Exception as e:
                logger.warning("[DEBUG] Request failed for uid=%s: %s", uid, e, exc_info=True)
                results[uid] = None

    logger.warning("[DEBUG] get_contact_info returning: %s", json.dumps(results, ensure_ascii=False)[:500])
    return json.dumps(results, ensure_ascii=False)


@mcp.tool()
async def search_anchors(filters: str = "", limit: int = 20) -> str:
    """Search anchors on the Arena platform.

    Args:
        filters: Filter string for search
        limit: Max number of results
    """
    ctx = _load_context()
    if isinstance(ctx, str):
        return ctx
    _cookie, _tenant_id, base_url, _tt_env, headers = ctx

    body = {
        "AppID": "anchor",
        "Filters": filters,
        "Limit": limit,
        "Offset": 0,
        "Atom": {"RegionID": 0},
    }

    async with httpx.AsyncClient(verify=False, timeout=15) as client:
        resp = await client.post(
            f"{base_url}/api/arena/tool/search/searchAnchorList",
            headers=headers,
            json=body,
        )
        return resp.text


def main():
    mcp.run(transport="stdio")
