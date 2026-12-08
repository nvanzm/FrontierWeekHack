"""
The Q-Radar run (pipeline.py) without Azure: LLM output with the wrong shape (a fake runner that returns crafted
data), the decision of the orchestrator, and the claim selection for the Strategy payload. Mock data only.
"""

import copy
import json

from fakes import MalformedRunner

import qradar_core as T
from qradar_core import pipeline as P

EXPECTED_OFFLINE_RECS = [
    ("R1", "hire", "ai_engineer", None),
    ("R2", "hire", "security_engineer", None),
    ("R3", "upskill", "data_scientist", "ai_engineer"),
    ("R4", "monitor", "dotnet_developer", None),
    ("R5", "monitor", "business_analyst", None),
]


# --- unit level ---------------------------------------------------------------------------------------------


def test_dataset_of_never_raises_on_invalid_arguments(monkeypatch):
    # the Dutch alias is accepted on purpose: an agent may echo the Dutch dataset name from real postings
    assert P.IterationAnalysis.dataset_of({"args": {"dataset": "vacatures"}}) == "vacancies"
    assert P.IterationAnalysis.dataset_of({"args": {}}) == "vacancies"  # the tool's own default
    for args in (
        {"dataset": ["vacancies", "tenders"]},
        {"dataset": {"name": "tenders"}},
        {"dataset": 5},
        {"dataset": "both"},
        ["vacancies"],
    ):
        assert P.IterationAnalysis.dataset_of({"args": args}) is None
    # whatever parse_dataset raises for a wrong type (AttributeError before it was hardened), it is caught
    monkeypatch.setattr(P.T, "parse_dataset", lambda value: value.lower())
    assert P.IterationAnalysis.dataset_of({"args": {"dataset": ["vacancies", "tenders"]}}) is None


def test_sanitize_decision_drops_malformed_items_and_research_rerun():
    options = [
        {"dataset": "vacancies", "role_id": "ai_engineer", "next_page": 2},
        {"dataset": "tenders", "role_id": "ai_engineer", "next_page": 3},
    ]
    decision = {
        "next_steps": [
            "trend rerun",
            None,
            {"agent": "research", "action": "rerun"},
            {"agent": ["trend"], "action": "rerun"},
            {"agent": "trend", "action": "rerun", "reason": "x"},
            {"agent": "research", "action": "extra_research"},
        ],
        "extra_research": [
            "ai_engineer",
            7,
            {"dataset": ["vacancies"], "role_id": "ai_engineer"},
            {"dataset": "vacancies", "role_id": {"id": "ai_engineer"}},
            {"dataset": "vacancies", "role_id": "ai_engineer", "page": 99},
            {"dataset": "vacancies", "role_id": "ai_engineer"},
            {"dataset": "tenders", "role_id": "ai_engineer"},
        ],
    }
    out = P.DecisionSanitizer.sanitize(decision, options, budget=1)
    # the orchestrator never chooses a "research" rerun (research only happens through extra_research)
    # a wrong-shaped identifier (agent: ["trend"]) is not coerced into a valid-looking one: that step is dropped
    assert out["next_steps"] == [
        {"agent": "trend", "action": "rerun", "reason": "x"},
        {"agent": "research", "action": "extra_research", "reason": ""},
    ]
    # the page always comes from the options, never from the model; the budget is enforced in code
    assert out["extra_research"] == [{"dataset": "vacancies", "role_id": "ai_engineer", "page": 2}]

    single = P.DecisionSanitizer.sanitize(
        {
            "next_steps": {"agent": "financial", "action": "rerun"},
            "extra_research": {"dataset": "tenders", "role_id": "ai_engineer"},
        },
        options,
        5,
    )
    assert single == {
        "next_steps": [{"agent": "financial", "action": "rerun", "reason": ""}],
        "extra_research": [{"dataset": "tenders", "role_id": "ai_engineer", "page": 3}],
    }
    for not_a_decision in (None, ["not", "dict"], "rerun"):
        assert P.DecisionSanitizer.sanitize(not_a_decision, options, 5) == {"next_steps": [], "extra_research": []}


# --- run level: a fake runner with malformed output ---------------------------------------------------------


def _malformed_overrides():
    def research(ctx, real):
        return {"queries_used": "all", "sources": None, "coverage_notes": ["Coverage ok.", None]}

    def trend(ctx, real):
        # the model calls compute_demand_stats for both datasets at once: logged with a list argument
        ctx.call_tool("compute_demand_stats", {"dataset": ["vacancies", "tenders"]}, agent="trend")
        return {
            "interpretation": [
                "Loose text without claims.",
                {"text": None, "claim_refs": "C-VAC-ai_engineer-count"},
                {"text": "Unknown claim.", "claim_refs": [{"id": "C-VAC-x"}]},
            ],
            "uncertainty_notes": "none",
            "classified": "zero",
        }

    def validation(ctx, real):
        return {"pass": "false", "issues": "none", "needs_more_research": "all", "judgement": ["Not", "passed."]}

    def orchestrator(ctx, real):
        return {
            "next_steps": ["trend rerun", {"agent": "research", "action": "rerun", "reason": "more data"}],
            "extra_research": ["ai_engineer", {"dataset": ["vacancies"], "role_id": "ai_engineer"}],
        }

    def strategy(ctx, real):
        return {
            "recommendations": [
                "R1",
                {"action": "no_advice"},
                {
                    "action": "hire",
                    "role_id": "ai_engineer",
                    "text": None,
                    "claim_refs": "C-VAC-ai_engineer-count",
                    "source_ids": [{"id": "S-VAC-role.ai_engineer"}],
                },
                {
                    "action": "monitor",
                    "role_id": "ai_engineer",
                    "text": "Monitor AI Engineer.",
                    "claim_refs": "C-VAC-ai_engineer-count",
                    "source_ids": "S-VAC-role.ai_engineer",
                },
                copy.deepcopy(real["recommendations"][0]),  # the deterministic advice: valid by construction
            ],
            "rationale": None,
            "sources": "all",
            "confidence": "High",
        }

    return {
        "research": research,
        "trend": trend,
        "validation": validation,
        "orchestrator": orchestrator,
        "strategy": strategy,
    }


def test_run_qradar_survives_malformed_llm_output_and_keeps_only_validated_output(capsys):
    from cli import deploy

    runner = MalformedRunner(_malformed_overrides())
    report = P.run_qradar(runner=runner, data_mode="mock", save=False)

    # a "research" rerun without extra research is dropped, so the loop stops instead of re-validating
    assert len(report["iterations"]) == 1
    assert runner.calls["validation"] == 1 and runner.calls["orchestrator"] == 1
    assert report["iterations"][0]["decision"] == {"next_steps": [], "extra_research": []}
    assert any("No useful additional research" in e["detail"] for e in report["events"])

    # layer 2 and research output coerced
    assert report["validation"]["llm"]["pass"] is False
    assert report["validation"]["llm"]["judgement"] == "Not passed."
    assert report["iterations"][0]["coverage_notes"] == "Coverage ok."

    # statements: the bare string is dropped, the rest has text/claim_refs of the right type
    statements = report["interpretation"]
    assert len(statements) == 2 and all(isinstance(s["text"], str) for s in statements)
    assert statements[0]["claim_refs"] == ["C-VAC-ai_engineer-count"] and statements[0]["validated"]
    assert not statements[1]["validated"]

    # strategy: only recommendations that passed the post-check, every field of the right type
    strategy = report["strategy"]
    valid_ids = {r["id"] for r in strategy["recommendations"]}
    assert valid_ids == set(strategy["check"]["valid_ids"]) == {"R1", "R3", "R4"}
    assert [r["id"] for r in strategy["rejected"]] == ["R2"]  # hire with a dict as source id
    validated = {c["claim_id"] for c in report["claims"] if c["validated"]}
    for rec in strategy["recommendations"]:
        assert isinstance(rec["text"], str) and set(rec["claim_refs"]) <= validated
        assert all(isinstance(s, str) for s in rec["source_ids"])
    monitor = next(r for r in strategy["recommendations"] if r["action"] == "monitor")
    assert monitor["source_ids"] == ["S-VAC-role.ai_engineer"]
    assert strategy["rationale"] == ""
    assert strategy["confidence"] == "medium"  # "High" from the model, capped because validation did not pass

    # consumers of the report do not crash
    deploy.ReportPrinter().print(report)
    out = capsys.readouterr().out
    assert "R1 [no_advice]" in out and "claims: -" in out
    json.dumps(report, ensure_ascii=False, default=str)


# --- offline behaviour and payload sizes -----------------------------------------------------------------------


def test_offline_advice_is_unchanged_with_the_trimmed_strategy_payload(offline_run):
    report, payload = offline_run.report, offline_run.runner.payloads["strategy"][0]
    recs = [(r["id"], r["action"], r["role_id"], r.get("to_role_id")) for r in report["strategy"]["recommendations"]]
    assert recs == EXPECTED_OFFLINE_RECS and not report["strategy"]["rejected"]

    claims = payload["claims"]
    assert claims and all("text" not in c for c in claims)
    assert not [c for c in claims if "-skill." in c["claim_id"]]
    assert {(c["dataset"], c["metric"]) for c in claims} == {
        ("vacancies", "n_eff"),
        ("vacancies", "demand_index"),
        ("vacancies", "growth_pct"),
        ("tenders", "growth_pct"),
        ("financial", "margin_pct"),
    }
    assert all(c["claim_id"].endswith("-margin_pct-base") for c in claims if c["dataset"] == "financial")

    size = report["metrics"]["payload_chars"]["strategy"]
    assert size == len(json.dumps(payload, ensure_ascii=False, default=str))
    assert size < 30000  # was ~62K characters with every claim and its text

    # the post-check still receives ALL valid claims, not only the ones in the payload
    assert offline_run.post_check_claims[0] == sum(c["validated"] for c in report["claims"]) > len(claims)


def test_every_tool_call_of_the_run_is_logged_with_an_id(offline_run):
    calls = offline_run.report["tool_calls"]
    assert [c["call_id"] for c in calls] == [f"TC-{i:04d}" for i in range(1, len(calls) + 1)]
    assert {c["tool"] for c in calls} <= set(T.TOOL_FUNCTIONS)


def test_report_is_json_serialisable(offline_run):
    json.dumps(offline_run.report, ensure_ascii=False, default=str)
