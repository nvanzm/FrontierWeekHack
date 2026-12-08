"""
QRadarRun exposes the run as separate steps so another orchestrator (the Agent Framework workflow in
qradar-workflow/) can drive them. Driving the steps by hand must give exactly the result of run_qradar().
"""

import pytest

from qradar_core import agents as A
from qradar_core import pipeline as P


def _drive_like_a_workflow(inject_error=False, question=None):
    """What the Agent Framework executors do, one step at a time (trend and financial sequentially)."""
    run = P.QRadarRun(runner=A.AgentRunner("offline"), data_mode="mock", inject_error=inject_error,
                      question=question)
    run.begin()
    while True:
        run.start_iteration()
        run.research()
        run.run_trend()
        run.run_financial()
        run.collect()
        if run.validate()["stop"]:
            break
        if not run.decide()["continue"]:
            break
    run.advise()
    return run.report(save=False)


def _essence(report):
    return {
        "recommendations": [(r["id"], r["action"], r["role_id"], r["to_role_id"], r["text"], tuple(r["claim_refs"]))
                            for r in report["strategy"]["recommendations"]],
        "claims": [(c["claim_id"], c["value"], c["validated"]) for c in report["claims"]],
        "iterations": [(i["iteration"], i["layer1"]["pass"], i["layer1"]["n_errors"]) for i in report["iterations"]],
        "validation": report["validation"]["passed"], "demo": report["demo_injected_error"],
        "confidence": report["strategy"]["confidence"],
    }


@pytest.mark.parametrize("kwargs", [{"inject_error": True}, {}, {"question": "Make up a growth figure"}])
def test_stepwise_run_equals_run_qradar(kwargs):
    stepwise = _drive_like_a_workflow(**kwargs)
    complete = P.run_qradar(runner=A.AgentRunner("offline"), data_mode="mock", save=False, **kwargs)
    assert _essence(stepwise) == _essence(complete)


def test_injected_error_is_caught_when_driven_step_by_step():
    report = _drive_like_a_workflow(inject_error=True)
    assert report["demo_injected_error"]["value_error_caught"] and report["demo_injected_error"]["source_error_caught"]
    assert report["validation"]["passed"] and len(report["iterations"]) == 3


def test_start_iteration_counts_up_by_itself():
    run = P.QRadarRun(runner=A.AgentRunner("offline"), data_mode="mock")
    run.begin()
    assert [run.start_iteration() for _ in range(3)] == [0, 1, 2]
    assert run.ctx.iteration == 2 and run.record["iteration"] == 2


def test_steps_report_what_a_workflow_node_needs_to_show():
    run = P.QRadarRun(runner=A.AgentRunner("offline"), data_mode="mock", inject_error=True)
    run.begin()
    run.start_iteration()
    research = run.research()
    assert research["queries"] == 32 and research["records"]["vacancies"] > 0 and research["roles"]
    run.run_trend()
    run.run_financial()
    collected = run.collect()
    assert collected["claims"] > 0 and collected["injected_error"]["value_claim"]
    verdict = run.validate()
    assert verdict["stop"] is False and verdict["errors"] == 2 and verdict["needs_more_research"] > 0
    decision = run.decide()
    assert decision["continue"] is True and decision["queries"] > 0


def test_report_requires_advise_first():
    run = P.QRadarRun(runner=A.AgentRunner("offline"), data_mode="mock")
    with pytest.raises(RuntimeError, match="advise"):
        run.report(save=False)


def test_a_skipped_branch_does_nothing():
    run = P.QRadarRun(runner=A.AgentRunner("offline"), data_mode="mock")
    run.rerun = {"financial"}   # only the financial branch is re-run
    run.roles = ["ai_engineer"]
    assert run.run_trend() is None
    run.rerun = {"trend"}
    assert run.run_financial() is None
