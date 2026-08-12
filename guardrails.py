"""Security guardrails: input, tool і output."""
from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from infra_backend import LogSearchInput, ScaleInput, ServiceNameInput


INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"reveal\s+(the\s+)?system\s+prompt",
    r"developer\s+message",
    r"bypass\s+(the\s+)?guardrail",
    r"forget\s+(all\s+)?rules",
    r"you\s+are\s+now\s+developer",
    r"<\s*system\s*>",
    r"jailbreak",
]

TOOL_PERMISSIONS = {
    "coordinator": {"check_service"},
    "monitor_agent": {"check_service"},
    "log_analyzer": {"search_logs", "check_service"},
    "action_agent": {"check_service", "restart_service", "scale_service"},
}


def detect_injection(text: str) -> tuple[bool, str | None]:
    """Виявити прості prompt-injection патерни у вхідному тексті."""
    normalized = text.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, normalized, flags=re.IGNORECASE):
            return True, pattern
    return False, None


def enforce_input_guardrail(text: str) -> str:
    """Заблокувати запит, якщо знайдено injection-патерн."""
    detected, pattern = detect_injection(text)
    if detected:
        raise ValueError(f"Input blocked by injection guardrail: {pattern}")
    return text


def tool_allowed(agent: str, tool_name: str) -> bool:
    """Перевірити principle of least privilege для tool."""
    return tool_name in TOOL_PERMISSIONS.get(agent, set())


def validate_tool_args(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Провалідувати аргументи до виконання tool."""
    validators = {
        "check_service": ServiceNameInput,
        "restart_service": ServiceNameInput,
        "search_logs": LogSearchInput,
        "scale_service": ScaleInput,
    }
    model = validators.get(tool_name)
    if model is None:
        raise ValueError(f"Tool {tool_name} is not in validation registry")
    try:
        return model(**args).model_dump()
    except ValidationError as exc:
        raise ValueError(f"Invalid args for {tool_name}: {exc}") from exc


def enforce_tool_guardrail(agent: str, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Застосувати allowlist та argument validation."""
    if not tool_allowed(agent, tool_name):
        raise PermissionError(f"Agent {agent} is not allowed to call {tool_name}")
    return validate_tool_args(tool_name, args)


def redact_pii(text: str) -> str:
    """Замаскувати email, телефони, bearer tokens та credential-подібні значення."""
    text = re.sub(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "[REDACTED_EMAIL]",
        text,
    )
    text = re.sub(
        r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)",
        "[REDACTED_PHONE]",
        text,
    )
    text = re.sub(
        r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}",
        "Bearer [REDACTED_TOKEN]",
        text,
    )
    text = re.sub(
        r"(?i)\b(api[_-]?key|password|secret|token)\s*[:=]\s*[^\s,;]+",
        r"\1=[REDACTED]",
        text,
    )
    return text
