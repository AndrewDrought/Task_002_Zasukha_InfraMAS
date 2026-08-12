from guardrails import TOOL_PERMISSIONS


def test_minimum_three_specialist_roles():
    roles = {"monitor_agent", "log_analyzer", "action_agent"}
    assert roles.issubset(TOOL_PERMISSIONS)


def test_coordinator_has_no_risky_tools():
    assert "restart_service" not in TOOL_PERMISSIONS["coordinator"]
    assert "scale_service" not in TOOL_PERMISSIONS["coordinator"]
