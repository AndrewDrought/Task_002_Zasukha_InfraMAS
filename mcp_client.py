"""Інтеграція FastMCP tools у LangChain/LangGraph через langchain-mcp-adapters."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient

from guardrails import enforce_tool_guardrail


SERVER_PATH = str((Path(__file__).parent / "mcp_server.py").resolve())


async def load_infra_mcp_tools():
    """Запустити локальний MCP server по stdio і завантажити LangChain tools."""
    client = MultiServerMCPClient(
        {
            "infra": {
                "transport": "stdio",
                "command": sys.executable,
                "args": [SERVER_PATH],
            }
        }
    )
    tools = await client.get_tools()
    return client, {tool.name: tool for tool in tools}


async def guarded_mcp_call(agent: str, tool_name: str, args: dict[str, Any]) -> str:
    """Виконати MCP tool лише після allowlist та validation guardrail."""
    safe_args = enforce_tool_guardrail(agent, tool_name, args)
    _client, tools = await load_infra_mcp_tools()
    tool = tools.get(tool_name)
    if tool is None:
        raise ValueError(f"MCP tool {tool_name} not found")
    result = await tool.ainvoke(safe_args)
    return str(result)
