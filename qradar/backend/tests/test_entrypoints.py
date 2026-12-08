"""
Smoke tests: every CLI module must work as a real program, offline. Tests that call main() directly cannot
see a lost `if __name__ == "__main__"` block or a broken import path, so these start each module as a subprocess
from the backend folder (`python -m cli.deploy ...`), the way the docs tell people to run it.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]

ENTRYPOINTS = [
    (["qradar_core.agents", "--offline"], "Done:"),
    (["cli.check_sources"], "source check"),
    (["cli.monitor", "--local"], "Monitoring is active"),
    (["cli.evaluate", "--offline"], "Q-Radar (multi-agent)"),
    (["cli.deploy", "--offline", "--inject-error", "--skip-workflow"], "Q-RADAR MARKET REPORT"),
]


@pytest.mark.parametrize("args, expected", ENTRYPOINTS, ids=[e[0][0] for e in ENTRYPOINTS])
def test_module_runs_as_a_program(args, expected, tmp_path):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "QRADAR_BACKEND": "offline"}
    env.pop("PROJECT_CONNECTION_STRING", None)  # never reach for Azure from a smoke test
    result = subprocess.run(
        [sys.executable, "-m", *args],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
    )
    assert result.returncode == 0, result.stderr[-1500:]
    assert expected in result.stdout, f"{args[0]} did not print the expected output:\n{result.stdout[-800:]}"
    assert "Traceback" not in result.stderr

