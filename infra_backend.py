"""Mock backend для DevOps MCP tools.

Цей модуль не залежить від MCP і тому зручний для unit-тестів.
MCP-сервер лише експонує ці функції назовні.
"""
from __future__ import annotations

import json
import uuid
from typing import Literal

from pydantic import BaseModel, Field, field_validator


SERVICES = {
    "api-gateway": {
        "status": "degraded",
        "cpu": 92,
        "memory": 74,
        "uptime_hours": 386,
        "replicas": 2,
        "p95_ms": 5280,
    },
    "auth-service": {
        "status": "degraded",
        "cpu": 88,
        "memory": 69,
        "uptime_hours": 221,
        "replicas": 2,
        "p95_ms": 4600,
    },
    "billing-service": {
        "status": "healthy",
        "cpu": 43,
        "memory": 58,
        "uptime_hours": 710,
        "replicas": 3,
        "p95_ms": 320,
    },
}

LOGS = {
    "api-gateway": [
        {"minutes_ago": 2, "level": "ERROR", "message": "upstream timeout auth-service; response=504"},
        {"minutes_ago": 4, "level": "WARN", "message": "p95 response time exceeded 5s"},
        {"minutes_ago": 7, "level": "WARN", "message": "connection pool utilization 94%"},
        {"minutes_ago": 9, "level": "INFO", "message": "traffic spike 1450 req/s"},
    ],
    "auth-service": [
        {"minutes_ago": 3, "level": "ERROR", "message": "database connection acquisition timeout"},
        {"minutes_ago": 8, "level": "WARN", "message": "worker saturation 96%"},
    ],
}


class ServiceNameInput(BaseModel):
    """Параметри читання стану сервісу."""

    name: str = Field(min_length=2, max_length=64, description="Назва сервісу, наприклад api-gateway")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip().lower()
        if not re_match_service(value):
            raise ValueError("Назва сервісу має містити лише a-z, 0-9, дефіс або підкреслення")
        return value


class LogSearchInput(BaseModel):
    """Параметри пошуку логів."""

    service: str = Field(min_length=2, max_length=64, description="Назва сервісу")
    level: Literal["ALL", "DEBUG", "INFO", "WARN", "ERROR"] = Field(
        default="ALL", description="Мінімальний рівень/фільтр логів"
    )
    minutes: int = Field(ge=1, le=1440, description="Глибина пошуку в хвилинах")

    @field_validator("service")
    @classmethod
    def validate_service(cls, value: str) -> str:
        value = value.strip().lower()
        if not re_match_service(value):
            raise ValueError("Некоректна назва сервісу")
        return value


class ScaleInput(BaseModel):
    """Параметри масштабування сервісу."""

    name: str = Field(min_length=2, max_length=64, description="Назва сервісу")
    replicas: int = Field(ge=1, le=10, description="Нова кількість реплік від 1 до 10")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip().lower()
        if not re_match_service(value):
            raise ValueError("Некоректна назва сервісу")
        return value


def re_match_service(value: str) -> bool:
    import re
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,63}", value))


def ok(data: dict | list) -> str:
    return json.dumps({"status": "ok", "data": data}, ensure_ascii=False)


def error(message: str) -> str:
    return json.dumps({"status": "error", "error": message}, ensure_ascii=False)


def check_service_impl(name: str) -> str:
    """Повернути mock-статус сервісу."""
    try:
        args = ServiceNameInput(name=name)
    except Exception as exc:
        return error(str(exc))

    data = SERVICES.get(args.name)
    if not data:
        return error(f"Service {args.name} not found")
    return ok({"name": args.name, **data})


def search_logs_impl(service: str, level: str = "ALL", minutes: int = 10) -> str:
    """Повернути mock-логи за часовим вікном."""
    try:
        args = LogSearchInput(service=service, level=level.upper(), minutes=minutes)
    except Exception as exc:
        return error(str(exc))

    service_logs = LOGS.get(args.service)
    if service_logs is None:
        return error(f"Service {args.service} not found")

    rows = [
        row for row in service_logs
        if row["minutes_ago"] <= args.minutes
        and (args.level == "ALL" or row["level"] == args.level)
    ]
    return ok({
        "service": args.service,
        "level": args.level,
        "minutes": args.minutes,
        "logs": rows,
    })


def restart_service_impl(name: str) -> str:
    """Імітувати restart сервісу. Реальної інфраструктури не змінює."""
    try:
        args = ServiceNameInput(name=name)
    except Exception as exc:
        return error(str(exc))
    if args.name not in SERVICES:
        return error(f"Service {args.name} not found")
    return ok({
        "action_id": f"restart-{uuid.uuid4().hex[:10]}",
        "name": args.name,
        "action": "restart",
        "result": "restart_simulated",
    })


def scale_service_impl(name: str, replicas: int) -> str:
    """Імітувати scaling сервісу. Реальної інфраструктури не змінює."""
    try:
        args = ScaleInput(name=name, replicas=replicas)
    except Exception as exc:
        return error(str(exc))
    if args.name not in SERVICES:
        return error(f"Service {args.name} not found")
    previous = SERVICES[args.name]["replicas"]
    return ok({
        "action_id": f"scale-{uuid.uuid4().hex[:10]}",
        "name": args.name,
        "action": "scale",
        "previous_replicas": previous,
        "replicas": args.replicas,
        "result": "scale_simulated",
    })
