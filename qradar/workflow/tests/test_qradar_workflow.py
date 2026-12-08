"""
Tests of the Q-Radar Agent Framework workflow (offline backend: no Azure, no LLM).

Run from this project's own environment (it has agent-framework):
    cd qradar/workflow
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


def _edges(workflow) -> set[tuple[str, str]]:
    """The graph as (source, target) pairs, read back from the rendered mermaid."""
    pairs = set()
    for line in WorkflowViz(workflow).to_mermaid().splitlines():
        match = re.match(r"\s*(\w+)\s+(?:-->|-\.\s*conditional\s*\.->)\s+(\w+);", line)
        if match:
            pairs.add(match.groups())
    return pairs


def test_graph_edges_match_the_qradar_architecture(workflow):
    mermaid = WorkflowViz(workflow).to_mermaid()
    lines = {line.strip() for line in mermaid.splitlines()}
    for edge in ("orchestrator_start --> market_research;",
                 "market_research --> trend_analysis;",                                        # one linear chain:
                 "trend_analysis --> financial;",                                              # financial is 41 ms
                 "financial --> validation;",                                                  # of code to overlap
                 "validation -. conditional .-> orchestrator_decide;",                         # not reliable
                 "validation -. conditional .-> strategy;",                                    # reliable
                 "orchestrator_decide -. conditional .-> market_research;",                    # feedback loop
                 "orchestrator_decide -. conditional .-> strategy;"):
        assert edge in lines, f"missing edge: {edge}"
    assert not [line for line in lines if "fan_in" in line or "fan_out" in line]
    assert mermaid.count("conditional") == 4   # the loop and the exits are the only conditional edges


def test_every_node_is_reachable_and_every_edge_connects_two_nodes(workflow):
    ids = {e.id for e in workflow.get_executors_list()}
    edges = _edges(workflow)
    assert {node for edge in edges for node in edge} <= ids, "an edge points at a node that does not exist"

    reachable, queue = set(), [workflow.get_start_executor().id]
    while queue:
        node = queue.pop()
        if node in reachable:
            continue
        reachable.add(node)
        queue += [target for source, target in edges if source == node]
    assert reachable == ids, f"not reachable from the start: {sorted(ids - reachable)}"


def test_the_graph_says_which_steps_use_a_model(workflow):
    """Three of the seven steps run as deterministic code; the dashboard draws those differently."""
    kinds = W.node_kinds()
    assert kinds.keys() == {e.id for e in workflow.get_executors_list()}
    assert set(kinds.values()) == {"llm", "code"}
    assert [n for n, k in kinds.items() if k == "code"] == ["orchestrator_start", "market_research", "financial"]


def test_the_dashboard_graph_has_the_same_nodes_as_the_workflow(workflow):
    """The dashboard lights its nodes from executor_id in the progress stream, so the id sets must match."""
    graph = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "domain" / "WorkflowGraph.ts").read_text(
        encoding="utf-8")
    drawn = dict(re.findall(r'id: "(\w+)",[^}]*?kind: "(llm|code)"', graph))
    assert drawn == W.node_kinds()


# --- request parsing -----------------------------------------------------------------------------------

@pytest.mark.parametrize("text, inject, question", [
    ("Start market research", False, None),
    ("Start market research --inject-error", True, None),
    ("start market research with demo-error", True, None),
    ("Start market research question: Where should we invest?", False, "Where should we invest?"),
    ("Start question:", False, None),
])
def test_requested_options(text, inject, question):
    request = W.ChatRequest.parse(text)
    assert request.inject_error is inject and request.question == question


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

    run(workflow, "Start market research")
    view = D.DASHBOARD.views.build(W.SESSION.last_report)
    assert view["usage"]["cost_eur"] == 0 and view["usage"]["tokens_total"] == 0      # offline: no LLM calls
    # four agents run: collection and margins are code now, so they report no calls at all
    assert [a["key"] for a in view["usage"]["agents"]] == ["orchestrator", "trend", "validation", "strategy"]
    assert [c["key"] for c in view["usage"]["code_steps"]] == ["research", "financial"]   # shown as "code, no tokens"
    assert len(view["roles"]) == 16
    g = view["guardrails"]
    assert g["claims_checked"] == g["claims_valid"] and g["post_check"]["n_valid"] == g["post_check"]["n_recommendations"]
    assert g["iterations"] and any(f["flag"] == "pii_stripped" for f in g["hygiene"])
    assert not re.search(r"[a-z]+_[a-z]+engineer", view["rationale"] + " ".join(r["text"] for r in view["recommendations"]))

