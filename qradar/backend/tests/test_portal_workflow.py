"""
Part B (portal_workflow.py): the inline query, the polling of the background run, the cleanup, and the retirement
of portal workflows. Fake clients and mock data only: no credentials, no network, no sleeping.
"""

import copy
import json
from collections import Counter
from types import SimpleNamespace

import pytest

from qradar_core import portal_workflow as PW


def test_build_inline_query_selects_claims_by_dataset_and_metric(offline_run):
    report = offline_run.report

    def inline_claims(rep):
        return json.loads(PW.build_inline_query(rep).split("PAYLOAD (JSON):\n", 1)[1])["claims"]

    claims = inline_claims(report)
    ids = [c["claim_id"] for c in claims]
    by_prefix = Counter(i.split("-")[1] for i in ids)
    assert by_prefix["VAC"] and by_prefix["TND"] and by_prefix["FIN"]   # was 58 VAC, 2 TND and 0 FIN
    assert all(i.endswith(("-count", "-index", "-growth")) for i in ids if i.startswith("C-VAC-"))
    assert all(i.endswith("-growth") for i in ids if i.startswith("C-TND-"))
    assert all(i.endswith("-margin_pct-base") for i in ids if i.startswith("C-FIN-"))
    assert not [i for i in ids if "-skill." in i]
    tender_growth = [c for c in report["claims"] if c["claim_id"].startswith("C-TND-")
                     and c["claim_id"].endswith("-growth") and c["validated"]]
    assert by_prefix["TND"] == len(tender_growth)
    assert all("text" not in c and c["source_ids"] for c in claims)

    # claims that did not pass validation never reach the workflow
    unvalidated = copy.deepcopy(report)
    target = next(c for c in unvalidated["claims"] if c["claim_id"].startswith("C-FIN-"))
    target["validated"] = False
    assert target["claim_id"] not in [c["claim_id"] for c in inline_claims(unvalidated)]


# --- Part B: polling, cleanup and retirement --------------------------------------------------------

def _response(status, output_text="", error=None, incomplete_details=None):
    return SimpleNamespace(id="resp-1", status=status, output_text=output_text, error=error,
                           incomplete_details=incomplete_details, usage=SimpleNamespace(total_tokens=42))


class FakeProjectClient:
    """Stands in for AIProjectClient: scripted states of the background run; records the cleanup."""

    def __init__(self, states):
        self.states = list(states)
        self.retrieved, self.deleted, self.closed = 0, [], False
        self.openai = SimpleNamespace(
            conversations=SimpleNamespace(create=lambda: SimpleNamespace(id="conv-wf"),
                                          delete=lambda conversation_id: self.deleted.append(conversation_id)),
            responses=SimpleNamespace(create=lambda **kwargs: _response("queued"), retrieve=self._retrieve))

    def _retrieve(self, response_id):
        self.retrieved += 1
        return self.states.pop(0) if len(self.states) > 1 else self.states[0]

    def get_openai_client(self):
        return self.openai

    def close(self):
        self.closed = True


@pytest.fixture
def portal(monkeypatch):
    """Install a FakeProjectClient for Part B: no credentials, no network and no real sleeping."""
    projects = pytest.importorskip("azure.ai.projects")
    identity = pytest.importorskip("azure.identity")
    monkeypatch.setattr(identity, "DefaultAzureCredential", lambda: None)
    monkeypatch.setattr(PW.time, "sleep", lambda seconds: None)
    monkeypatch.delenv("QRADAR_WORKFLOW_POLL_S", raising=False)

    def install(states):
        client = FakeProjectClient(states)
        monkeypatch.setattr(projects, "AIProjectClient", lambda **kwargs: client)
        return client

    return install


def test_portal_workflow_stops_on_incomplete_and_prints_the_reason(portal, offline_run, capsys):
    client = portal([_response("in_progress"),
                     _response("incomplete", output_text="Partial advice",
                               incomplete_details=SimpleNamespace(reason="max_output_tokens"))])
    assert PW.run_portal_workflow("qradar-linear-workflow", offline_run.report) == "Partial advice"
    assert client.retrieved == 2   # terminal status: no waiting for the rest of the window
    assert "max_output_tokens" in capsys.readouterr().out
    assert client.deleted == ["conv-wf"] and client.closed


def test_portal_workflow_prints_the_error_of_a_failed_run(portal, offline_run, capsys):
    client = portal([_response("failed", error=SimpleNamespace(code="server_error", message="Workflow retired."))])
    PW.run_portal_workflow("qradar-linear-workflow", offline_run.report)
    out = capsys.readouterr().out
    assert "server_error" in out and "Workflow retired." in out
    assert client.retrieved == 1 and client.deleted == ["conv-wf"] and client.closed


def test_portal_workflow_keeps_the_conversation_while_the_run_is_busy(portal, offline_run, capsys, monkeypatch):
    client = portal([_response("in_progress")])
    assert PW.run_portal_workflow("qradar-linear-workflow", offline_run.report) == ""
    assert client.retrieved == 30   # default window of 240 s at one poll per 8 s
    assert client.deleted == [] and client.closed
    assert "QRADAR_WORKFLOW_POLL_S" in capsys.readouterr().out

    monkeypatch.setenv("QRADAR_WORKFLOW_POLL_S", "16")
    client = portal([_response("in_progress")])
    PW.run_portal_workflow("qradar-linear-workflow", offline_run.report)
    assert client.retrieved == 2 and client.deleted == []


def test_portal_workflow_deletes_the_conversation_when_no_run_started(portal, offline_run):
    client = portal([_response("completed")])

    def refuse(**kwargs):
        raise RuntimeError("workflow agent not found")

    client.openai.responses.create = refuse
    with pytest.raises(RuntimeError):
        PW.run_portal_workflow("qradar-linear-workflow", offline_run.report)
    assert client.deleted == ["conv-wf"] and client.closed


def test_workflow_poll_window_is_configurable(monkeypatch):
    monkeypatch.delenv("QRADAR_WORKFLOW_POLL_S", raising=False)
    assert PW.workflow_poll_window_s() == 240
    monkeypatch.setenv("QRADAR_WORKFLOW_POLL_S", "600")
    assert PW.workflow_poll_window_s() == 600
    monkeypatch.setenv("QRADAR_WORKFLOW_POLL_S", "not a number")
    assert PW.workflow_poll_window_s() == 240


def test_create_workflow_agent_closes_the_client_when_creation_fails(portal):
    client = portal([_response("completed")])

    def refuse(**kwargs):
        raise RuntimeError("Workflows are retired.")

    client.agents = SimpleNamespace(create_version=refuse)
    with pytest.raises(RuntimeError):
        PW.create_workflow_agent("qradar-linear-workflow")
    assert client.closed
