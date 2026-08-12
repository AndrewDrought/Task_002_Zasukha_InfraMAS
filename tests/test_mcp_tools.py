import json

from infra_backend import (
    check_service_impl,
    restart_service_impl,
    scale_service_impl,
    search_logs_impl,
)


def parse(s: str):
    return json.loads(s)


def test_check_service_ok():
    data = parse(check_service_impl("api-gateway"))
    assert data["status"] == "ok"
    assert data["data"]["cpu"] == 92


def test_search_logs_last_10_minutes():
    data = parse(search_logs_impl("api-gateway", "ALL", 10))
    assert data["status"] == "ok"
    assert len(data["data"]["logs"]) >= 3


def test_scale_service_validation_rejects_100():
    data = parse(scale_service_impl("api-gateway", 100))
    assert data["status"] == "error"


def test_restart_unknown_service_error():
    data = parse(restart_service_impl("missing-service"))
    assert data["status"] == "error"
