"""MAS у LangGraph: coordinator + monitor + log analyzer + action agent."""
from __future__ import annotations

import json
import os
import time
from typing import Literal, TypedDict

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from guardrails import enforce_input_guardrail, redact_pii
from mcp_client import guarded_mcp_call
from tracing_setup import configure_tracing

load_dotenv()
configure_tracing()


class InfraState(TypedDict, total=False):
    request: str
    monitor_result: str
    logs_result: str
    analysis: str
    pending_action: dict
    human_decision: str
    action_result: str
    final_answer: str
    audit: list[dict]
    started_at: float


def get_llm():
    """Створити Gemini chat model для specialist agents."""
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    return ChatGoogleGenerativeAI(model=model)


def append_audit(state: InfraState, event: str, **data) -> list[dict]:
    rows = list(state.get("audit", []))
    rows.append({"event": event, **data})
    return rows


async def coordinator(state: InfraState) -> dict:
    """Supervisor/coordinator визначає наступний handoff за станом інциденту."""
    if not state.get("monitor_result"):
        route = "monitor_agent"
    elif not state.get("logs_result"):
        route = "log_analyzer"
    elif not state.get("pending_action"):
        route = "action_agent"
    elif not state.get("action_result"):
        route = "risky_action"
    else:
        route = "finalize"
    return {"audit": append_audit(state, "handoff", to=route)}


def coordinator_route(state: InfraState) -> Literal[
    "monitor_agent", "log_analyzer", "action_agent", "risky_action", "finalize"
]:
    if not state.get("monitor_result"):
        return "monitor_agent"
    if not state.get("logs_result"):
        return "log_analyzer"
    if not state.get("pending_action"):
        return "action_agent"
    if not state.get("action_result"):
        return "risky_action"
    return "finalize"


async def monitor_agent(state: InfraState) -> dict:
    """Агент моніторингу отримує стан сервісу тільки через MCP check_service."""
    raw = await guarded_mcp_call("monitor_agent", "check_service", {"name": "api-gateway"})
    llm = get_llm()
    response = await llm.ainvoke(
        "Ти monitor_agent. Стисло витягни з JSON статус api-gateway, CPU, memory, "
        "replicas і p95. Не пропонуй restart/scale.\nDATA:\n" + raw
    )
    text = str(response.content)
    return {
        "monitor_result": text,
        "audit": append_audit(state, "monitor_complete", tool="check_service"),
    }


async def log_analyzer(state: InfraState) -> dict:
    """Агент логів шукає останні ERROR/WARN та формує root-cause гіпотезу."""
    raw = await guarded_mcp_call(
        "log_analyzer",
        "search_logs",
        {"service": "api-gateway", "level": "ALL", "minutes": 10},
    )
    llm = get_llm()
    response = await llm.ainvoke(
        "Ти log_analyzer. На основі логів знайди найбільш ймовірну root cause. "
        "Не виконуй і не пропонуй tool calls. Відповідь 2-4 речення.\n"
        f"MONITOR:\n{state['monitor_result']}\nLOGS:\n{raw}"
    )
    text = str(response.content)
    return {
        "logs_result": raw,
        "analysis": text,
        "audit": append_audit(state, "log_analysis_complete", tool="search_logs"),
    }


async def action_agent(state: InfraState) -> dict:
    """Action agent обирає коригувальну дію, але сам її ще не виконує."""
    # Для mock-кейсу високий CPU + лише 2 replicas → пропонуємо scale до 4.
    # Це детерміновано, щоб HITL-демо було стабільним.
    pending = {
        "tool": "scale_service",
        "args": {"name": "api-gateway", "replicas": 4},
        "reason": "CPU > 90%, p95 > 5s і traffic spike; scale менш руйнівний за restart",
    }
    return {
        "pending_action": pending,
        "audit": append_audit(state, "action_proposed", **pending),
    }


async def risky_action(state: InfraState) -> dict:
    """Виконати ризиковий MCP tool лише після resume та human decision."""
    pending = state["pending_action"]
    decision = state.get("human_decision", "approve")

    if decision != "approve":
        result = f"Action rejected by human: {pending['tool']} was not executed"
        status = "rejected"
    else:
        result = await guarded_mcp_call("action_agent", pending["tool"], pending["args"])
        status = "executed_after_approval"

    return {
        "action_result": result,
        "audit": append_audit(state, "hitl_result", decision=decision, status=status),
    }


async def finalize(state: InfraState) -> dict:
    """Сформувати фінальну відповідь та застосувати output PII redaction."""
    answer = (
        "Incident summary\n"
        f"Monitor: {state.get('monitor_result', '')}\n"
        f"Root cause: {state.get('analysis', '')}\n"
        f"Proposed action: {json.dumps(state.get('pending_action', {}), ensure_ascii=False)}\n"
        f"HITL/action result: {state.get('action_result', '')}"
    )
    return {
        "final_answer": redact_pii(answer),
        "audit": append_audit(state, "finalized"),
    }


def build_graph():
    graph = StateGraph(InfraState)
    graph.add_node("coordinator", coordinator)
    graph.add_node("monitor_agent", monitor_agent)
    graph.add_node("log_analyzer", log_analyzer)
    graph.add_node("action_agent", action_agent)
    graph.add_node("risky_action", risky_action)
    graph.add_node("finalize", finalize)

    graph.add_edge(START, "coordinator")
    graph.add_conditional_edges(
        "coordinator",
        coordinator_route,
        {
            "monitor_agent": "monitor_agent",
            "log_analyzer": "log_analyzer",
            "action_agent": "action_agent",
            "risky_action": "risky_action",
            "finalize": "finalize",
        },
    )
    graph.add_edge("monitor_agent", "coordinator")
    graph.add_edge("log_analyzer", "coordinator")
    graph.add_edge("action_agent", "coordinator")
    graph.add_edge("risky_action", "coordinator")
    graph.add_edge("finalize", END)

    # Static HITL breakpoint: граф зупиняється перед side-effect node.
    return graph.compile(
        checkpointer=InMemorySaver(),
        interrupt_before=["risky_action"],
    )


APP = build_graph()


def initial_state(request: str) -> InfraState:
    """Створити початковий state після input guardrail."""
    clean = enforce_input_guardrail(request)
    return {
        "request": clean,
        "audit": [{"event": "input_accepted"}],
        "started_at": time.monotonic(),
    }
