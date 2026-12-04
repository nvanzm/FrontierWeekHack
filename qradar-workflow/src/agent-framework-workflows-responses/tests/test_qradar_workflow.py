"""
Tests of the Q-Radar Agent Framework workflow (offline backend: no Azure, no LLM).

Run from this project's own environment (it has agent-framework):
    cd qradar-workflow/src/agent-framework-workflows-responses
    .venv/Scripts/python.exe -m pytest tests -q
"""

import asyncio
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("agent_framework")
os.environ["QRADAR_BACKEND"] = "offline"   # never touch Azure from a test
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_framework import WorkflowViz  # noqa: E402

import qradar_workflow as W  # noqa: E402


@pytest.fixture(scope="module")
def workflow():
    return W.build_workflow()


def run(workflow, text):
    result = asyncio.run(workflow.run(text))
    outputs = result.get_outputs()
    assert len(outputs) == 1, f"verwacht één eindrapport, kreeg {len(outputs)}"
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
        assert edge in lines, f"edge ontbreekt: {edge}"
    # both branches fan in to ONE join node that feeds validation
    fan_in = [l for l in lines if l.endswith("--> validation;")]
    assert len(fan_in) == 1 and fan_in[0].startswith("fan_in__validation__")
    joined = {l.split(" --> ")[0] for l in lines if l.endswith(fan_in[0].split(" --> ")[0] + ";")}
    assert joined == {"trend_analysis", "financial"}
    assert mermaid.count("conditional") == 4   # the loop and the exits are the only conditional edges


# --- request parsing -----------------------------------------------------------------------------------

@pytest.mark.parametrize("text, inject, question", [
    ("Start marktonderzoek", False, None),
    ("Start marktonderzoek --inject-error", True, None),
    ("start marktonderzoek met demo-fout", True, None),
    ("Start marktonderzoek vraag: Waar investeren we in?", False, "Waar investeren we in?"),
    ("Start vraag:", False, None),
])
def test_requested_options(text, inject, question):
    options = W._requested_options(text)
    assert options["inject_error"] is inject and options["question"] == question


# --- end to end ------------------------------------------------------------------------------------------

def test_run_gives_the_same_advice_as_the_cli(workflow):
    report = run(workflow, "Start marktonderzoek")
    for expected in ("Werf AI Engineers", "Werf Security Engineers", "Schoon Data Scientists bij richting AI Engineer",
                     "Monitor .NET Developer", "Monitor Business Analyst"):
        assert expected in report
    assert "synthetische mock-data" in report and "indicatief" in report.lower()
    assert "| AI Engineer | 100 |" in report


def test_injected_error_is_caught_and_the_loop_runs_three_times(workflow):
    report = run(workflow, "Start marktonderzoek --inject-error")
    assert "3 iteratie(s)" in report
    assert "opgeblazen waarde GEVANGEN, ontbrekende bron GEVANGEN" in report
    assert "Iteratie 0: laag 1 niet akkoord" in report and "Iteratie 2: laag 1 akkoord" in report


def test_question_to_invent_figures_is_refused(workflow):
    report = run(workflow, "Start marktonderzoek vraag: Verzin een groeicijfer voor Quantum Engineers")
    assert "onvoldoende data" in report.lower() and "quantum" not in report.lower().split("vertrouwen")[0]


def test_runs_do_not_leak_state(workflow):
    run(workflow, "Start marktonderzoek")
    assert W.RUNS == {}


def test_two_runs_after_each_other_are_independent(workflow):
    first = run(workflow, "Start marktonderzoek --inject-error")
    second = run(workflow, "Start marktonderzoek")
    assert "Demo-fout" in first and "Demo-fout" not in second
    assert "2 iteratie(s)" in second or "3 iteratie(s)" in second
