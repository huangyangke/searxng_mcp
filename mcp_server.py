#!/usr/bin/env python3
"""SearXNG MCP Server - 提供搜索能力的 MCP 服务"""

import re
import httpx
from html.parser import HTMLParser
from typing import Optional
from mcp.server.fastmcp import FastMCP
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

mcp = FastMCP("SearXNG")
SEARXNG_URL = "http://127.0.0.1:8888"


class _HTMLStripper(HTMLParser):
    """HTML 文本提取器，跳过 script/style 标签"""

    def __init__(self):
        super().__init__()
        self._texts = []
        self._skip_stack = []
        self._skip_tags = {'script', 'style', 'noscript', 'iframe'}

    def handle_starttag(self, tag, attrs):
        self._skip_stack.append(tag.lower())

    def handle_endtag(self, tag):
        if self._skip_stack:
            self._skip_stack.pop()

    def handle_data(self, data):
        if self._skip_stack and self._skip_stack[-1] in self._skip_tags:
            return
        cleaned = data.strip()
        if cleaned:
            self._texts.append(cleaned)

    def get_text(self):
        return re.sub(r'\s+', ' ', ' '.join(self._texts)).strip()


def _strip_html(html: str) -> str:
    """移除 HTML 标签，提取纯文本"""
    s = _HTMLStripper()
    try:
        s.feed(html)
    except Exception:
        # 解析失败时使用正则回退
        html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
        html = re.sub(r'<[^>]+>', ' ', html)
        return re.sub(r'\s+', ' ', html).strip()
    return s.get_text()


async def _search(
    query: str,
    categories: Optional[str] = None,
    lang: str = "auto",
    pageno: int = 1,
    safe_search: int = 0,
    time_range: Optional[str] = None,
    engines: Optional[str] = None,
    num_results: int = 5,
    keep_thumbnail: bool = False,
) -> dict:
    params = {
        "q": query,
        "format": "json",
        "language": lang,
        "pageno": pageno,
        "safesearch": safe_search,
    }
    if categories:
        params["categories"] = categories
    if time_range:
        params["time_range"] = time_range
    if engines:
        params["engines"] = engines

    num_results = max(1, min(num_results, 20))

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{SEARXNG_URL}/search", params=params, timeout=30.0)
            response.raise_for_status()
            data = response.json()

            results = data.get("results", [])
            suggestions = data.get("suggestions", [])

            logger.info(f"搜索 '{query}' 返回 {len(results)} 条结果")

            return {
                "results": [
                    _clean_result(r, keep_thumbnail=keep_thumbnail)
                    for r in results[:num_results]
                ],
                "suggestions": suggestions[:5],
            }
        except httpx.TimeoutException:
            logger.error(f"搜索超时：{query}")
            return {"error": "搜索超时，请重试"}
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP 错误：{e.response.status_code}")
            return {"error": f"HTTP 错误：{e.response.status_code}"}
        except Exception as e:
            logger.error(f"搜索失败：{e}")
            return {"error": f"搜索失败：{str(e)}"}


def _clean_result(r: dict, keep_thumbnail: bool = False) -> dict:
    """保留 AI 有用的字段，去除噪音"""
    out = {
        "url": r.get("url", ""),
        "title": r.get("title", ""),
        "content": _strip_html(r.get("content", "")),
    }
    if r.get("publishedDate"):
        out["publishedDate"] = r["publishedDate"]
    if r.get("author"):
        out["author"] = r["author"]
    if r.get("duration"):
        out["duration"] = r["duration"]
    if keep_thumbnail and r.get("thumbnail"):
        out["thumbnail"] = r["thumbnail"]
    return out


@mcp.tool()
async def search(
    query: str,
    categories: Optional[str] = None,
    lang: str = "auto",
    pageno: int = 1,
    safe_search: int = 0,
    time_range: Optional[str] = None,
    engines: Optional[str] = None,
    num_results: int = 5,
) -> dict:
    """
    使用 SearXNG 执行元搜索

    Args:
        query: 搜索查询词
        categories: 搜索类别，如 "general", "news", "social_media", "images", "videos" 等
        lang: 语言代码，默认 "auto"
        pageno: 页码
        safe_search: 安全搜索级别 (0=无，1=中等，2=严格)
        time_range: 时间范围 ("day", "week", "month", "year", "all")
        engines: 指定使用的搜索引擎，多个用逗号分隔
        num_results: 返回结果数量，默认 5，最多 20

    Returns:
        包含搜索结果的字典，每条结果含 url、title、content、publishedDate（可选）
    """
    return await _search(
        query=query, categories=categories, lang=lang, pageno=pageno,
        safe_search=safe_search, time_range=time_range, engines=engines,
        num_results=num_results,
    )


@mcp.tool()
async def search_news(
    query: str,
    time_range: Optional[str] = None,
    num_results: int = 5,
) -> dict:
    """
    搜索新闻

    Args:
        query: 搜索查询词
        time_range: 时间范围 ("day", "week", "month", "year")
        num_results: 返回结果数量，默认 5，最多 20

    Returns:
        包含新闻结果的列表，每条含 url、title、content、publishedDate
    """
    return await _search(query=query, categories="news", time_range=time_range, num_results=num_results)


@mcp.tool()
async def search_code(
    query: str,
    num_results: int = 5,
) -> dict:
    """
    搜索代码和技术文档（StackOverflow、MDN、GitHub 等技术来源）

    Args:
        query: 搜索查询词，支持编程语言、框架、错误信息等
        num_results: 返回结果数量，默认 5，最多 20

    Returns:
        包含代码/技术文档结果的列表

    Note:
        如果指定引擎未配置，将回退到默认的 IT 类别搜索
    """
    try:
        return await _search(
            query=query,
            categories="it",
            engines="stackoverflow,github,gitlab",
            num_results=num_results,
        )
    except Exception:
        return await _search(query=query, categories="it", num_results=num_results)


@mcp.tool()
async def search_images(
    query: str,
    num_results: int = 5,
    pageno: int = 1,
) -> dict:
    """
    搜索图片

    Args:
        query: 搜索查询词
        num_results: 返回结果数量，默认 5，最多 20
        pageno: 页码

    Returns:
        包含图片结果的列表，每条含 url、title、thumbnail
    """
    return await _search(
        query=query,
        categories="images",
        pageno=pageno,
        num_results=num_results,
        keep_thumbnail=True,
    )


@mcp.tool()
async def search_videos(
    query: str,
    num_results: int = 5,
    pageno: int = 1,
) -> dict:
    """
    搜索视频

    Args:
        query: 搜索查询词
        num_results: 返回结果数量，默认 5，最多 20
        pageno: 页码

    Returns:
        包含视频结果的列表，每条含 url、title、duration、thumbnail
    """
    return await _search(query=query, categories="videos", pageno=pageno,
                         num_results=num_results, keep_thumbnail=True)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
