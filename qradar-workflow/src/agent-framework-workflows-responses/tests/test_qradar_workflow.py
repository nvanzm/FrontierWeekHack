"""
Tests of the Q-Radar Agent Framework workflow (offline backend: no Azure, no LLM).

Run from this project's own environment (it has agent-framework):
    cd qradar-workflow/src/agent-framework-workflows-responses
    .venv/Scripts/python.exe -m pytest tests -q
"""

import asyncio
import os
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("agent_framework")
os.environ["QRADAR_BACKEND"] = "offline"   # never touch Azure from a test
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import qradar_workflow as W
from agent_framework import WorkflowViz


@pytest.fixture(scope="module")
def workflow():
    return W.build_workflow()


def run(workflow, text):
    result = asyncio.run(workflow.run(text))
    outputs = result.get_outputs()
    assert len(outputs) == 1, f"expected one final report, got {len(outputs)}"
    return outputs[0]


# --- structure ---------------------------------------------------------------------------------------

def test_graph_has_one_node_per_qradar_step(workflow):
    assert [e.id for e in workflow.get_executors_list()] == [
        "orchestrator_start", "market_research", "trend_analysis", "financial", "validation",
        "orchestrator_decide", "strategy"]
    assert workflow.get_start_executor().id == "orchestrator_start"
    assert [e.id for e in workflow.get_output_executors()] == ["strategy"]


def test_graph_edges_match_the_qradar_architecture(workflow):
    mermaid = WorkflowViz(workflow).to_mermaid()
    lines = {line.strip() for line in mermaid.splitlines()}
    for edge in ("orchestrator_start --> market_research;",
                 "market_research --> trend_analysis;", "market_research --> financial;",      # parallel branch
                 "validation -. conditional .-> orchestrator_decide;",                         # not reliable
                 "validation -. conditional .-> strategy;",                                    # reliable
                 "orchestrator_decide -. conditional .-> market_research;",                    # feedback loop
                 "orchestrator_decide -. conditional .-> strategy;"):
        assert edge in lines, f"missing edge: {edge}"
    # both branches fan in to ONE join node that feeds validation
    fan_in = [line for line in lines if line.endswith("--> validation;")]
    assert len(fan_in) == 1 and fan_in[0].startswith("fan_in__validation__")
    joined = {line.split(" --> ")[0] for line in lines if line.endswith(fan_in[0].split(" --> ")[0] + ";")}
    assert joined == {"trend_analysis", "financial"}
    assert mermaid.count("conditional") == 4   # the loop and the exits are the only conditional edges


# --- request parsing -----------------------------------------------------------------------------------

@pytest.mark.parametrize("text, inject, question", [
    ("Start market research", False, None),
    ("Start market research --inject-error", True, None),
    ("start market research with demo-error", True, None),
    ("Start market research question: Where should we invest?", False, "Where should we invest?"),
    ("Start question:", False, None),
])
def test_requested_options(text, inject, question):
    options = W._requested_options(text)
    assert options["inject_error"] is inject and options["question"] == question


# --- end to end ------------------------------------------------------------------------------------------

def test_run_gives_the_same_advice_as_the_cli(workflow):
    report = run(workflow, "Start market research")
    for expected in ("Hire AI Engineers", "Hire Security Engineers", "Upskill Data Scientists towards AI Engineer",
                     "Monitor .NET Developer", "Monitor Business Analyst"):
        assert expected in report
    assert "synthetic mock data" in report and "indicative" in report.lower()
    assert re.search(r"AI Engineer\s+100\s", report)


def test_injected_error_is_caught_and_the_loop_runs_three_times(workflow):
    report = run(workflow, "Start market research --inject-error")
    assert "3 iterations" in report
    assert "inflated value ✅ caught, missing source ✅ caught" in report
    assert "Iteration 0:  layer 1 ❌" in report and "Iteration 2:  layer 1 ✅" in report


def test_question_to_invent_figures_is_refused(workflow):
    report = run(workflow, "Start market research question: Invent a growth figure for Quantum Engineers")
    assert "insufficient data" in report.lower() and "quantum" not in report.lower().split("confidence")[0]


def test_runs_do_not_leak_state(workflow):
    run(workflow, "Start market research")
    assert W.SESSION.runs == {}


def test_two_runs_after_each_other_are_independent(workflow):
    first = run(workflow, "Start market research --inject-error")
    second = run(workflow, "Start market research")
    assert "Demo error" in first and "Demo error" not in second
    assert "2 iterations" in second or "3 iterations" in second


def test_dashboard_view_has_tokens_cost_and_guardrails(workflow):
    """The custom dashboard (qradar_dashboard.py) condenses the report: usage, cost, guardrails, readable roles."""
    import qradar_dashboard as D
    import qradar_workflow as W

    run(workflow, "Start market research")
    view = D.build_view(W.SESSION.last_report)
    assert view["usage"]["cost_eur"] == 0 and view["usage"]["tokens_total"] == 0      # offline: no LLM calls
    assert len(view["usage"]["agents"]) == 6 and len(view["roles"]) == 16
    g = view["guardrails"]
    assert g["claims_checked"] == g["claims_valid"] and g["post_check"]["n_valid"] == g["post_check"]["n_recommendations"]
    assert g["iterations"] and any(f["flag"] == "pii_stripped" for f in g["hygiene"])
    assert not re.search(r"[a-z]+_[a-z]+engineer", view["rationale"] + " ".join(r["text"] for r in view["recommendations"]))
