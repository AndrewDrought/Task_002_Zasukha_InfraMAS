"""Налаштування LangSmith tracing для обох реалізацій."""
from __future__ import annotations

import os
from dotenv import load_dotenv

load_dotenv()


def configure_tracing() -> dict[str, str]:
    """Увімкнути tracing, якщо користувач додав LANGSMITH_API_KEY."""
    api_key = os.getenv("LANGSMITH_API_KEY", "").strip()
    project = os.getenv("LANGSMITH_PROJECT", "task002-infra-mas").strip() or "task002-infra-mas"

    os.environ["LANGSMITH_PROJECT"] = project
    if api_key:
        os.environ["LANGSMITH_TRACING"] = "true"
        status = "enabled"
    else:
        # Без ключа код працює, але trace у LangSmith не відправляється.
        os.environ.setdefault("LANGSMITH_TRACING", "false")
        status = "disabled_no_api_key"

    return {
        "status": status,
        "project": project,
        "langsmith_tracing": os.getenv("LANGSMITH_TRACING", "false"),
    }
