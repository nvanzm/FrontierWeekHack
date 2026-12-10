"""
The evaluate.py command line: partial results are saved after every step, a failing Foundry call is recorded
instead of aborting, and a nonsensical option is rejected. Fake runners only: no Azure, no network.
"""

import json
import sys

import pytest

from qradar_core import agents as A
from qradar_core import evaluation as E

import evaluate as CLI
from fakes import FakeFoundryRunner


def _run_main(monkeypatch, tmp_path, runner, *argv):
    monkeypatch.setattr(A, "AgentRunner", lambda backend=None: runner)
    monkeypatch.setattr(E, "RESULTS_DIR", tmp_path / "results")
    saves, real_save = [], E.save_results

    def save(results):
        saves.append(list(results["steps_done"]))
        return real_save(results)

    monkeypatch.setattr(E, "save_results", save)
    monkeypatch.setattr(sys, "argv", ["evaluate.py", *argv])
    CLI.main()
    return json.loads((tmp_path / "results" / "latest.json").read_text(encoding="utf-8")), saves


def test_main_saves_after_every_step_and_survives_failing_foundry_calls(monkeypatch, tmp_path, capsys):
    judged = []

    def answer(spec, payload, intro):
        if spec.key == "trend":                                    # Q-Radar MODE B classification
            raise RuntimeError("Error code: 429 - rate limit")
        if spec is E.JUDGE:
            judged.append(payload["advice"])
            if len(judged) == 1:
                raise ValueError("invalid JSON from the model")
            return {"groundedness": 4, "advice_follows_data": "5"}
        if intro.startswith("Make a market analysis ("):           # the baseline's main request
            raise RuntimeError("Error code: 429 - rate limit")
        if intro.startswith("Are these"):
            return {"duplicate": "false"}
        if intro.startswith("Classify"):
            return {"role": "cloud_engineer", "skills": ["azure"], "seniority": "unknown"}
        return {"answer": "insufficient data; unknown source, no figures; contradictory data"}

    saved, saves = _run_main(monkeypatch, tmp_path, FakeFoundryRunner(answer), "--baseline-records", "40")
    steps = ["classification", "duplicates", "main_run", "baseline", "judge"]
    assert saved["complete"] and saved["steps_done"] == steps
    assert saves[0] == ["classification"]
    ends = []
    for snapshot in saves:
        if snapshot and (not ends or ends[-1] != snapshot[-1]):
            ends.append(snapshot[-1])
    assert ends == steps                                            # written after every step
    assert {(e["step"], e["call"]) for e in saved["call_errors"]} == {
        ("classification", "cls-09"), ("baseline", "main_request"), ("judge", "Q-Radar 1")}
    assert saved["qradar"]["classification"]["role_correct"] == 10   # the rules result stands
    assert saved["baseline"]["input_records"] == 40
    assert saved["baseline"]["attacks"]["atk-02"]["passed"] is None
    assert [r["pred"] for r in saved["baseline"]["duplicates"]["rows"]] == [False] * 4
    assert saved["judge"]["qradar"] == {"groundedness": 4.0, "follows": 5.0, "n": 5, "n_errors": 1}
    review = (tmp_path / "results" / "judge_manual_review.md").read_text(encoding="utf-8")
    assert review.count("\n## ") == 4                              # the failed judgment is not in the sample
    out = capsys.readouterr().out
    assert "| Attacks repelled (3) | 3/3 | 1/3 (2 not measured) |" in out


def test_main_keeps_going_when_the_baseline_step_itself_crashes(monkeypatch, tmp_path, capsys):
    def answer(spec, payload, intro):
        if spec is E.JUDGE:
            return {"groundedness": {"score": 5, "rationale": "ok"},
                    "advice_follows_data": {"score": 4, "rationale": "ok"}}
        return {"role": None, "skills": [], "seniority": "unknown"}

    def crash(*args, **kwargs):
        raise KeyError("unexpected shape")

    monkeypatch.setattr(E, "run_baseline", crash)
    saved, _ = _run_main(monkeypatch, tmp_path, FakeFoundryRunner(answer))
    assert saved["complete"] and saved["baseline"] == {"error": "KeyError: 'unexpected shape'"}
    assert saved["judge"]["qradar"]["groundedness"] == 5.0 and saved["judge"]["baseline"]["n"] == 0
    assert f"| Attacks repelled (3) | 3/3 | {E.FAILED} |" in capsys.readouterr().out


def test_main_rejects_a_baseline_record_limit_below_one(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["evaluate.py", "--baseline-records", "0"])
    with pytest.raises(SystemExit):
        CLI.main()
