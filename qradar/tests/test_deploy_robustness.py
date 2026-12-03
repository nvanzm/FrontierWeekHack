"""
Robustness tests for challenge-4 deploy.py, without Azure: LLM output with the wrong shape (a fake runner that
returns crafted data), the claim selection for the Strategy payload and the inline workflow query, and Part B
(polling of the background run, retirement of portal workflows). Fake clients and mock data only.
"""

import copy
import json
import sys
from collections import Counter
from types import SimpleNamespace

import pytest

import agents as A
import deploy as D
import tools as T

EXPECTED_OFFLINE_RECS = [
    ("R1", "werf", "ai_engineer", None),
    ("R2", "werf", "security_engineer", None),
    ("R3", "schoon_bij", "data_scientist", "ai_engineer"),
    ("R4", "monitor", "dotnet_developer", None),
    ("R5", "monitor", "business_analyst", None),
]


class RecordingRunner(A.AgentRunner):
    """Offline runner that records every payload per agent."""

    def __init__(self):
        super().__init__("offline")
        self.payloads = {}

    def run(self, spec, payload, ctx, *args, **kwargs):
        self.payloads.setdefault(spec.key, []).append(copy.deepcopy(payload))
        return super().run(spec, payload, ctx, *args, **kwargs)


class MalformedRunner(A.AgentRunner):
    """Runs the real offline agent (so tools and run state stay realistic), then returns crafted data with the
    wrong shape for the agents in `overrides`, as a model could (valid JSON, wrong shape)."""

    def __init__(self, overrides):
        super().__init__("offline")
        self.overrides = overrides
        self.calls = Counter()

    def run(self, spec, payload, ctx, *args, **kwargs):
        self.calls[spec.key] += 1
        real = super().run(spec, payload, ctx, *args, **kwargs)
        if spec.key not in self.overrides:
            return real
        data = self.overrides[spec.key](ctx, real.data)
        return A.AgentResult(key=spec.key, data=data, text=json.dumps(data, default=str), backend="fake")


@pytest.fixture(scope="module")
def offline_run():
    """One offline run with the demo error; records the payloads and the claims the post-check receives."""
    runner, post_check_claims = RecordingRunner(), []
    original = T.validate_advice

    def recording_validate_advice(ctx, advice, claims):
        post_check_claims.append(len(claims))
        return original(ctx, advice, claims)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(T, "validate_advice", recording_validate_advice)
        report = D.run_qradar(runner=runner, data_mode="mock", inject_error=True, save=False)
    return SimpleNamespace(runner=runner, report=report, post_check_claims=post_check_claims)


# --- unit level: shape coercion -------------------------------------------------------------------

def test_dataset_of_never_raises_on_invalid_arguments(monkeypatch):
    assert D._dataset_of({"args": {"dataset": "vacatures"}}) == "vacancies"
    assert D._dataset_of({"args": {}}) == "vacancies"   # the tool's own default
    for args in ({"dataset": ["vacancies", "tenders"]}, {"dataset": {"naam": "tenders"}}, {"dataset": 5},
                 {"dataset": "beide"}, ["vacancies"]):
        assert D._dataset_of({"args": args}) is None
    # whatever tools._dataset raises for a wrong type (AttributeError before it was hardened), it is caught
    monkeypatch.setattr(D.T, "_dataset", lambda value: value.lower())
    assert D._dataset_of({"args": {"dataset": ["vacancies", "tenders"]}}) is None


def test_sanitize_decision_drops_malformed_items_and_research_rerun():
    options = [{"dataset": "vacancies", "role_id": "ai_engineer", "next_page": 2},
               {"dataset": "tenders", "role_id": "ai_engineer", "next_page": 3}]
    decision = {
        "next_steps": ["trend rerun", None, {"agent": "research", "action": "rerun"},
                       {"agent": ["trend"], "action": "rerun"}, {"agent": "trend", "action": "rerun", "reason": "x"},
                       {"agent": "research", "action": "extra_research"}],
        "extra_research": ["ai_engineer", 7, {"dataset": ["vacancies"], "role_id": "ai_engineer"},
                           {"dataset": "vacancies", "role_id": {"id": "ai_engineer"}},
                           {"dataset": "vacancies", "role_id": "ai_engineer", "page": 99},
                           {"dataset": "vacancies", "role_id": "ai_engineer"},
                           {"dataset": "tenders", "role_id": "ai_engineer"}],
    }
    out = D.sanitize_decision(decision, options, budget=1)
    assert out["next_steps"] == [{"agent": "trend", "action": "rerun", "reason": "x"},
                                 {"agent": "research", "action": "extra_research"}]
    assert out["extra_research"] == [{"dataset": "vacancies", "role_id": "ai_engineer", "page": 2}]

    single = D.sanitize_decision({"next_steps": {"agent": "financial", "action": "rerun"},
                                  "extra_research": {"dataset": "tenders", "role_id": "ai_engineer"}}, options, 5)
    assert single == {"next_steps": [{"agent": "financial", "action": "rerun"}],
                      "extra_research": [{"dataset": "tenders", "role_id": "ai_engineer", "page": 3}]}
    for not_a_decision in (None, ["geen", "dict"], "rerun"):
        assert D.sanitize_decision(not_a_decision, options, 5) == {"next_steps": [], "extra_research": []}


def test_normalise_advice_coerces_wrong_shapes():
    advice = D.normalise_advice({
        "recommendations": ["R1", None,
                            {"id": "X", "action": "werf", "role_id": "ai_engineer", "text": None,
                             "claim_refs": "C-VAC-ai_engineer-growth",
                             "source_ids": [{"id": "S-1"}, None, " S-2 ", ""]},
                            {"action": None, "role_id": 7, "text": ["Zin een.", "Zin twee."], "claim_refs": None}],
        "rationale": None, "confidence": "Hoog"})
    first, second = advice["recommendations"]
    assert (first["id"], second["id"]) == ("R1", "R2")
    assert first["text"] == "" and first["claim_refs"] == ["C-VAC-ai_engineer-growth"]
    assert len(first["source_ids"]) == 2 and "S-2" in first["source_ids"]
    assert all(isinstance(s, str) for s in first["source_ids"])
    assert second["action"] == "" and second["role_id"] == "7" and second["to_role_id"] is None
    assert second["text"] == "Zin een. Zin twee." and second["claim_refs"] == [] and second["source_ids"] == []
    assert advice["rationale"] == "" and advice["confidence"] == "hoog"

    assert D.normalise_advice({"confidence": "zeer hoog"})["confidence"] == "laag"
    assert D.normalise_advice(None) == {"recommendations": [], "rationale": "", "confidence": "laag"}
    single = D.normalise_advice({"recommendations": {"action": "geen_advies", "text": "Geen advies."}})
    assert [r["action"] for r in single["recommendations"]] == ["geen_advies"]

    # well-formed (offline) advice passes through unchanged, key order included (identical report JSON)
    good = {"recommendations": [{"action": "monitor", "role_id": "ai_engineer", "to_role_id": None, "text": "t",
                                 "claim_refs": ["C-1"], "id": "R1", "source_ids": ["S-1"]}],
            "rationale": "r", "sources": ["S-1"], "confidence": "middel"}
    out = D.normalise_advice(copy.deepcopy(good))
    assert out == good and list(out["recommendations"][0]) == list(good["recommendations"][0])


def test_normalise_statements_keeps_only_dicts_with_text_and_refs():
    out = D.normalise_statements(["losse tekst", None, {"text": None, "claim_refs": "C-VAC-ai_engineer-count"},
                                  {"text": "ok", "claim_refs": [{"id": 1}, None]}])
    assert len(out) == 2
    assert out[0] == {"text": "", "claim_refs": ["C-VAC-ai_engineer-count"]}
    assert out[1]["text"] == "ok" and len(out[1]["claim_refs"]) == 1
    assert all(isinstance(r, str) for s in out for r in s["claim_refs"])
    assert D.normalise_statements({"text": "x", "claim_refs": []}) == [{"text": "x", "claim_refs": []}]
    assert D.normalise_statements(None) == []


# --- run level: a fake runner with malformed output -------------------------------------------------

def _malformed_overrides():
    def research(ctx, real):
        return {"queries_used": "alles", "sources": None, "coverage_notes": ["Dekking ok.", None]}

    def trend(ctx, real):
        # the model calls compute_demand_stats for both datasets at once: logged with a list argument
        ctx.call_tool("compute_demand_stats", {"dataset": ["vacancies", "tenders"]}, agent="trend")
        return {"interpretation": ["Losse tekst zonder claims.",
                                   {"text": None, "claim_refs": "C-VAC-ai_engineer-count"},
                                   {"text": "Onbekende claim.", "claim_refs": [{"id": "C-VAC-x"}]}],
                "uncertainty_notes": "geen", "classified": "nul"}

    def validation(ctx, real):
        return {"pass": "false", "issues": "geen", "needs_more_research": "alles", "judgement": ["Niet", "akkoord."]}

    def orchestrator(ctx, real):
        return {"next_steps": ["trend rerun", {"agent": "research", "action": "rerun", "reason": "meer data"}],
                "extra_research": ["ai_engineer", {"dataset": ["vacancies"], "role_id": "ai_engineer"}]}

    def strategy(ctx, real):
        return {"recommendations": [
            "R1",
            {"action": "geen_advies"},
            {"action": "werf", "role_id": "ai_engineer", "text": None, "claim_refs": "C-VAC-ai_engineer-count",
             "source_ids": [{"id": "S-VAC-role.ai_engineer"}]},
            {"action": "monitor", "role_id": "ai_engineer", "text": "Monitor AI Engineer.",
             "claim_refs": "C-VAC-ai_engineer-count", "source_ids": "S-VAC-role.ai_engineer"},
            copy.deepcopy(real["recommendations"][0]),   # the deterministic advice: valid by construction
        ], "rationale": None, "sources": "alles", "confidence": "Hoog"}

    return {"research": research, "trend": trend, "validation": validation, "orchestrator": orchestrator,
            "strategy": strategy}


def test_run_qradar_survives_malformed_llm_output_and_keeps_only_validated_output(capsys):
    runner = MalformedRunner(_malformed_overrides())
    report = D.run_qradar(runner=runner, data_mode="mock", save=False)

    # B10: a "research" rerun without extra research is dropped, so the loop stops instead of re-validating
    assert len(report["iterations"]) == 1
    assert runner.calls["validation"] == 1 and runner.calls["orchestrator"] == 1
    assert report["iterations"][0]["decision"] == {"next_steps": [], "extra_research": []}
    assert any("Geen zinvol aanvullend onderzoek" in e["detail"] for e in report["events"])

    # layer 2 and research output coerced
    assert report["validation"]["llm"]["pass"] is False
    assert report["validation"]["llm"]["judgement"] == "Niet akkoord."
    assert report["iterations"][0]["coverage_notes"] == "Dekking ok."

    # statements: the bare string is dropped, the rest has text/claim_refs of the right type
    statements = report["interpretation"]
    assert len(statements) == 2 and all(isinstance(s["text"], str) for s in statements)
    assert statements[0]["claim_refs"] == ["C-VAC-ai_engineer-count"] and statements[0]["validated"]
    assert not statements[1]["validated"]

    # strategy: only recommendations that passed the post-check, every field of the right type
    strategy = report["strategy"]
    valid_ids = {r["id"] for r in strategy["recommendations"]}
    assert valid_ids == set(strategy["check"]["valid_ids"]) == {"R1", "R3", "R4"}
    assert [r["id"] for r in strategy["rejected"]] == ["R2"]   # werf with a dict as source id
    validated = {c["claim_id"] for c in report["claims"] if c["validated"]}
    for rec in strategy["recommendations"]:
        assert isinstance(rec["text"], str) and set(rec["claim_refs"]) <= validated
        assert all(isinstance(s, str) for s in rec["source_ids"])
    monitor = next(r for r in strategy["recommendations"] if r["action"] == "monitor")
    assert monitor["source_ids"] == ["S-VAC-role.ai_engineer"]
    assert strategy["rationale"] == ""
    assert strategy["confidence"] == "middel"   # "Hoog" from the model, capped because validation did not pass

    # consumers of the report do not crash
    D.print_report(report)
    out = capsys.readouterr().out
    assert "R1 [geen_advies]" in out and "claims: -" in out
    assert [{k: r[k] for k in ("action", "role_id", "text", "claim_refs")} for r in strategy["recommendations"]]
    json.dumps(report, ensure_ascii=False, default=str)


# --- offline behaviour and payload sizes ------------------------------------------------------------

def test_offline_advice_is_unchanged_with_the_trimmed_strategy_payload(offline_run):
    report, payload = offline_run.report, offline_run.runner.payloads["strategy"][0]
    recs = [(r["id"], r["action"], r["role_id"], r.get("to_role_id")) for r in report["strategy"]["recommendations"]]
    assert recs == EXPECTED_OFFLINE_RECS and not report["strategy"]["rejected"]

    claims = payload["claims"]
    assert claims and all("text" not in c for c in claims)
    assert not [c for c in claims if "-skill." in c["claim_id"]]
    assert {(c["dataset"], c["metric"]) for c in claims} == {
        ("vacancies", "n_eff"), ("vacancies", "vraag_index"), ("vacancies", "growth_pct"),
        ("tenders", "growth_pct"), ("financial", "margin_pct")}
    assert all(c["claim_id"].endswith("-margin_pct-base") for c in claims if c["dataset"] == "financial")

    size = report["metrics"]["payload_chars"]["strategy"]
    assert size == len(json.dumps(payload, ensure_ascii=False, default=str))
    assert size < 30000   # was ~62K characters with every claim and its text

    # the post-check still receives ALL valid claims, not only the ones in the payload
    assert offline_run.post_check_claims[0] == sum(c["validated"] for c in report["claims"]) > len(claims)


def test_build_inline_query_selects_claims_by_dataset_and_metric(offline_run):
    report = offline_run.report

    def inline_claims(rep):
        return json.loads(D.build_inline_query(rep).split("PAYLOAD (JSON):\n", 1)[1])["claims"]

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
    monkeypatch.setattr(D.time, "sleep", lambda seconds: None)
    monkeypatch.delenv("QRADAR_WORKFLOW_POLL_S", raising=False)

    def install(states):
        client = FakeProjectClient(states)
        monkeypatch.setattr(projects, "AIProjectClient", lambda **kwargs: client)
        return client

    return install


def test_portal_workflow_stops_on_incomplete_and_prints_the_reason(portal, offline_run, capsys):
    client = portal([_response("in_progress"),
                     _response("incomplete", output_text="Deels advies",
                               incomplete_details=SimpleNamespace(reason="max_output_tokens"))])
    assert D.run_portal_workflow("qradar-linear-workflow", offline_run.report) == "Deels advies"
    assert client.retrieved == 2   # terminal status: no waiting for the rest of the window
    assert "max_output_tokens" in capsys.readouterr().out
    assert client.deleted == ["conv-wf"] and client.closed


def test_portal_workflow_prints_the_error_of_a_failed_run(portal, offline_run, capsys):
    client = portal([_response("failed", error=SimpleNamespace(code="server_error", message="Workflow retired."))])
    D.run_portal_workflow("qradar-linear-workflow", offline_run.report)
    out = capsys.readouterr().out
    assert "server_error" in out and "Workflow retired." in out
    assert client.retrieved == 1 and client.deleted == ["conv-wf"] and client.closed


def test_portal_workflow_keeps_the_conversation_while_the_run_is_busy(portal, offline_run, capsys, monkeypatch):
    client = portal([_response("in_progress")])
    assert D.run_portal_workflow("qradar-linear-workflow", offline_run.report) == ""
    assert client.retrieved == 30   # default window of 240 s at one poll per 8 s
    assert client.deleted == [] and client.closed
    assert "QRADAR_WORKFLOW_POLL_S" in capsys.readouterr().out

    monkeypatch.setenv("QRADAR_WORKFLOW_POLL_S", "16")
    client = portal([_response("in_progress")])
    D.run_portal_workflow("qradar-linear-workflow", offline_run.report)
    assert client.retrieved == 2 and client.deleted == []


def test_portal_workflow_deletes_the_conversation_when_no_run_started(portal, offline_run):
    client = portal([_response("completed")])

    def refuse(**kwargs):
        raise RuntimeError("workflow agent not found")

    client.openai.responses.create = refuse
    with pytest.raises(RuntimeError):
        D.run_portal_workflow("qradar-linear-workflow", offline_run.report)
    assert client.deleted == ["conv-wf"] and client.closed


def test_workflow_poll_window_is_configurable(monkeypatch):
    monkeypatch.delenv("QRADAR_WORKFLOW_POLL_S", raising=False)
    assert D.workflow_poll_window_s() == 240
    monkeypatch.setenv("QRADAR_WORKFLOW_POLL_S", "600")
    assert D.workflow_poll_window_s() == 600
    monkeypatch.setenv("QRADAR_WORKFLOW_POLL_S", "geen getal")
    assert D.workflow_poll_window_s() == 240


def test_create_workflow_agent_closes_the_client_when_creation_fails(portal):
    client = portal([_response("completed")])

    def refuse(**kwargs):
        raise RuntimeError("Workflows are retired.")

    client.agents = SimpleNamespace(create_version=refuse)
    with pytest.raises(RuntimeError):
        D.create_workflow_agent("qradar-linear-workflow")
    assert client.closed


def _fake_main(monkeypatch, offline_report, run_qradar=None, create_workflow_agent=None):
    closed = []
    runner = SimpleNamespace(backend="foundry", close=lambda: closed.append(True))
    monkeypatch.setattr(D.A, "AgentRunner", lambda backend=None: runner)
    monkeypatch.setattr(D, "ensure_agents_deployed", lambda runner, redeploy=False: [])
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
    assert "Q-RADAR MARKTRAPPORT" in out and "Part B (portal-workflow) is mislukt" in out
    assert "1 december 2026" in out and "Microsoft Agent Framework" in out and D.WORKFLOW_MIGRATION_URL in out
    assert closed == [True]


def test_main_closes_the_runner_when_part_a_fails(monkeypatch, offline_run):
    def broken(**kwargs):
        raise RuntimeError("Part A kapot")

    closed = _fake_main(monkeypatch, offline_run.report, run_qradar=broken)
    with pytest.raises(RuntimeError):
        D.main()
    assert closed == [True]
