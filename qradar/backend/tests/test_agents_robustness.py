"""
Robustness tests for agents.py with FAKE clients (no network, no Azure):
- AgentRunner.run: normalised Foundry output, and tokens of a failed attempt are kept when the fallback runs
- JSON mode: part of spec_hash, recorded in metadata, and only an HTTP 400 falls back to non-JSON mode
"""

import dataclasses
import json
import sys
from types import SimpleNamespace

import pytest
from azure.core.exceptions import ClientAuthenticationError, HttpResponseError
from samples import WELL_FORMED

import qradar_core as T
from qradar_core import agents as A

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
# AgentRunner.run: normalised Foundry output + tokens of failed attempts
# =============================================================================

def test_wrong_shape_json_is_normalised_without_fallback():
    runner = make_runner([reply(text=json.dumps({"pass": "false", "issues": "none", "judgement": None}))])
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
    assert runner.ensure_agents([spec]) == [f"  Found existing: {spec.name} (unchanged)"]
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
    HttpResponseError(message="no response"), ConnectionError("network down"), RuntimeError("unexpected"),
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
# Prompts and the agents main()
# =============================================================================

@pytest.mark.parametrize("prompt", [A.RESEARCH_PROMPT, A.FINANCIAL_PROMPT], ids=["research", "financial"])
def test_tool_prompts_allow_inline_mode_without_tool_calls(prompt):
    assert "says not to call tools, do NOT call any tool" in prompt
    assert "Return JSON" in prompt


def test_challenge1_main_skips_malformed_interpretation_items(monkeypatch, capsys):
    def malformed_trend(ctx, payload):
        return {"interpretation": ["loose", 5, None, {"text": None, "claim_refs": "C-VAC-x"},
                                   {"text": "Real statement.", "claim_refs": ["C-1", 2, {"id": "C-3"}]}]}

    monkeypatch.setenv("QRADAR_DATA_MODE", "mock")
    monkeypatch.setitem(A.AGENTS, "trend", dataclasses.replace(A.AGENTS["trend"], offline=malformed_trend))
    monkeypatch.setattr(sys, "argv", ["agents.py", "--offline"])
    A.main()
    out = capsys.readouterr().out
    # references stay visible (as text) instead of being dropped silently
    assert '   - Real statement.  [C-1, 2, {"id": "C-3"}]' in out
    assert "   -   [C-VAC-x]" in out
    assert "Done:" in out
