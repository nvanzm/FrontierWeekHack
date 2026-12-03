"""The first Foundry call must end in a clear message, not a raw azure-core traceback."""

import sys
from types import SimpleNamespace

import pytest

import agents as A
import deploy as D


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
    monkeypatch.setattr(D, "print_report", lambda report: None)
    monkeypatch.setattr(sys, "argv", ["deploy.py", "--offline", "--skip-workflow"])
    D.main()
    assert "--skip-workflow" in capsys.readouterr().out
