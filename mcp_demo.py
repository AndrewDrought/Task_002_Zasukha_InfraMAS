"""Перевірка, що tools реально завантажуються через MCP adapter."""
from __future__ import annotations

import asyncio
from mcp_client import load_infra_mcp_tools


async def main():
    _client, tools = await load_infra_mcp_tools()
    print("MCP tools:", sorted(tools))
    print("check_service:", await tools["check_service"].ainvoke({"name": "api-gateway"}))
    print("search_logs:", await tools["search_logs"].ainvoke({
        "service": "api-gateway", "level": "ERROR", "minutes": 10
    }))


if __name__ == "__main__":
    asyncio.run(main())
