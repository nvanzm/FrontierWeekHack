"""
Smoke tests: every challenge program must work as a real program, offline. Tests that call main() directly cannot
see a lost `if __name__ == "__main__"` block or a broken import, so these start each program as a subprocess from
the scenario root, with the command its README gives.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

QRADAR_DIR = Path(__file__).resolve().parents[1]

ENTRYPOINTS = [
    ("challenge-1-build/agents.py", ["--offline"], "Done:"),
    ("challenge-1-build/check_sources.py", [], "source check"),
    ("challenge-2-monitor/monitor.py", ["--local"], "Monitoring is active"),
    ("challenge-3-evaluate/evaluate.py", ["--offline"], "Q-Radar (multi-agent)"),
    ("challenge-4-deploy/deploy.py", ["--offline", "--inject-error", "--skip-workflow"], "Q-RADAR MARKET REPORT"),
]


@pytest.mark.parametrize("program, args, expected", ENTRYPOINTS, ids=[e[0] for e in ENTRYPOINTS])
def test_program_runs_as_a_program(program, args, expected, tmp_path):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "QRADAR_BACKEND": "offline"}
    env.pop("PROJECT_CONNECTION_STRING", None)  # never reach for Azure from a smoke test
    result = subprocess.run(
        [sys.executable, program, *args],
        cwd=QRADAR_DIR,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
    )
    assert result.returncode == 0, result.stderr[-1500:]
    assert expected in result.stdout, f"{program} did not print the expected output:\n{result.stdout[-800:]}"
    assert "Traceback" not in result.stderr
