"""Перевірка обов'язкових локальних артефактів перед здачею."""
from __future__ import annotations

from pathlib import Path

required = [
    "mcp_server.py",
    "langgraph_mas.py",
    "crewai_mas.py",
    "guardrails.py",
    "README.md",
    "pytest_output.txt",
]

missing = [name for name in required if not Path(name).exists()]
if missing:
    raise SystemExit(f"Missing: {missing}")

if not Path("tests").exists():
    raise SystemExit("Missing tests directory")

print("OK: mandatory code artifacts exist.")
