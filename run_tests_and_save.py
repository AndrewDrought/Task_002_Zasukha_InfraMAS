"""Запустити pytest -v і зберегти фактичний stdout у pytest_output.txt."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

result = subprocess.run(
    [sys.executable, "-m", "pytest", "-v"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
)

output = result.stdout + ("\nSTDERR:\n" + result.stderr if result.stderr else "")
Path("pytest_output.txt").write_text(output, encoding="utf-8")
print(output)
raise SystemExit(result.returncode)
