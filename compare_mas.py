"""Порівняння LangGraph vs CrewAI на тому самому кейсі."""
from __future__ import annotations
from langgraph_mas import APP, initial_state
from crewai_mas import run_crew
from langchain_core.callbacks import UsageMetadataCallbackHandler

import asyncio
import json
import os
import re
import time
import uuid
from pathlib import Path

# Для benchmark tracing не потрібен.
# Важливо встановити ДО імпорту langgraph_mas / crewai_mas,
# бо там tracing конфігурується під час імпорту.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["CREWAI_TRACING_ENABLED"] = "false"

# Однакова модель для чеснішого порівняння.
os.environ["GEMINI_MODEL"] = "gemini-3.1-flash-lite"
os.environ["CREWAI_GEMINI_MODEL"] = "gemini-3.1-flash-lite"


REQUEST = (
    'Алерт: "API gateway response time > 5s". '
    "Перевір статус, логи за 10 хв, визнач root cause і запропонуй дію."
)


def count_loc(path: str) -> int:
    """Порахувати непорожні рядки коду без comment-only рядків."""
    return sum(
        1
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    )


def normalize_langgraph_usage(callback: UsageMetadataCallbackHandler) -> dict:
    """Просумувати usage усіх LLM-викликів LangGraph."""
    input_tokens = 0
    output_tokens = 0
    total_tokens = 0

    for usage in callback.usage_metadata.values():
        input_tokens += int(usage.get("input_tokens", 0))
        output_tokens += int(usage.get("output_tokens", 0))
        total_tokens += int(usage.get("total_tokens", 0))

    return {
        "prompt_tokens": input_tokens,
        "completion_tokens": output_tokens,
        "total_tokens": total_tokens,
    }


def parse_crewai_usage(raw_usage: str | None) -> dict:
    """Перетворити CrewAI UsageMetrics string у звичайний dict."""
    if not raw_usage:
        return {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "successful_requests": 0,
        }

    def value(name: str) -> int:
        match = re.search(rf"\b{name}=(\d+)", raw_usage)
        return int(match.group(1)) if match else 0

    return {
        "prompt_tokens": value("prompt_tokens"),
        "completion_tokens": value("completion_tokens"),
        "total_tokens": value("total_tokens"),
        "successful_requests": value("successful_requests"),
    }


async def run_langgraph() -> dict:
    """Запустити LangGraph MAS та зібрати його token usage."""
    callback = UsageMetadataCallbackHandler()

    config = {
        "configurable": {
            "thread_id": f"compare-{uuid.uuid4().hex[:6]}"
        },
        "callbacks": [callback],
    }

    started = time.perf_counter()

    result = await APP.ainvoke(
        initial_state(REQUEST),
        config=config,
    )

    elapsed = time.perf_counter() - started

    return {
        "framework": "LangGraph",
        "model": "gemini-3.1-flash-lite",
        "elapsed_s": round(elapsed, 3),
        "output": str(result.get("pending_action")),
        "audit_events": len(result.get("audit", [])),
        "token_usage": normalize_langgraph_usage(callback),
    }


async def main():
    # 1. LangGraph
    langgraph_result = await run_langgraph()

    print("\n=== LANGGRAPH FINISHED ===")
    print(langgraph_result)

    # Free-tier API: розділяємо два benchmark-и,
    # щоб CrewAI не стартував у тому самому rate-limit window.
    print("\nPause before CrewAI...")
    await asyncio.sleep(65)

    # 2. CrewAI
    crewai_result = run_crew(REQUEST)

    crewai_usage = parse_crewai_usage(
        crewai_result.get("token_usage")
    )

    crewai_result["token_usage"] = crewai_usage
    crewai_result["model"] = "gemini-3.1-flash-lite"

    # 3. Фінальні результати
    results = {
        "langgraph": {
            **langgraph_result,
            "loc": count_loc("langgraph_mas.py"),
        },
        "crewai": {
            **crewai_result,
            "loc": count_loc("crewai_mas.py"),
        },
        "comparison": {
            "same_case": True,
            "same_model": True,
            "model": "gemini-3.1-flash-lite",
            "langgraph_control": (
                "Explicit graph, conditional routing, audit state, "
                "static HITL breakpoint."
            ),
            "crewai_control": (
                "Sequential tasks with role-based autonomous agents."
            ),
        },
        "note": (
            "LangGraph benchmark stops before risky_action; "
            "CrewAI benchmark recommends the risky action but does not execute it."
        ),
    }

    Path("comparison_results.json").write_text(
        json.dumps(
            results,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # 4. Коротка таблиця в консоль
    lg_usage = results["langgraph"]["token_usage"]
    cr_usage = results["crewai"]["token_usage"]

    print("\n=== COMPARISON ===")
    print(
        f"{'Framework':<12}"
        f"{'LOC':>8}"
        f"{'Time(s)':>12}"
        f"{'Prompt':>12}"
        f"{'Completion':>14}"
        f"{'Total':>12}"
    )

    print(
        f"{'LangGraph':<12}"
        f"{results['langgraph']['loc']:>8}"
        f"{results['langgraph']['elapsed_s']:>12.3f}"
        f"{lg_usage['prompt_tokens']:>12}"
        f"{lg_usage['completion_tokens']:>14}"
        f"{lg_usage['total_tokens']:>12}"
    )

    print(
        f"{'CrewAI':<12}"
        f"{results['crewai']['loc']:>8}"
        f"{results['crewai']['elapsed_s']:>12.3f}"
        f"{cr_usage['prompt_tokens']:>12}"
        f"{cr_usage['completion_tokens']:>14}"
        f"{cr_usage['total_tokens']:>12}"
    )

    print("\nSaved: comparison_results.json")


if __name__ == "__main__":
    asyncio.run(main())
