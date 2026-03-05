import json
import logging
import os
import re

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("YouTube")

WORKING_DIR = os.environ.get("COPAW_WORKING_DIR", os.path.expanduser("~/.copaw"))

logger = logging.getLogger(__name__)


def _extract_video_id(url: str) -> str | None:
    url = url.strip()

    # youtube.com/watch?v=ID
    m = re.search(r"[?&]v=([A-Za-z0-9_-]{11})", url)
    if m:
        return m.group(1)

    # youtu.be/ID
    m = re.match(r"https?://youtu\.be/([A-Za-z0-9_-]{11})", url)
    if m:
        return m.group(1)

    # youtube.com/embed/ID or youtube.com/shorts/ID
    m = re.search(r"youtube\.com/(?:embed|shorts)/([A-Za-z0-9_-]{11})", url)
    if m:
        return m.group(1)

    # Raw 11-char ID
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url):
        return url

    return None


def _load_api_key() -> str:
    config_path = os.path.join(WORKING_DIR, "config.json")
    if not os.path.exists(config_path):
        return ""
    try:
        with open(config_path, "r") as f:
            config = json.load(f)
        return config.get("arena", {}).get("youtube_api_key", "")
    except Exception:
        return ""


async def _get_metadata_via_api(video_id: str, api_key: str) -> dict:
    url = (
        "https://www.googleapis.com/youtube/v3/videos"
        f"?part=snippet,statistics,contentDetails&id={video_id}&key={api_key}"
    )
    async with httpx.AsyncClient(verify=False, timeout=15) as client:
        resp = await client.get(url)
        data = resp.json()

    items = data.get("items", [])
    if not items:
        return {}

    item = items[0]
    snippet = item.get("snippet", {})
    stats = item.get("statistics", {})
    content = item.get("contentDetails", {})
    thumbnails = snippet.get("thumbnails", {})
    thumb_url = (
        thumbnails.get("maxres", thumbnails.get("high", thumbnails.get("default", {})))
        .get("url", "")
    )

    return {
        "videoId": video_id,
        "title": snippet.get("title", ""),
        "channelName": snippet.get("channelTitle", ""),
        "publishedAt": snippet.get("publishedAt", ""),
        "duration": content.get("duration", ""),
        "viewCount": stats.get("viewCount", ""),
        "likeCount": stats.get("likeCount", ""),
        "commentCount": stats.get("commentCount", ""),
        "tags": snippet.get("tags", []),
        "description": snippet.get("description", ""),
        "thumbnailUrl": thumb_url,
        "dataSource": "api",
    }


async def _get_metadata_via_oembed(video_id: str) -> dict:
    url = (
        "https://www.youtube.com/oembed"
        f"?url=https://www.youtube.com/watch?v={video_id}&format=json"
    )
    async with httpx.AsyncClient(verify=False, timeout=15) as client:
        resp = await client.get(url)
        data = resp.json()

    return {
        "videoId": video_id,
        "title": data.get("title", ""),
        "channelName": data.get("author_name", ""),
        "thumbnailUrl": data.get("thumbnail_url", ""),
        "dataSource": "oembed",
    }


def _get_transcript(video_id: str) -> str | None:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi

        transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
        full_text = " ".join(entry["text"] for entry in transcript_list)
        return full_text[:8000]
    except Exception as e:
        logger.warning("Failed to get transcript for %s: %s", video_id, e)
        return None


@mcp.tool()
async def get_trending_videos(
    region_code: str = "US",
    category_id: str = "",
    max_results: int = 10,
) -> str:
    """获取 YouTube 指定地区的热门视频列表。返回视频标题、频道、播放量、点赞数等信息。

    Args:
        region_code: ISO 3166-1 alpha-2 地区代码，例如 US、JP、TW、HK、GB 等，默认 US。
        category_id: YouTube 视频分类 ID（可选），例如 10=音乐、20=游戏、25=新闻。留空返回所有分类。
        max_results: 返回视频数量，1-50，默认 10。
    """
    api_key = _load_api_key()
    if not api_key:
        return json.dumps(
            {
                "error": "需要 YouTube API Key 才能获取热门视频。请在配置中设置 YouTube API Key。"
            },
            ensure_ascii=False,
        )

    max_results = max(1, min(50, max_results))

    params = {
        "part": "snippet,statistics,contentDetails",
        "chart": "mostPopular",
        "regionCode": region_code,
        "maxResults": str(max_results),
        "key": api_key,
    }
    if category_id:
        params["videoCategoryId"] = category_id

    try:
        async with httpx.AsyncClient(verify=False, timeout=15) as client:
            resp = await client.get(
                "https://www.googleapis.com/youtube/v3/videos", params=params
            )
            data = resp.json()
    except Exception as e:
        return json.dumps(
            {"error": f"请求 YouTube API 失败: {e}"}, ensure_ascii=False
        )

    if "error" in data:
        return json.dumps(
            {"error": data["error"].get("message", str(data["error"]))},
            ensure_ascii=False,
        )

    videos = []
    for item in data.get("items", []):
        snippet = item.get("snippet", {})
        stats = item.get("statistics", {})
        content = item.get("contentDetails", {})
        thumbnails = snippet.get("thumbnails", {})
        thumb_url = (
            thumbnails.get("maxres", thumbnails.get("high", thumbnails.get("default", {})))
            .get("url", "")
        )
        videos.append(
            {
                "videoId": item.get("id", ""),
                "title": snippet.get("title", ""),
                "channelName": snippet.get("channelTitle", ""),
                "publishedAt": snippet.get("publishedAt", ""),
                "duration": content.get("duration", ""),
                "viewCount": stats.get("viewCount", ""),
                "likeCount": stats.get("likeCount", ""),
                "commentCount": stats.get("commentCount", ""),
                "thumbnailUrl": thumb_url,
                "url": f"https://www.youtube.com/watch?v={item.get('id', '')}",
            }
        )

    result = {
        "regionCode": region_code,
        "totalResults": len(videos),
        "videos": videos,
    }
    if category_id:
        result["categoryId"] = category_id

    return json.dumps(result, ensure_ascii=False)


@mcp.tool()
async def analyze_youtube_video(url: str) -> str:
    """分析 YouTube 视频的播放数据、互动指标和内容。返回视频元数据（播放量、点赞数、评论数、标签等）和字幕文本。"""
    video_id = _extract_video_id(url)
    if not video_id:
        return json.dumps({"error": f"无法从输入中提取视频 ID: {url}"}, ensure_ascii=False)

    api_key = _load_api_key()
    result: dict = {}

    if api_key:
        try:
            result = await _get_metadata_via_api(video_id, api_key)
        except Exception as e:
            logger.warning("API method failed for %s: %s, falling back to oEmbed", video_id, e)
            result = {}

    if not result:
        try:
            result = await _get_metadata_via_oembed(video_id)
            result["note"] = (
                "当前使用 oEmbed 获取数据，信息有限（无播放量、点赞数等）。"
                "如需完整数据，请在配置中设置 YouTube API Key。"
            )
        except Exception as e:
            return json.dumps(
                {"error": f"无法获取视频信息: {e}", "videoId": video_id},
                ensure_ascii=False,
            )

    transcript = _get_transcript(video_id)
    result["transcript"] = transcript

    return json.dumps(result, ensure_ascii=False)


def main():
    mcp.run(transport="stdio")
