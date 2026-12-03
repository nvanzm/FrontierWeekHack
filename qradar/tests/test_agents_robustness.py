"""
Robustness tests for agents.py with FAKE clients (no network, no Azure):
- normalize_output: valid JSON with the wrong shape is coerced per agent, unusable output raises ValueError
- AgentRunner.run: normalised Foundry output, and tokens of a failed attempt are kept when the fallback runs
- JSON mode: part of spec_hash, recorded in metadata, and only an HTTP 400 falls back to non-JSON mode
"""

import copy
import dataclasses
import json
import sys
from types import SimpleNamespace

import pytest
from azure.core.exceptions import ClientAuthenticationError, HttpResponseError

import agents as A
import tools as T


# =============================================================================
# Fakes
# =============================================================================

class FakeResponses:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.script.pop(0)


class FakeConversations:
    def create(self):
        return SimpleNamespace(id="conv-1")

    def delete(self, conversation_id):
        pass


def reply(output=(), text="", tokens=(10, 5)):
    return SimpleNamespace(output=list(output), output_text=text,
                           usage=SimpleNamespace(input_tokens=tokens[0], output_tokens=tokens[1]))


def tool_call(name, args, call_id):
    return SimpleNamespace(type="function_call", name=name, arguments=json.dumps(args), call_id=call_id)


def make_runner(script):
    runner = A.AgentRunner("offline")
    runner.backend = "foundry"
    runner._openai = SimpleNamespace(responses=FakeResponses(script), conversations=FakeConversations())
    return runner


class FakeHttpResponse:
    """Just enough of an azure-core HTTP response for HttpResponseError(response=...)."""

    def __init__(self, status_code, reason):
        self.status_code, self.reason = status_code, reason
        self.headers, self.request = {}, None

    def text(self, encoding=None):
        return ""


def http_error(status_code, reason="error", cls=HttpResponseError):
    return cls(message=f"HTTP {status_code}", response=FakeHttpResponse(status_code, reason))


class FakeAgents:
    def __init__(self, errors=(), existing=()):
        self.errors = list(errors)   # raised by successive create_version calls (None = success)
        self.existing = list(existing)
        self.calls = []

    def list(self):
        return list(self.existing)

    def create_version(self, agent_name, definition, metadata, description):
        self.calls.append({"agent_name": agent_name, "definition": definition, "metadata": metadata,
                           "description": description})
        error = self.errors.pop(0) if self.errors else None
        if error is not None:
            raise error
        return SimpleNamespace(name=agent_name, version=str(len(self.calls)))


def make_deploy_runner(agents: FakeAgents):
    runner = A.AgentRunner("offline")
    runner.backend = "foundry"
    runner._client = SimpleNamespace(agents=agents)
    return runner


def response_format(definition) -> str | None:
    return ((definition.as_dict().get("text") or {}).get("format") or {}).get("type")


# =============================================================================
# normalize_output
# =============================================================================

WELL_FORMED = {
    "research": {"queries_used": [{"dataset": "vacancies", "query": "AI Engineer", "page": 1, "n_new": 3}],
                 "sources": ["mock"], "coverage_notes": "Vacatures: 3 opgehaald."},
    "trend": {"interpretation": [{"text": "Sterkste stijging: AI Engineer (+55,5%).",
                                  "claim_refs": ["C-VAC-ai_engineer-growth"]}],
              "uncertainty_notes": ["Synthetische data."], "classified": 4},
    "financial": {"notes": ["Geen waarschuwingen uit estimate_margin."], "label": "indicatief"},
    "validation": {"pass": True, "issues": [{"code": "synthetische_data", "message": "Mock-data."}],
                   "needs_more_research": [{"dataset": "vacancies", "role_id": "ai_engineer", "reason": "n te klein"}],
                   "judgement": "Akkoord."},
    "orchestrator": {"next_steps": [{"agent": "trend", "action": "rerun", "reason": "Fout in claims."}],
                     "extra_research": [{"dataset": "vacancies", "role_id": "ai_engineer", "page": 2}]},
    "strategy": {"recommendations": [{"id": "R1", "action": "werf", "role_id": "ai_engineer", "to_role_id": None,
                                      "text": "Werf AI Engineers.", "claim_refs": ["C-VAC-ai_engineer-growth"],
                                      "source_ids": ["S-VAC-role.ai_engineer"]}],
                 "rationale": "Onderbouwd.", "sources": ["S-VAC-role.ai_engineer"], "confidence": "middel"},
}


@pytest.mark.parametrize("key", sorted(WELL_FORMED))
def test_well_formed_output_is_unchanged(key):
    data = copy.deepcopy(WELL_FORMED[key])
    assert A.normalize_output(key, data) == WELL_FORMED[key]
    assert data == WELL_FORMED[key]   # the input is not mutated


@pytest.mark.parametrize("data", [None, [], ["a"], "tekst", 5])
def test_unusable_output_raises_value_error(data):
    with pytest.raises(ValueError):
        A.normalize_output("strategy", data)


@pytest.mark.parametrize("key", ["baseline", "judge"])
def test_agents_without_a_known_shape_pass_through(key):
    data = {"groundedness": {"score": "5"}, "roles": "geen", "recommendations": {"x": 1}}
    assert A.normalize_output(key, data) is data


def test_research_shape():
    out = A.normalize_output("research", {"queries_used": "AI Engineer", "sources": "mock",
                                          "coverage_notes": None, "extra": 1})
    assert out == {"queries_used": [], "sources": ["mock"], "coverage_notes": "", "extra": 1}
    out = A.normalize_output("research", {"queries_used": {"dataset": "vacancies", "query": "x"},
                                          "sources": [{"id": "mock"}, 3, "", "cache"]})
    assert out["queries_used"] == [{"dataset": "vacancies", "query": "x"}]
    assert out["sources"] == ["cache"] and out["coverage_notes"] == ""


def test_trend_interpretation_shape():
    # list of strings: dropped; single dict: wrapped
    assert A.normalize_output("trend", {"interpretation": ["Sterke groei AI Engineer."]})["interpretation"] == []
    single = A.normalize_output("trend", {"interpretation": {"text": "x", "claim_refs": []}})
    assert single["interpretation"] == [{"text": "x", "claim_refs": []}]
    out = A.normalize_output("trend", {
        "interpretation": [{"text": None, "claim_refs": "C-VAC-ai_engineer-growth"}, "los", 7, None,
                           {"text": ["Deel 1.", "Deel 2."], "claim_refs": [{"id": "C-1"}, 5, "C-2"]}],
        "uncertainty_notes": "één notitie", "classified": "12"})
    assert out["interpretation"] == [{"text": "", "claim_refs": ["C-VAC-ai_engineer-growth"]},
                                     {"text": "Deel 1. Deel 2.", "claim_refs": ["C-2"]}]
    assert out["uncertainty_notes"] == ["één notitie"] and out["classified"] == 12
    assert A.normalize_output("trend", {"uncertainty_notes": [None, "a", {"b": 1}]})["uncertainty_notes"] == \
        ["a", '{"b": 1}']


@pytest.mark.parametrize("value,expected", [(None, 0), ("veel", 0), (True, 0), (3.9, 3), (" 4 ", 4), ([1], 0),
                                            (float("nan"), 0), (float("inf"), 0), ("Infinity", 0)])
def test_trend_classified_is_an_int(value, expected):
    assert A.normalize_output("trend", {"classified": value})["classified"] == expected


def test_trend_mode_b_classification_is_kept():
    """challenge 3 (qradar_classify) runs the Trend Agent in MODE B and reads role/skills/seniority."""
    out = A.normalize_output("trend", {"role": "ai_engineer", "skills": ["python", 3, {"x": 1}],
                                       "seniority": "senior"})
    assert (out["role"], out["skills"], out["seniority"]) == ("ai_engineer", ["python"], "senior")
    assert out["interpretation"] == [] and out["classified"] == 0
    out = A.normalize_output("trend", {"role": ["ai_engineer"], "skills": 3, "seniority": None})
    assert (out["role"], out["skills"], out["seniority"]) == (None, [], None)
    assert "role" not in A.normalize_output("trend", {"interpretation": []})


def test_financial_shape():
    assert A.normalize_output("financial", {"notes": "Let op", "label": None}) == \
        {"notes": ["Let op"], "label": "indicatief"}
    assert A.normalize_output("financial", {"notes": [None, "a", 3]})["notes"] == ["a", "3"]


@pytest.mark.parametrize("value,expected", [("false", False), ("False", False), ("nee", False), (None, False),
                                            ("true", True), (" TRUE ", True), ("ja", True), (1, True), (0, False),
                                            (True, True)])
def test_validation_pass_handles_string_booleans(value, expected):
    assert A.normalize_output("validation", {"pass": value})["pass"] is expected


def test_validation_shape():
    out = A.normalize_output("validation", {
        "issues": ["tekst", {"code": None, "message": ["a", "b"]}],
        "needs_more_research": {"dataset": "vacancies", "role_id": None, "reason": "x"},
        "judgement": ["Zin 1.", "Zin 2."]})
    assert out == {"pass": False, "issues": [{"code": "", "message": "a b"}],
                   "needs_more_research": [{"dataset": "vacancies", "role_id": "", "reason": "x"}],
                   "judgement": "Zin 1. Zin 2."}


def test_orchestrator_shape():
    out = A.normalize_output("orchestrator", {
        "next_steps": ["trend rerun", {"agent": "trend", "action": "rerun"}],
        "extra_research": ["ai_engineer", {"dataset": "vacancies", "role_id": "ai_engineer", "page": "2"},
                           {"dataset": "tenders", "role_id": "java_developer", "page": None}]})
    assert out == {"next_steps": [{"agent": "trend", "action": "rerun", "reason": ""}],
                   "extra_research": [{"dataset": "vacancies", "role_id": "ai_engineer", "page": 2},
                                      {"dataset": "tenders", "role_id": "java_developer", "page": 1}]}
    assert A.normalize_output("orchestrator", {}) == {"next_steps": [], "extra_research": []}


def test_strategy_shape():
    out = A.normalize_output("strategy", {
        "recommendations": [{"action": "geen_advies"}, "R2",
                            {"id": "X", "action": "monitor", "role_id": 5, "text": None,
                             "claim_refs": "C-VAC-ai_engineer-count",
                             "source_ids": [{"id": "S-VAC-role.ai_engineer"}, "S-VAC-role.ai_engineer"]}],
        "rationale": None, "sources": None, "confidence": " Hoog "})
    assert out["recommendations"] == [
        {"id": "R1", "action": "geen_advies", "role_id": None, "to_role_id": None, "text": "", "claim_refs": [],
         "source_ids": []},
        {"id": "X", "action": "monitor", "role_id": None, "to_role_id": None, "text": "",
         "claim_refs": ["C-VAC-ai_engineer-count"], "source_ids": ["S-VAC-role.ai_engineer"]}]
    assert (out["rationale"], out["sources"], out["confidence"]) == ("", [], "hoog")


@pytest.mark.parametrize("value,expected", [(None, "laag"), ("zeer hoog", "laag"), (3, "laag"),
                                            ({"level": "hoog"}, "laag"), (" Middel ", "middel"), (["hoog"], "hoog")])
def test_strategy_confidence_is_laag_middel_or_hoog(value, expected):
    assert A.normalize_output("strategy", {"confidence": value})["confidence"] == expected


def test_strategy_recommendations_as_a_single_object():
    one = A.normalize_output("strategy", {"recommendations": {"action": "monitor", "text": "x"}})
    assert [r["action"] for r in one["recommendations"]] == ["monitor"]
    # an object keyed by id is not a recommendation: kept as one invalid item for the post-check to reject
    keyed = A.normalize_output("strategy", {"recommendations": {"R1": {"action": "monitor"}}})
    assert keyed["recommendations"][0]["action"] == "" and keyed["recommendations"][0]["claim_refs"] == []


# =============================================================================
# AgentRunner.run: normalised Foundry output + tokens of failed attempts
# =============================================================================

def test_wrong_shape_json_is_normalised_without_fallback():
    runner = make_runner([reply(text=json.dumps({"pass": "false", "issues": "geen", "judgement": None}))])
    res = runner.run(A.AGENTS["validation"], {}, T.RunContext(data_mode="mock"))
    assert res.backend == "foundry" and not res.fallback_used
    assert res.data == {"pass": False, "issues": [], "needs_more_research": [], "judgement": ""}


def test_trend_mode_b_through_run_without_fallback():
    runner = make_runner([reply(text=json.dumps({"role": "ai_engineer", "skills": ["python"],
                                                  "seniority": "senior"}))])
    res = runner.run(A.AGENTS["trend"], {"title": "x", "text": "y"}, T.RunContext(data_mode="mock"),
                     intro="MODE B", allow_fallback=False)
    assert (res.data["role"], res.data["skills"], res.data["seniority"]) == ("ai_engineer", ["python"], "senior")


def test_unusable_output_without_fallback_still_raises():
    runner = make_runner([reply(text="nope"), reply(text="still nope")])
    with pytest.raises(ValueError):
        runner.run(A.AGENTS["financial"], {"role_ids": []}, T.RunContext(data_mode="mock"), allow_fallback=False)


def test_fallback_keeps_tokens_of_failed_attempt():
    runner = make_runner([reply(text="nope", tokens=(10, 5)), reply(text="still nope", tokens=(7, 3))])
    ctx = T.RunContext(data_mode="mock")
    res = runner.run(A.AGENTS["financial"], {"role_ids": ["ai_engineer"]}, ctx, allow_fallback=True)
    assert res.fallback_used and res.backend == "offline-fallback"
    assert (res.input_tokens, res.output_tokens) == (17, 8)   # initial answer + repair attempt


def test_fallback_keeps_tokens_when_the_tool_loop_raises():
    loop = [reply([tool_call("dedupe", {"dataset": "vacancies"}, f"c{i}")], tokens=(10, 5)) for i in range(20)]
    runner = make_runner(loop)
    spec = A.AGENTS["financial"]
    res = runner.run(spec, {"role_ids": []}, T.RunContext(data_mode="mock"), allow_fallback=True)
    assert res.fallback_used and "maximum" in res.error
    responses = spec.max_tool_rounds + 1   # the first answer plus one per allowed tool round
    assert (res.input_tokens, res.output_tokens) == (10 * responses, 5 * responses)


def test_successful_run_reports_its_own_tokens():
    runner = make_runner([reply(text=json.dumps(WELL_FORMED["financial"]), tokens=(11, 4))])
    res = runner.run(A.AGENTS["financial"], {"role_ids": []}, T.RunContext(data_mode="mock"))
    assert not res.fallback_used and (res.input_tokens, res.output_tokens) == (11, 4)


def test_openai_client_gets_more_retries():
    seen = []
    patient = SimpleNamespace(name="patient")
    base = SimpleNamespace(with_options=lambda **kw: seen.append(kw) or patient)
    runner = A.AgentRunner("offline")
    runner._client = SimpleNamespace(get_openai_client=lambda: base)
    assert runner.openai is patient and runner.openai is patient   # created once
    assert len(seen) == 1 and seen[0]["max_retries"] == 6 and seen[0]["timeout"].read == 150.0


# =============================================================================
# JSON mode: spec_hash, metadata and the 400-only fallback
# =============================================================================

def test_spec_hash_changes_when_json_mode_toggles(monkeypatch):
    spec = A.AGENTS["strategy"]
    monkeypatch.delenv("QRADAR_JSON_MODE", raising=False)
    default = A.spec_hash(spec)
    monkeypatch.setenv("QRADAR_JSON_MODE", "true")
    on = A.spec_hash(spec)
    monkeypatch.setenv("QRADAR_JSON_MODE", "false")
    off = A.spec_hash(spec)
    monkeypatch.setenv("QRADAR_JSON_MODE", "TRUE")
    assert default == on == A.spec_hash(spec) and on != off


def test_ensure_agents_redeploys_when_json_mode_toggles(monkeypatch):
    spec = A.AGENTS["validation"]
    monkeypatch.setenv("QRADAR_JSON_MODE", "true")
    deployed = SimpleNamespace(name=spec.name, versions=SimpleNamespace(
        latest=SimpleNamespace(metadata={"qradar_sha": A.spec_hash(spec)})))
    agents = FakeAgents(existing=[deployed])
    runner = make_deploy_runner(agents)
    assert runner.ensure_agents([spec]) == [f"  Found existing: {spec.name} (ongewijzigd)"]
    assert agents.calls == []
    monkeypatch.setenv("QRADAR_JSON_MODE", "false")
    runner.ensure_agents([spec])
    assert len(agents.calls) == 1
    call = agents.calls[0]
    assert call["metadata"] == {"qradar_sha": A.spec_hash(spec), "app": "q-radar", "qradar_json_mode": "false"}
    assert response_format(call["definition"]) is None


def test_create_version_uses_json_mode_and_records_it(monkeypatch):
    monkeypatch.setenv("QRADAR_JSON_MODE", "true")
    agents = FakeAgents()
    runner = make_deploy_runner(agents)
    agent = runner._create_version(A.AGENTS["strategy"], {"model": "m", "instructions": "x"}, "abc")
    assert agent.version == "1" and len(agents.calls) == 1
    assert response_format(agents.calls[0]["definition"]) == "json_object"
    assert agents.calls[0]["metadata"] == {"qradar_sha": "abc", "app": "q-radar", "qradar_json_mode": "true"}


def test_create_version_falls_back_without_json_mode_on_http_400(monkeypatch, capsys):
    monkeypatch.setenv("QRADAR_JSON_MODE", "true")
    agents = FakeAgents(errors=[http_error(400, "Bad Request")])
    runner = make_deploy_runner(agents)
    agent = runner._create_version(A.AGENTS["strategy"], {"model": "m", "instructions": "x"}, "abc")
    assert agent.version == "2"
    assert [response_format(c["definition"]) for c in agents.calls] == ["json_object", None]
    assert agents.calls[1]["metadata"] == {"qradar_sha": "abc", "app": "q-radar", "qradar_json_mode": "false"}
    assert "HTTP 400" in capsys.readouterr().out


@pytest.mark.parametrize("error", [
    http_error(429, "Too Many Requests"), http_error(500, "Internal Server Error"),
    http_error(503, "Service Unavailable"), http_error(401, "Unauthorized", cls=ClientAuthenticationError),
    HttpResponseError(message="no response"), ConnectionError("netwerk weg"), RuntimeError("onverwacht"),
], ids=["429", "500", "503", "401", "no-status", "connection", "runtime"])
def test_create_version_reraises_everything_but_http_400(monkeypatch, error):
    monkeypatch.setenv("QRADAR_JSON_MODE", "true")
    agents = FakeAgents(errors=[error])
    runner = make_deploy_runner(agents)
    with pytest.raises(type(error)) as raised:
        runner._create_version(A.AGENTS["strategy"], {"model": "m", "instructions": "x"}, "abc")
    assert raised.value is error
    assert len(agents.calls) == 1   # no silent retry without JSON mode


def test_create_version_without_json_mode(monkeypatch):
    monkeypatch.setenv("QRADAR_JSON_MODE", "false")
    agents = FakeAgents()
    runner = make_deploy_runner(agents)
    runner._create_version(A.AGENTS["strategy"], {"model": "m", "instructions": "x"}, "abc")
    assert len(agents.calls) == 1 and response_format(agents.calls[0]["definition"]) is None
    assert agents.calls[0]["metadata"]["qradar_json_mode"] == "false"


# =============================================================================
# Prompts and challenge-1 main()
# =============================================================================

@pytest.mark.parametrize("prompt", [A.RESEARCH_PROMPT, A.FINANCIAL_PROMPT], ids=["research", "financial"])
def test_tool_prompts_allow_inline_mode_without_tool_calls(prompt):
    assert "says not to call tools, do NOT call any tool" in prompt
    assert "Return JSON" in prompt


def test_challenge1_main_skips_malformed_interpretation_items(monkeypatch, capsys):
    def malformed_trend(ctx, payload):
        return {"interpretation": ["los", 5, None, {"text": None, "claim_refs": "C-VAC-x"},
                                   {"text": "Echte uitspraak.", "claim_refs": ["C-1", 2, {"id": "C-3"}]}]}

    monkeypatch.setenv("QRADAR_DATA_MODE", "mock")
    monkeypatch.setitem(A.AGENTS, "trend", dataclasses.replace(A.AGENTS["trend"], offline=malformed_trend))
    monkeypatch.setattr(sys, "argv", ["agents.py", "--offline"])
    A.main()
    out = capsys.readouterr().out
    assert "   - Echte uitspraak.  [C-1]" in out
    assert "   -   [C-VAC-x]" in out
    assert "Klaar:" in out
