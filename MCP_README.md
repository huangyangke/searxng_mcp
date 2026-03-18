# SearXNG MCP Server

将 [SearXNG](https://github.com/searxng/searxng) 搜索引擎封装为 MCP (Model Context Protocol) 服务，让 AI 助手可以直接调用搜索能力。

## 工具列表

| 工具 | 描述 |
|------|------|
| `search` | 通用元搜索，支持类别、语言、时间范围等参数 |
| `search_news` | 新闻搜索 |
| `search_code` | 代码/技术文档搜索（StackOverflow、MDN、GitHub 等） |
| `search_images` | 图片搜索 |
| `search_videos` | 视频搜索 |
| `fetch_page` | 获取指定 URL 的页面纯文本内容 |

## 依赖

### MCP Server 依赖

```bash
pip install -r requirements-mcp.txt
```

### SearXNG 依赖

需要先安装并运行 SearXNG 实例：

```bash
# 安装 SearXNG
pip install searxng

# 或从源码安装
pip install -e .
```

SearXNG 完整依赖见 `requirements.txt`。

## 启动 SearXNG 服务

```bash
export SEARXNG_SECRET=$(openssl rand -hex 32)
nohup searxng-run --port 8888 --host 127.0.0.1 > /tmp/searxng.log 2>&1 &
```

确保 `searx/settings.yml` 中启用了 JSON 格式：

```yaml
search:
  formats:
    - html
    - json
```

## 配置 MCP

将以下内容添加到 Claude Code 的 MCP 配置中：

```json
{
  "mcpServers": {
    "searxng": {
      "command": "bash",
      "args": ["/path/to/searxng/start_mcp.sh"]
    }
  }
}
```

或直接指定脚本：

```json
{
  "mcpServers": {
    "searxng": {
      "command": "python3",
      "args": ["/path/to/searxng/mcp_server.py"],
      "env": {
        "SEARXNG_URL": "http://127.0.0.1:8888"
      }
    }
  }
}
```

## 使用示例

- 搜索最新 AI 新闻
- 查找 Python asyncio 最佳实践
- 搜索 Docker 相关技术文档
- 获取某个搜索结果页面的详细内容

## 相关链接

- [SearXNG 文档](https://docs.searxng.org/)
- [MCP 协议文档](https://modelcontextprotocol.io/)
