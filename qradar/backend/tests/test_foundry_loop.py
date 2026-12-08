"""
Tests for the Foundry function-call loop in agents.AgentRunner with a FAKE OpenAI client.
This verifies our loop logic (tool routing, budgets, JSON repair, fallback), NOT the Foundry service itself.
"""

import json
from types import SimpleNamespace

import qradar_core as T
from qradar_core import agents as A


class FakeResponses:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.script.pop(0)


class FakeConversations:
    def __init__(self):
        self.deleted = []

    def create(self):
        return SimpleNamespace(id="conv-1")

    def delete(self, conversation_id):
        self.deleted.append(conversation_id)


def call(name, args, call_id):
    return SimpleNamespace(type="function_call", name=name, arguments=json.dumps(args), call_id=call_id)


def reply(output=(), text="", tokens=(10, 5)):
    return SimpleNamespace(output=list(output), output_text=text,
                           usage=SimpleNamespace(input_tokens=tokens[0], output_tokens=tokens[1]))


def make_runner(script):
    runner = A.AgentRunner("offline")
    runner.backend = "foundry"
    runner._openai = SimpleNamespace(responses=FakeResponses(script), conversations=FakeConversations())
    return runner


def test_function_call_loop_routes_tools_and_parses_json():
    final = {"queries_used": [], "sources": ["mock"], "coverage_notes": "ok"}
    runner = make_runner([
        reply([call("search_vacancies", {"query": "AI Engineer", "page": 1}, "c1"),
               call("dedupe", {"dataset": "vacancies"}, "c2")]),
        reply(text=json.dumps(final)),
    ])
    ctx = T.RunContext(data_mode="mock")
    res = runner.run(A.AGENTS["research"], {"queries": []}, ctx)
    assert res.data == final and res.backend == "foundry" and not res.fallback_used
    assert [c["tool"] for c in ctx.tool_calls] == ["search_vacancies", "dedupe"]
    assert all(c["agent"] == "research" for c in ctx.tool_calls)
    second_input = runner._openai.responses.calls[1]["input"]
    assert [o["call_id"] for o in second_input] == ["c1", "c2"]
    assert "n_new" in json.loads(second_input[0]["output"])
    assert (res.input_tokens, res.output_tokens) == (20, 10)
    assert runner._openai.conversations.deleted == ["conv-1"]


def test_disallowed_tool_and_bad_arguments_return_errors_to_the_model():
    runner = make_runner([
        reply([call("estimate_margin", {"role_id": "ai_engineer"}, "c1"),
               SimpleNamespace(type="function_call", name="dedupe", arguments="{not json", call_id="c2")]),
        reply(text=json.dumps({"queries_used": [], "sources": [], "coverage_notes": ""})),
    ])
    ctx = T.RunContext(data_mode="mock")
    runner.run(A.AGENTS["research"], {"queries": []}, ctx)
    outputs = [json.loads(o["output"]) for o in runner._openai.responses.calls[1]["input"]]
    assert "not allowed" in outputs[0]["error"]
    assert "not valid JSON" in outputs[1]["error"]
    assert ctx.tool_calls == []   # neither call reached a tool


def test_invalid_json_gets_one_repair_attempt():
    runner = make_runner([reply(text="Here is my analysis (not JSON)"),
                          reply(text='{"notes": ["ok"], "label": "indicative"}')])
    ctx = T.RunContext(data_mode="mock")
    res = runner.run(A.AGENTS["financial"], {"role_ids": []}, ctx)
    assert res.data == {"notes": ["ok"], "label": "indicative"} and not res.fallback_used


def test_persistently_invalid_output_falls_back_to_deterministic_agent():
    runner = make_runner([reply(text="nope"), reply(text="still nope")])
    ctx = T.RunContext(data_mode="mock")
    res = runner.run(A.AGENTS["financial"], {"role_ids": ["ai_engineer"]}, ctx)
    assert res.fallback_used and res.backend == "offline-fallback"
    assert "ai_engineer" in ctx.financial
    assert any("fallback" in w for w in ctx.warnings)


def test_max_tool_rounds_is_enforced():
    loop = [reply([call("dedupe", {"dataset": "vacancies"}, f"c{i}")]) for i in range(20)]
    runner = make_runner(loop)
    ctx = T.RunContext(data_mode="mock")
    res = runner.run(A.AGENTS["financial"], {"role_ids": []}, ctx, allow_fallback=True)
    assert res.fallback_used and "maximum" in res.error
