"""Основний LangGraph MAS demo до HITL breakpoint."""
from __future__ import annotations

import asyncio
import time
import uuid

from langgraph_mas import APP, initial_state


REQUEST = 'Алерт: "API gateway response time > 5s". Перевір статус, проаналізуй логи за 10 хв, визнач root cause і запропонуй restart або scale.'


async def main():
    config = {"configurable": {"thread_id": f"demo-{uuid.uuid4().hex[:8]}"}}
    started = time.perf_counter()
    result = await APP.ainvoke(initial_state(REQUEST), config=config)
    elapsed = time.perf_counter() - started
    state = APP.get_state(config)

    print("=== LANGGRAPH MAS PAUSED BEFORE RISKY ACTION ===")
    print("next=", state.next)
    print("monitor_result=", result.get("monitor_result"))
    print("analysis=", result.get("analysis"))
    print("pending_action=", result.get("pending_action"))
    print("audit_events=", len(result.get("audit", [])))
    print("elapsed_s=", round(elapsed, 3))
    print("\nДля повного approve/reject використовуйте hitl_demo.py.")


if __name__ == "__main__":
    asyncio.run(main())
