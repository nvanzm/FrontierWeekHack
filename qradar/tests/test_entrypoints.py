"""
Smoke tests: every challenge script must work as a real program, offline. Tests that call main() directly cannot
see a lost `if __name__ == "__main__"` block or a broken import path, so these start each script as a subprocess,
from its own folder, the way the READMEs tell people to run it.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

QRADAR_DIR = Path(__file__).resolve().parents[1]

ENTRYPOINTS = [
    ("challenge-1-build", ["agents.py", "--offline"], "Done:"),
    ("challenge-1-build", ["check_sources.py"], "source check"),
    ("challenge-2-monitor", ["monitor.py", "--local"], "Monitoring is active"),
    ("challenge-3-evaluate", ["evaluate.py", "--offline"], "Q-Radar (multi-agent)"),
    ("challenge-4-deploy", ["deploy.py", "--offline", "--inject-error", "--skip-workflow"], "Q-RADAR MARKET REPORT"),
]


@pytest.mark.parametrize("folder, args, expected", ENTRYPOINTS, ids=[e[1][0] for e in ENTRYPOINTS])
def test_script_runs_as_a_program(folder, args, expected, tmp_path):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "QRADAR_BACKEND": "offline"}
    env.pop("PROJECT_CONNECTION_STRING", None)  # never reach for Azure from a smoke test
    result = subprocess.run(
        [sys.executable, args[0], *args[1:]],
        cwd=QRADAR_DIR / folder,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
    )
    assert result.returncode == 0, result.stderr[-1500:]
    assert expected in result.stdout, f"{args[0]} did not print the expected output:\n{result.stdout[-800:]}"
    assert "Traceback" not in result.stderr


def test_dashboard_renders_without_errors():
    """The Streamlit app, rendered headless (no browser)."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(QRADAR_DIR / "app" / "dashboard.py"), default_timeout=120)
    at.run()
    assert not at.exception
    at.sidebar.button[0].click()
    at.run()
    assert not at.exception and not at.error
