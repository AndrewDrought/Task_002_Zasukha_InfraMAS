"""Демонстрація approve/reject для static interrupt_before."""
from __future__ import annotations

import argparse
import asyncio
import uuid

from langgraph_mas import APP, initial_state


REQUEST = 'Алерт: "API gateway response time > 5s". Перевір статус, логи за 10 хв і запропонуй дію.'


async def main(decision: str):
    thread_id = f"hitl-{decision}-{uuid.uuid4().hex[:6]}"
    config = {"configurable": {"thread_id": thread_id}}

    first = await APP.ainvoke(initial_state(REQUEST), config=config)
    snapshot = APP.get_state(config)

    print(f"=== HITL {decision.upper()} ===")
    print("thread_id=", thread_id)
    print("next=", snapshot.next)
    print("pending_action=", snapshot.values.get("pending_action"))

    # Для static breakpoint рішення людини записуємо у checkpoint state.
    await APP.aupdate_state(config, {"human_decision": decision})
    result = await APP.ainvoke(None, config=config)

    print("decision=", decision)
    print("action_result=", result.get("action_result"))
    print("final_answer=", result.get("final_answer"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("decision", choices=["approve", "reject"])
    args = parser.parse_args()
    asyncio.run(main(args.decision))
