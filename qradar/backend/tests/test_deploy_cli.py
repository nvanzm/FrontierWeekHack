"""The deploy.py CLI: a failed first Foundry call ends in a clear message (not a raw azure-core traceback),
Part B is optional, and the runner is always closed."""

import sys
from types import SimpleNamespace

import pytest

from cli import deploy as D
from qradar_core import agents as A
from qradar_core import portal_workflow as PW


class FakeHttpError(Exception):
    def __init__(self, status_code, message="boom"):
        super().__init__(message)
        self.status_code = status_code


@pytest.mark.parametrize("status, expected", [
    (401, "az login"), (403, "Foundry User"), (404, "PROJECT_CONNECTION_STRING"), (429, "TPM"), (None, "--offline"),
])
def test_explain_foundry_error_gives_a_hint_per_status(status, expected):
    text = A.explain_foundry_error(FakeHttpError(status))
    assert expected in text and "--offline" in text and "FakeHttpError" in text


def test_deploy_main_prints_a_clear_message_and_exits_when_the_first_foundry_call_fails(monkeypatch, capsys):
    class BrokenRunner:
        backend = "foundry"
        closed = False

        def __init__(self, *args, **kwargs):
            pass

        def ensure_agents(self, *args, **kwargs):
            raise FakeHttpError(403, "AuthorizationFailed")

        def close(self):
            BrokenRunner.closed = True

    monkeypatch.setattr(A, "AgentRunner", BrokenRunner)
    monkeypatch.setattr(sys, "argv", ["deploy.py"])
    with pytest.raises(SystemExit) as exit_info:
        D.main()
    out = capsys.readouterr().out
    assert exit_info.value.code == 1 and "Foundry User" in out and "Traceback" not in out
    assert BrokenRunner.closed   # the runner is closed even though the first call failed


def test_skip_workflow_message_is_not_misleading(monkeypatch, capsys):
    class OfflineLike:
        backend = "offline"

        def __init__(self, *args, **kwargs):
            pass

        def close(self):
            pass

    monkeypatch.setattr(A, "AgentRunner", OfflineLike)
    monkeypatch.setattr(D, "run_qradar", lambda **kw: {"run_id": "x"})
    monkeypatch.setattr(D.ReportPrinter, "print", lambda self, report: None)
    monkeypatch.setattr(sys, "argv", ["deploy.py", "--offline", "--skip-workflow"])
    D.main()
    assert "--skip-workflow" in capsys.readouterr().out


def _fake_main(monkeypatch, offline_report, run_qradar=None, create_workflow_agent=None):
    closed = []
    runner = SimpleNamespace(backend="foundry", close=lambda: closed.append(True))
    monkeypatch.setattr(D.A, "AgentRunner", lambda backend=None: runner)
    monkeypatch.setattr(D.AgentDeployer, "ensure", lambda self, redeploy=False: [])
    monkeypatch.setattr(D, "run_qradar", run_qradar or (lambda **kwargs: offline_report))
    if create_workflow_agent:
        monkeypatch.setattr(D, "create_workflow_agent", create_workflow_agent)
    monkeypatch.setattr(sys, "argv", ["deploy.py"])
    return closed


def test_main_reports_a_part_b_failure_and_keeps_part_a(monkeypatch, capsys, offline_run):
    def retired(name):
        raise RuntimeError("(UserError) workflow agents are not supported")

    closed = _fake_main(monkeypatch, offline_run.report, create_workflow_agent=retired)
    D.main()   # must not raise: Part B is optional
    out = capsys.readouterr().out
    assert "Q-RADAR MARKET REPORT" in out and "Part B (portal workflow) failed" in out
    assert "1 December 2026" in out and "Microsoft Agent Framework" in out and PW.WORKFLOW_MIGRATION_URL in out
    assert closed == [True]


def test_main_closes_the_runner_when_part_a_fails(monkeypatch, offline_run):
    def broken(**kwargs):
        raise RuntimeError("Part A broken")

    closed = _fake_main(monkeypatch, offline_run.report, run_qradar=broken)
    with pytest.raises(RuntimeError):
        D.main()
    assert closed == [True]
