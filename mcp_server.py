#!/usr/bin/env python3
"""SearXNG MCP Server - 提供搜索能力的 MCP 服务"""

import re
import httpx
from html.parser import HTMLParser
from typing import Optional
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("SearXNG")
SEARXNG_URL = "http://127.0.0.1:8888"


class _HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self._texts = []

    def handle_data(self, data):
        self._texts.append(data)

    def get_text(self):
        return re.sub(r'\s+', ' ', ' '.join(self._texts)).strip()


def _strip_html(html: str) -> str:
    s = _HTMLStripper()
    s.feed(html)
    return s.get_text()


def _clean_result(r: dict, keep_thumbnail: bool = False) -> dict:
    """保留 AI 有用的字段，去除噪音。"""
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
            return {
                "results": [
                    _clean_result(r, keep_thumbnail=keep_thumbnail)
                    for r in data.get("results", [])[:num_results]
                ],
                "suggestions": data.get("suggestions", [])[:5],
            }
        except httpx.TimeoutException:
            return {"error": "搜索超时，请重试"}
        except Exception as e:
            return {"error": f"搜索失败：{str(e)}"}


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
        categories: 搜索类别，如 "general", "news", "social_media", "images", "videos" 等，多个用逗号分隔
        lang: 语言代码，默认 "auto" 自动检测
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
    """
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
    return await _search(query=query, categories="images", pageno=pageno,
                         num_results=num_results, keep_thumbnail=True)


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


@mcp.tool()
async def fetch_page(url: str, max_chars: int = 4000) -> dict:
    """
    获取指定 URL 的页面纯文本内容。
    在搜索到相关结果后，用此工具深入阅读某个页面的具体内容。

    Args:
        url: 要获取的页面 URL
        max_chars: 返回的最大字符数，默认 4000

    Returns:
        包含页面文本内容的字典，字段为 url 和 content
    """
    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            response = await client.get(
                url, timeout=15.0,
                headers={"User-Agent": "Mozilla/5.0 (compatible; SearXNG-MCP/1.0)"},
            )
            response.raise_for_status()
            text = _strip_html(response.text)
            max_chars = max(500, min(max_chars, 20000))
            if len(text) > max_chars:
                text = text[:max_chars] + "...[内容已截断]"
            return {"url": url, "content": text}
        except Exception as e:
            return {"error": f"获取页面失败：{str(e)}"}


def main():
    mcp.run()


if __name__ == "__main__":
    main()
