"""CrewAI wrappers над тим самим mock backend.

MCP integration продемонстрована у LangGraph через langchain-mcp-adapters.
CrewAI реалізація використовує той самий backend, щоб порівняння кейсу було чесним.
"""
from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from infra_backend import check_service_impl, search_logs_impl
from guardrails import redact_pii


class CheckServiceArgs(BaseModel):
    name: str = Field(description="Назва сервісу")


class CheckServiceTool(BaseTool):
    name: str = "check_service"
    description: str = "Перевірити стан сервісу: status, CPU, memory, uptime, replicas, p95"
    args_schema: type[BaseModel] = CheckServiceArgs

    def _run(self, name: str) -> str:
        return redact_pii(check_service_impl(name))


class SearchLogsArgs(BaseModel):
    service: str = Field(description="Назва сервісу")
    level: str = Field(default="ALL", description="ALL/DEBUG/INFO/WARN/ERROR")
    minutes: int = Field(default=10, description="Часове вікно в хвилинах")


class SearchLogsTool(BaseTool):
    name: str = "search_logs"
    description: str = "Пошук mock-логів сервісу"
    args_schema: type[BaseModel] = SearchLogsArgs

    def _run(self, service: str, level: str = "ALL", minutes: int = 10) -> str:
        return redact_pii(search_logs_impl(service, level, minutes))
