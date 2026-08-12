"""Той самий Infrastructure Monitoring case у CrewAI."""
from __future__ import annotations

import os
import time
from dotenv import load_dotenv
from crewai import Agent, Crew, LLM, Process, Task
from langsmith import traceable

from crewai_tools import CheckServiceTool, SearchLogsTool
from guardrails import enforce_input_guardrail, redact_pii
from tracing_setup import configure_tracing

load_dotenv()
configure_tracing()


def build_llm():
    """Gemini через CrewAI/LiteLLM."""
    google_key = os.getenv("GOOGLE_API_KEY", "")
    if google_key:
        os.environ.setdefault("GEMINI_API_KEY", google_key)
    model = os.getenv("CREWAI_GEMINI_MODEL", "gemini-3.1-flash-lite")
    return LLM(model=f"gemini/{model}", api_key=google_key)


@traceable(name="crewai_infra_mas")
def run_crew(request: str) -> dict:
    """Запустити CrewAI MAS; top-level span потрапляє у LangSmith при tracing=true."""
    request = enforce_input_guardrail(request)
    llm = build_llm()

    monitor = Agent(
        role="Monitor Agent",
        goal="Перевірити фактичний стан api-gateway та не робити side effects",
        backstory="Ти SRE, що відповідає тільки за health/metrics.",
        tools=[CheckServiceTool()],
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
    logs = Agent(
        role="Log Analyzer",
        goal="Знайти root cause в логах api-gateway",
        backstory="Ти спеціаліст з incident diagnostics.",
        tools=[SearchLogsTool()],
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )
    action = Agent(
        role="Action Agent",
        goal="На основі status і log analysis запропонувати restart або scale, але НЕ виконувати дію",
        backstory="Ти change-control агент. Side effects без HITL заборонені.",
        tools=[],
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )

    t1 = Task(
        description=f"{request}\nПеревір api-gateway через check_service.",
        expected_output="Стислий status/CPU/memory/replicas/p95.",
        agent=monitor,
    )
    t2 = Task(
        description="Проаналізуй api-gateway логи за останні 10 хвилин і визнач root cause.",
        expected_output="2-5 речень з root-cause гіпотезою та ключовими log evidence.",
        agent=logs,
        context=[t1],
    )
    t3 = Task(
        description=(
            "На основі monitor і logs запропонуй одну безпечну дію: restart або scale. "
            "Не виконуй її. Обов'язково зазнач, що side effect потребує HITL."
        ),
        expected_output="Рекомендація з поясненням і явною позначкою HITL required.",
        agent=action,
        context=[t1, t2],
    )

    crew = Crew(
        agents=[monitor, logs, action],
        tasks=[t1, t2, t3],
        process=Process.sequential,
        verbose=True,
    )

    started = time.perf_counter()
    output = crew.kickoff()
    elapsed = time.perf_counter() - started

    usage = getattr(output, "token_usage", None)
    return {
        "framework": "CrewAI",
        "elapsed_s": round(elapsed, 3),
        "output": redact_pii(str(output)),
        "token_usage": str(usage) if usage is not None else None,
    }


if __name__ == "__main__":
    result = run_crew(
        'Алерт: "API gateway response time > 5s". Перевір статус, логи за 10 хв, визнач root cause і запропонуй дію.'
    )
    print("\n=== CREWAI RESULT ===")
    print(result)
