"""FastMCP server для варіанту 3: Infrastructure Monitoring.

STDIO transport навмисно не використовує print(), бо stdout зарезервований
під MCP JSON-RPC повідомлення.
"""
from mcp.server.fastmcp import FastMCP

from infra_backend import (
    check_service_impl,
    restart_service_impl,
    scale_service_impl,
    search_logs_impl,
)

mcp = FastMCP("infra_monitor")


@mcp.tool()
def check_service(name: str) -> str:
    """Перевірити стан сервісу: status, CPU, memory, uptime, replicas, p95.

    Args:
        name: Назва сервісу, наприклад api-gateway.
    """
    return check_service_impl(name)


@mcp.tool()
def search_logs(service: str, level: str = "ALL", minutes: int = 10) -> str:
    """Знайти mock-логи сервісу за часовим вікном.

    Args:
        service: Назва сервісу.
        level: ALL, DEBUG, INFO, WARN або ERROR.
        minutes: Кількість хвилин назад, 1..1440.
    """
    return search_logs_impl(service, level, minutes)


@mcp.tool()
def restart_service(name: str) -> str:
    """Імітувати restart сервісу. Ризикова дія — викликати лише після HITL.

    Args:
        name: Назва сервісу.
    """
    return restart_service_impl(name)


@mcp.tool()
def scale_service(name: str, replicas: int) -> str:
    """Імітувати scaling сервісу. Ризикова дія — викликати лише після HITL.

    Args:
        name: Назва сервісу.
        replicas: Нова кількість реплік від 1 до 10.
    """
    return scale_service_impl(name, replicas)


if __name__ == "__main__":
    mcp.run(transport="stdio")
