#!/bin/bash
# SearXNG MCP Server 启动脚本

# 确保 SearXNG 服务正在运行
if ! pgrep -f "searxng-run" > /dev/null; then
    echo "Starting SearXNG service..."
    export SEARXNG_SECRET=$(openssl rand -hex 32)
    nohup searxng-run --port 8888 --host 0.0.0.0 > /tmp/searxng.log 2>&1 &
    sleep 5
fi

# 启动 MCP 服务器
exec python3 /data/02_serve/searxng/mcp_server.py
