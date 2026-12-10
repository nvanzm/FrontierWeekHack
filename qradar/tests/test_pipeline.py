"""
The Q-Radar run (pipeline.py) without Azure: LLM output with the wrong shape (a fake runner that returns crafted
data), the decision of the orchestrator, and the claim selection for the Strategy payload. Mock data only.
"""

import copy
import json

import qradar_core as T
from qradar_core import agents as A
from qradar_core import pipeline as P
from qradar_core.reporting import ReportPrinter

from fakes import MalformedRunner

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
    # No "research" override: collection runs deterministically, so no model output reaches that step. The
    # coercion of a malformed research answer is covered by test_agent_output.py.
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
        "trend": trend,
        "validation": validation,
        "orchestrator": orchestrator,
        "strategy": strategy,
    }


def test_run_qradar_survives_malformed_llm_output_and_keeps_only_validated_output(capsys):
    runner = MalformedRunner(_malformed_overrides())
    report = P.run_qradar(runner=runner, data_mode="mock", save=False)

    # a "research" rerun without extra research is dropped, so the loop stops instead of re-validating
    assert len(report["iterations"]) == 1
    assert runner.calls["validation"] == 1 and runner.calls["orchestrator"] == 1
    assert report["iterations"][0]["decision"] == {"next_steps": [], "extra_research": []}
    assert any("No useful additional research" in e["detail"] for e in report["events"])

    # layer 2 output coerced; the coverage notes come from the run context, not from a model
    assert report["validation"]["llm"]["pass"] is False
    assert report["validation"]["llm"]["judgement"] == "Not passed."
    assert "unique" in report["iterations"][0]["coverage_notes"]
    assert "research" not in report["metrics"]["per_agent"]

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
    ReportPrinter().print(report)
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


# --- characterisation: collection and claims must not move ------------------------------------------------------

# Locked in while the Market Research and Financial agents still drove collection, so that replacing them with
# deterministic code can be shown to change nothing: the same records, the same searches, the same claims.
# Offline, mock data, with the demo error (so the feedback loop runs all three iterations).
EXPECTED_RECORD_COUNTS = {'vacancies': 672, 'tenders': 235}
# one line per search: "<dataset>:<role_id>:p<page>:i<iteration>:+<new records>"
_SEARCHES = """
vacancies:ai_engineer:p1:i0:+30 vacancies:data_engineer:p1:i0:+30 vacancies:data_scientist:p1:i0:+30
vacancies:java_developer:p1:i0:+30 vacancies:cloud_engineer:p1:i0:+30 vacancies:devops_engineer:p1:i0:+30
vacancies:security_engineer:p1:i0:+30 vacancies:frontend_developer:p1:i0:+30 vacancies:dotnet_developer:p1:i0:+30
vacancies:python_developer:p1:i0:+30 vacancies:solution_architect:p1:i0:+30 vacancies:business_analyst:p1:i0:+30
vacancies:oracle_apex_developer:p1:i0:+25 vacancies:integration_specialist:p1:i0:+22
vacancies:test_engineer:p1:i0:+22 vacancies:salesforce_consultant:p1:i0:+12 tenders:ai_engineer:p1:i0:+30
tenders:data_engineer:p1:i0:+26 tenders:data_scientist:p1:i0:+9 tenders:java_developer:p1:i0:+26
tenders:cloud_engineer:p1:i0:+24 tenders:devops_engineer:p1:i0:+11 tenders:security_engineer:p1:i0:+17
tenders:frontend_developer:p1:i0:+6 tenders:dotnet_developer:p1:i0:+8 tenders:python_developer:p1:i0:+4
tenders:solution_architect:p1:i0:+8 tenders:business_analyst:p1:i0:+20 tenders:oracle_apex_developer:p1:i0:+9
tenders:integration_specialist:p1:i0:+12 tenders:test_engineer:p1:i0:+8 tenders:salesforce_consultant:p1:i0:+2
vacancies:data_engineer:p2:i1:+30 vacancies:cloud_engineer:p2:i1:+25 vacancies:devops_engineer:p2:i1:+15
vacancies:business_analyst:p2:i1:+14 tenders:data_engineer:p2:i1:+5 tenders:java_developer:p2:i1:+10
vacancies:data_scientist:p2:i1:+23 vacancies:frontend_developer:p2:i1:+10 vacancies:python_developer:p2:i1:+6
vacancies:ai_engineer:p2:i1:+30 vacancies:security_engineer:p2:i1:+9 vacancies:dotnet_developer:p2:i1:+9
vacancies:java_developer:p2:i1:+30 vacancies:solution_architect:p2:i1:+1 tenders:ai_engineer:p2:i1:+0
tenders:integration_specialist:p2:i1:+0 vacancies:data_engineer:p3:i2:+2 vacancies:ai_engineer:p3:i2:+13
vacancies:java_developer:p3:i2:+11 vacancies:cloud_engineer:p3:i2:+1 vacancies:data_scientist:p3:i2:+2
"""
_CLAIM_IDS = """
C-FIN-ai_engineer-margin_eur-base C-FIN-ai_engineer-margin_pct-base C-FIN-ai_engineer-margin_pct-high
C-FIN-ai_engineer-margin_pct-low C-FIN-business_analyst-margin_eur-base C-FIN-business_analyst-margin_pct-base
C-FIN-business_analyst-margin_pct-high C-FIN-business_analyst-margin_pct-low C-FIN-cloud_engineer-margin_eur-base
C-FIN-cloud_engineer-margin_pct-base C-FIN-cloud_engineer-margin_pct-high C-FIN-cloud_engineer-margin_pct-low
C-FIN-data_engineer-margin_eur-base C-FIN-data_engineer-margin_pct-base C-FIN-data_engineer-margin_pct-high
C-FIN-data_engineer-margin_pct-low C-FIN-data_scientist-margin_eur-base C-FIN-data_scientist-margin_pct-base
C-FIN-data_scientist-margin_pct-high C-FIN-data_scientist-margin_pct-low C-FIN-devops_engineer-margin_eur-base
C-FIN-devops_engineer-margin_pct-base C-FIN-devops_engineer-margin_pct-high C-FIN-devops_engineer-margin_pct-low
C-FIN-dotnet_developer-margin_eur-base C-FIN-dotnet_developer-margin_pct-base C-FIN-dotnet_developer-margin_pct-high
C-FIN-dotnet_developer-margin_pct-low C-FIN-frontend_developer-margin_eur-base
C-FIN-frontend_developer-margin_pct-base C-FIN-frontend_developer-margin_pct-high
C-FIN-frontend_developer-margin_pct-low C-FIN-java_developer-margin_eur-base C-FIN-java_developer-margin_pct-base
C-FIN-java_developer-margin_pct-high C-FIN-java_developer-margin_pct-low C-FIN-security_engineer-margin_eur-base
C-FIN-security_engineer-margin_pct-base C-FIN-security_engineer-margin_pct-high
C-FIN-security_engineer-margin_pct-low C-TND-ai_engineer-count C-TND-ai_engineer-growth C-TND-ai_engineer-index
C-TND-business_analyst-count C-TND-business_analyst-growth C-TND-business_analyst-index C-TND-cloud_engineer-count
C-TND-cloud_engineer-growth C-TND-cloud_engineer-index C-TND-data_engineer-count C-TND-data_engineer-growth
C-TND-data_engineer-index C-TND-data_scientist-count C-TND-data_scientist-growth C-TND-data_scientist-index
C-TND-devops_engineer-count C-TND-devops_engineer-growth C-TND-devops_engineer-index C-TND-dotnet_developer-count
C-TND-dotnet_developer-growth C-TND-dotnet_developer-index C-TND-frontend_developer-count
C-TND-frontend_developer-growth C-TND-frontend_developer-index C-TND-integration_specialist-count
C-TND-integration_specialist-growth C-TND-integration_specialist-index C-TND-java_developer-count
C-TND-java_developer-growth C-TND-java_developer-index C-TND-oracle_apex_developer-count
C-TND-oracle_apex_developer-growth C-TND-oracle_apex_developer-index C-TND-python_developer-count
C-TND-python_developer-growth C-TND-python_developer-index C-TND-salesforce_consultant-count
C-TND-salesforce_consultant-growth C-TND-salesforce_consultant-index C-TND-security_engineer-count
C-TND-security_engineer-growth C-TND-security_engineer-index C-TND-skill.agile_scrum-count C-TND-skill.aws-count
C-TND-skill.azure-count C-TND-skill.devsecops-count C-TND-skill.java-count C-TND-skill.microservices-count
C-TND-skill.power_bi-count C-TND-skill.rest_api-count C-TND-skill.spring_boot-count C-TND-skill.sql-count
C-TND-solution_architect-count C-TND-solution_architect-growth C-TND-solution_architect-index
C-TND-test_engineer-count C-TND-test_engineer-growth C-TND-test_engineer-index C-VAC-ai_engineer-count
C-VAC-ai_engineer-growth C-VAC-ai_engineer-index C-VAC-business_analyst-count C-VAC-business_analyst-growth
C-VAC-business_analyst-index C-VAC-cloud_engineer-count C-VAC-cloud_engineer-growth C-VAC-cloud_engineer-index
C-VAC-data_engineer-count C-VAC-data_engineer-growth C-VAC-data_engineer-index C-VAC-data_scientist-count
C-VAC-data_scientist-growth C-VAC-data_scientist-index C-VAC-devops_engineer-count C-VAC-devops_engineer-growth
C-VAC-devops_engineer-index C-VAC-dotnet_developer-count C-VAC-dotnet_developer-growth C-VAC-dotnet_developer-index
C-VAC-frontend_developer-count C-VAC-frontend_developer-growth C-VAC-frontend_developer-index
C-VAC-integration_specialist-count C-VAC-integration_specialist-growth C-VAC-integration_specialist-index
C-VAC-java_developer-count C-VAC-java_developer-growth C-VAC-java_developer-index C-VAC-oracle_apex_developer-count
C-VAC-oracle_apex_developer-growth C-VAC-oracle_apex_developer-index C-VAC-python_developer-count
C-VAC-python_developer-growth C-VAC-python_developer-index C-VAC-salesforce_consultant-count
C-VAC-salesforce_consultant-growth C-VAC-salesforce_consultant-index C-VAC-security_engineer-count
C-VAC-security_engineer-growth C-VAC-security_engineer-index C-VAC-skill.agile_scrum-count C-VAC-skill.azure-count
C-VAC-skill.devsecops-count C-VAC-skill.docker-count C-VAC-skill.machine_learning-count
C-VAC-skill.microservices-count C-VAC-skill.power_bi-count C-VAC-skill.python-count C-VAC-skill.rest_api-count
C-VAC-skill.sql-count C-VAC-solution_architect-count C-VAC-solution_architect-growth C-VAC-solution_architect-index
C-VAC-test_engineer-count C-VAC-test_engineer-growth C-VAC-test_engineer-index
"""


EXPECTED_SEARCHES, EXPECTED_CLAIM_IDS = _SEARCHES.split(), _CLAIM_IDS.split()


def test_offline_collection_and_claims_are_unchanged(offline_run):
    report = offline_run.report
    assert {k: len(v) for k, v in report["research"]["records"].items()} == EXPECTED_RECORD_COUNTS
    searches = [f"{e['dataset']}:{e['role_id']}:p{e['page']}:i{e['iteration']}:+{e['n_new']}"
                for e in report["research"]["search_log"]]
    assert searches == EXPECTED_SEARCHES
    assert sorted(c["claim_id"] for c in report["claims"]) == EXPECTED_CLAIM_IDS
    assert report["research"]["coverage_notes"]


def test_a_repeat_collection_of_the_same_queries_still_de_duplicates():
    """
    Deterministic collection is the only path now, so it must de-duplicate even when every query of the
    iteration is already in the search log — the agent it replaces called `dedupe` on every pass.
    """
    ctx = T.RunContext(data_mode="mock")
    queries = A.default_queries(ctx, page=1)
    A.run_research_guard(ctx, queries)
    dedupes = sum(1 for c in ctx.tool_calls if c["tool"] == "dedupe")
    assert dedupes == len(T.DATASETS)

    ctx.iteration = 1
    A.run_research_guard(ctx, queries)   # nothing new to search: every query is already logged
    assert sum(1 for c in ctx.tool_calls if c["tool"] == "dedupe") == dedupes + len(T.DATASETS)
