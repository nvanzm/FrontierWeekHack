"""
Challenge 4: Production Workflow — SDK Track (Q-Radar)

Part A — full orchestration in Python (the real Q-Radar):
    Orchestrator -> Market Research -> (Trend Analysis || Financial) -> Validation (layer 1 code + layer 2 LLM)
      -> not reliable? back to the Orchestrator (max 2 iterations: extra research and/or re-run)
      -> Strategy (+ deterministic post-check on every recommendation) -> one report JSON.
Part B — a simplified, LINEAR portal workflow (WorkflowAgentDefinition, YAML):
    Research -> Trend -> Validation -> Strategy, with the data inline in the prompt.
    Portal workflows run sequentially and cannot handle function-call loops; see README.
    According to the SDK docstring Foundry retires workflows on 1 December 2026: a Part B failure is reported
    and does not affect Part A (the complete Q-Radar).

Usage:
    python deploy.py                    # Foundry if PROJECT_CONNECTION_STRING is set, otherwise offline
    python deploy.py --offline          # offline orchestration (no Azure, no LLM)
    python deploy.py --inject-error     # demo: corrupt a claim in iteration 0; Validation must catch it
    python deploy.py --question "..."   # optional question for the Strategy Agent
    python deploy.py --skip-workflow    # only Part A
"""

import argparse
import concurrent.futures
import contextvars
import copy
import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
BUILD_DIR = HERE.parent / "challenge-1-build"
RUNS_DIR = HERE / "runs"
sys.path.insert(0, str(BUILD_DIR))


def _find_repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / ".env").exists():
            return parent
    return Path(__file__).resolve().parents[2]


env_path = _find_repo_root() / ".env"
load_dotenv(env_path)

import agents as A  # noqa: E402
import tools as T  # noqa: E402
from telemetry import current_trace_id, set_attrs, span  # noqa: E402

PROJECT_CONNECTION_STRING = os.getenv("PROJECT_CONNECTION_STRING")
MODEL_DEPLOYMENT_NAME = os.getenv("MODEL_DEPLOYMENT_NAME", "gpt-5.4")
WORKFLOW_AGENT_NAME = os.getenv("WORKFLOW_AGENT_NAME", "") or "qradar-linear-workflow"
EXTRA_RESEARCH_BUDGET = int(os.getenv("QRADAR_EXTRA_RESEARCH_BUDGET", "24"))   # searches per feedback iteration


# =============================================================================
# Step 1 — agents
# =============================================================================

def ensure_agents_deployed(runner: A.AgentRunner, redeploy: bool = False) -> list[str]:
    """Create all Q-Radar agents if missing or changed; reuse existing ones."""
    print("=== Step 1: Ensure Agents Are Deployed ===")
    if runner.backend != "foundry":
        print("  Offline-modus: geen Foundry-agents nodig (dezelfde tools, regels i.p.v. LLM).")
        return []
    log = runner.ensure_agents(list(A.AGENTS.values()), redeploy=redeploy)
    for line in log:
        print(line)
    return [spec.name for spec in A.AGENTS.values()]


# =============================================================================
# Step 2 — orchestration helpers
# =============================================================================

def focus_roles(ctx: T.RunContext, min_n: int = 10, limit: int = 10) -> list[str]:
    """Roles the Financial Agent works on: enough vacancies (deterministic count, so it is reproducible)."""
    counts = {}
    for rec in ctx.unique("vacancies")[0]:
        if T.record_weight(rec, ctx.assumptions) > 0 and not rec["flags"].get("injection_suspected"):
            role = ctx.det_classification(rec)["role"]
            if role:
                counts[role] = counts.get(role, 0) + 1
    ranked = sorted((r for r, n in counts.items() if n >= min_n), key=lambda r: (-counts[r], r))
    return ranked[:limit]


def _dataset_of(call: dict) -> str | None:
    """Dataset of a logged tool call; None when the (LLM-supplied) argument is invalid, e.g. a list."""
    try:
        return T._dataset((call.get("args") or {}).get("dataset", "vacancies"))
    except (ValueError, AttributeError, TypeError):
        return None


def ensure_final_stats(ctx: T.RunContext):
    """Make sure the statistics reflect all classifications of this iteration (authoritative computation)."""
    calls = [c for c in ctx.tool_calls if c["iteration"] == ctx.iteration]
    for kind in T.DATASETS:
        compute_idx = [i for i, c in enumerate(calls) if c["tool"] == "compute_demand_stats" and _dataset_of(c) == kind]
        submit_idx = [i for i, c in enumerate(calls) if c["tool"] == "submit_classifications" and _dataset_of(c) == kind]
        stale = (not compute_idx or (submit_idx and max(submit_idx) > max(compute_idx))
                 or ctx.latest_stats.get(kind, {}).get("iteration") != ctx.iteration)
        if stale:
            ctx.call_tool("compute_demand_stats", {"dataset": kind}, agent="orchestrator")


def ensure_financial(ctx: T.RunContext, roles: list[str], rerun: bool):
    for role in roles:
        current = ctx.financial.get(role)
        if current is None or (rerun and current.get("iteration") != ctx.iteration):
            ctx.call_tool("estimate_margin", {"role_id": role}, agent="orchestrator")


def collect_claims(ctx: T.RunContext, roles: list[str]) -> list[dict]:
    claims = copy.deepcopy(ctx.latest_claims.get("vacancies", []) + ctx.latest_claims.get("tenders", []))
    for role in roles:
        claims.extend(copy.deepcopy(ctx.financial[role]["claims"]))
    return claims


def inject_demo_error(claims: list[dict]) -> dict:
    """Demo: simulate a faulty agent output — one inflated number and one claim without sources."""
    counts = [c for c in claims if c["dataset"] == "vacancies" and c["metric"] == "n_eff"
              and not c["claim_id"].startswith("C-VAC-skill")]
    target = max(counts, key=lambda c: c["value"])
    original = target["value"]
    target["value"] = round(original * 1.5, 1)
    target["text"] = target["text"].replace(T.fmt_nl(original), T.fmt_nl(target["value"]), 1)
    second = next(c for c in claims if c["dataset"] == "vacancies" and c["metric"] == "vraag_index"
                  and c["subject"] != target["subject"])
    second["source_ids"] = []
    return {"description": "Bewust ingebouwde fout: één opgeblazen getal en één claim zonder bron-ID.",
            "value_claim": target["claim_id"], "original_value": original, "injected_value": target["value"],
            "source_claim": second["claim_id"]}


# LLM output can be valid JSON with the wrong shape. AgentRunner.run falls back on such output, but every
# consumer below is defensive as well (defense in depth): these helpers coerce instead of crashing.

def _as_dict_list(value) -> list[dict]:
    """A list of objects from an LLM: a single dict becomes a list; anything that is not a dict is dropped."""
    if isinstance(value, dict):
        return [value]
    if not isinstance(value, (list, tuple)):
        return []
    return [v for v in value if isinstance(v, dict)]


def _as_text(value) -> str:
    """A text field from an LLM: None becomes "", a list is joined, anything else becomes a string."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        return " ".join(_as_text(v) for v in value if v is not None)
    return str(value)


def _as_str_list(value) -> list[str]:
    """An ID list from an LLM: a single ID becomes a list, empty items are dropped and other items become strings,
    so the post-check rejects an unknown ID instead of crashing on it."""
    out = []
    for item in value if isinstance(value, (list, tuple)) else [value]:
        text = item.strip() if isinstance(item, str) else ("" if item is None else str(item))
        if text:
            out.append(text)
    return out


def sanitize_decision(decision: dict | None, options: list[dict], budget: int) -> dict:
    """The orchestrator LLM may only choose from the research options; code enforces the budget.
    Research only happens through extra_research queries, so a "research" rerun step is dropped."""
    decision = decision if isinstance(decision, dict) else {}
    allowed = {(o["dataset"], o["role_id"]): o for o in options}
    extra, seen = [], set()
    for item in _as_dict_list(decision.get("extra_research")):
        key = (item.get("dataset"), item.get("role_id"))
        if not all(isinstance(k, str) for k in key):
            continue
        if key in allowed and key not in seen and len(extra) < budget:
            seen.add(key)
            extra.append({"dataset": key[0], "role_id": key[1], "page": allowed[key]["next_page"]})
    steps = [s for s in _as_dict_list(decision.get("next_steps"))
             if (s.get("agent") in ("trend", "financial") and s.get("action") in ("rerun", "extra_research"))
             or (s.get("agent") == "research" and s.get("action") == "extra_research")]
    return {"next_steps": steps, "extra_research": extra}


def as_bool(value) -> bool:
    """LLMs sometimes return "false" as a string; bool("false") would be True."""
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "yes", "ja")


NO_ADVICE_TEXT = "Geen advies: onvoldoende gevalideerde data."


def normalise_advice(advice: dict | None) -> dict:
    """Coerce the Strategy output to the shape the post-check and the report expect."""
    advice = dict(advice) if isinstance(advice, dict) else {}
    recs = []
    for i, raw in enumerate(_as_dict_list(advice.get("recommendations")), start=1):
        # Whitelist: extra keys the model adds (and that no check looks at) never reach the report or the UI.
        rec = {"action": _as_text(raw.get("action"))}   # key order = the order the offline strategy writes
        for key in ("role_id", "to_role_id"):
            rec[key] = None if raw.get(key) is None else _as_text(raw[key])
        rec["text"] = _as_text(raw.get("text"))
        if rec["action"] == "geen_advies" and not rec["text"].strip():
            rec["text"] = NO_ADVICE_TEXT
        rec["claim_refs"] = _as_str_list(raw.get("claim_refs"))
        rec["id"] = f"R{i}"   # unique ids, whatever the model returned
        rec["source_ids"] = _as_str_list(raw.get("source_ids"))
        recs.append(rec)
    advice["recommendations"] = recs
    advice["rationale"] = _as_text(advice.get("rationale"))
    confidence = _as_text(advice.get("confidence")).strip().lower()
    advice["confidence"] = confidence if confidence in ("laag", "middel", "hoog") else "laag"
    return advice


def normalise_statements(value) -> list[dict]:
    """Trend interpretation: only dict statements, with the text as str and claim_refs as a list of str."""
    return [dict(s, text=_as_text(s.get("text")), claim_refs=_as_str_list(s.get("claim_refs")))
            for s in _as_dict_list(value)]


def compact_claim(c: dict) -> dict:
    keys = ("claim_id", "dataset", "subject", "metric", "value", "status", "text", "source_ids", "ci95",
            "significant", "n", "label")
    return {k: c[k] for k in keys if k in c}


STRATEGY_CLAIM_KEYS = ("claim_id", "dataset", "subject", "metric", "value", "status", "source_ids", "ci95",
                       "significant", "n", "label")


def is_strategy_claim(c: dict) -> bool:
    """Claims advice is based on: role-level vacancy count/index/growth, tender growth and the base-scenario
    margin. Skill claims, tender counts/indices and the low/high scenarios stay out of the LLM payloads: with them
    the Strategy payload was ~62K characters, while GlobalStandard capacity 10 is ~10K tokens per minute."""
    claim_id, dataset, metric = str(c.get("claim_id", "")), c.get("dataset"), c.get("metric")
    if "-skill." in claim_id:
        return False
    if dataset == "vacancies":
        return metric in ("n_eff", "vraag_index", "growth_pct")
    if dataset == "tenders":
        return metric == "growth_pct"
    return dataset == "financial" and metric == "margin_pct" and claim_id.endswith("-base")


def strategy_claims(claims: list[dict], keys: tuple = STRATEGY_CLAIM_KEYS) -> list[dict]:
    """Compact view (without the long text) of the claims selected by is_strategy_claim."""
    return [{k: c[k] for k in keys if k in c} for c in claims if is_strategy_claim(c)]


def agent_metrics(results: dict) -> dict:
    out = {}
    for key, items in results.items():
        if not items:
            continue
        out[key] = {"calls": len(items), "latency_s": round(sum(r.latency_s for r in items), 2),
                    "input_tokens": sum(r.input_tokens for r in items),
                    "output_tokens": sum(r.output_tokens for r in items),
                    "tool_calls": sum(len(r.tool_call_ids) for r in items),
                    "fallbacks": sum(1 for r in items if r.fallback_used),
                    "backend": items[-1].backend}
    return out


def emit_claim_spans(claims: list[dict], valid_ids: set, recommendations: list[dict]):
    """One span per claim and per recommendation: the 'claim -> tool call' trail in App Insights."""
    for c in claims:
        derived = c.get("derived_by") or {}
        with span("qradar.claim", **{"qradar.claim_id": c.get("claim_id", ""), "qradar.claim.text": c.get("text", ""),
                                     "qradar.claim.value": c.get("value"), "qradar.claim.dataset": c.get("dataset", ""),
                                     "qradar.claim.source_ids": c.get("source_ids", []),
                                     "qradar.claim.tool": derived.get("tool", ""),
                                     "qradar.claim.call_id": derived.get("call_id") or "",
                                     "qradar.claim.validated": c.get("claim_id") in valid_ids}):
            pass
    for rec in recommendations:
        with span("qradar.recommendation", **{"qradar.recommendation.id": rec.get("id", ""),
                                              "qradar.recommendation.action": rec.get("action", ""),
                                              "qradar.recommendation.role": rec.get("role_id") or "",
                                              "qradar.recommendation.text": rec.get("text", ""),
                                              "qradar.recommendation.claim_refs": rec.get("claim_refs") or [],
                                              "qradar.recommendation.source_ids": rec.get("source_ids") or []}):
            pass


# =============================================================================
# Step 2 — the Q-Radar run
# =============================================================================

class QRadarRun:
    """
    One Q-Radar run as a sequence of steps.

    run_qradar() drives these steps in a loop. The Microsoft Agent Framework workflow (qradar-workflow/) calls the
    SAME steps from its executors, so there is one implementation of the logic and one set of tests for both.

    Order within an iteration: start_iteration -> research -> (run_trend || run_financial) -> collect -> validate
    -> decide (back to start_iteration while validation is not satisfied); after the loop: advise -> report.
    """

    def __init__(self, runner: A.AgentRunner | None = None, backend: str | None = None, data_mode: str | None = None,
                 assumptions: dict | None = None, inject_error: bool = False, question: str | None = None,
                 faults: dict | None = None, on_event=None):
        self.runner = runner or A.AgentRunner(backend)
        self.ctx = T.RunContext(data_mode=data_mode, assumptions=assumptions, faults=faults,
                                inject_error=inject_error, on_event=on_event)
        if self.runner.backend == "foundry":
            self.runner.openai  # initialise the client once before the parallel branch
        self.inject_error = inject_error
        self.question = question
        self.max_iterations = int(self.ctx.analysis["max_iterations"])
        self.started_at = datetime.now(timezone.utc)
        self.t0 = time.perf_counter()
        self.results = {key: [] for key in A.AGENTS}
        self.iterations: list[dict] = []
        self.injected = None
        self.trend_data: dict = {}
        self.final: dict = {}
        self.queries: list[dict] = []
        self.rerun: set = {"trend", "financial"}
        self.roles: list[str] = []
        self.record: dict = {}
        self.claims: list[dict] = []
        self.statements: list[dict] = []
        self.errors: list[dict] = []
        self.next_iteration = 0
        self.advised = False

    # --- loop control -----------------------------------------------------------------------------
    def begin(self):
        self.ctx.emit("orchestrator", "start", "Marktonderzoek gestart: alle rollen, pagina 1 per bron.")
        self.queries = A.default_queries(self.ctx, page=1)
        self.rerun = {"trend", "financial"}

    def start_iteration(self, iteration: int | None = None) -> int:
        """Begin the next pass (0, 1, 2 ...). The iteration record keeps the queries and re-runs of this pass."""
        iteration = self.next_iteration if iteration is None else iteration
        self.next_iteration = iteration + 1
        self.ctx.iteration = iteration
        self.record = {"iteration": iteration, "queries": self.queries, "rerun": sorted(self.rerun)}
        return iteration

    # --- Market Research --------------------------------------------------------------------------
    def research(self) -> dict:
        ctx = self.ctx
        if self.queries:
            res = self.runner.run(A.AGENTS["research"], {"queries": self.queries}, ctx,
                                  intro="Verzamel vacatures en inhuuropdrachten voor de zoekvragen in de payload.")
            self.results["research"].append(res)
            self.record["guard_executed"] = A.run_research_guard(ctx, self.queries)
            research_data = res.data if isinstance(res.data, dict) else {}
            self.record["coverage_notes"] = _as_text(research_data.get("coverage_notes")) or A.coverage_notes(ctx)
        self.roles = focus_roles(ctx) if ("financial" in self.rerun or not self.roles) else self.roles
        return {"queries": len(self.queries), "records": {k: len(ctx.store[k]) for k in T.DATASETS},
                "guard_executed": self.record.get("guard_executed", []), "roles": list(self.roles)}

    # --- Trend Analysis || Financial ----------------------------------------------------------------
    def run_trend(self):
        if "trend" not in self.rerun:
            return None
        res = self.runner.run(A.AGENTS["trend"], {"datasets": list(T.DATASETS)}, self.ctx,
                              "Voer de trendanalyse uit (MODE A).")
        self.results["trend"].append(res)
        self.trend_data = res.data if isinstance(res.data, dict) else {}
        return res

    def run_financial(self):
        if "financial" not in self.rerun or not self.roles:
            return None
        res = self.runner.run(A.AGENTS["financial"], {"role_ids": self.roles}, self.ctx,
                              "Bereken indicatieve marges voor alle rollen in de payload.")
        self.results["financial"].append(res)
        return res

    def analyse_parallel(self):
        """Trend Analysis Agent and Financial Agent in parallel (trace context propagated to the threads)."""
        with concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="qradar") as pool:
            futures = [pool.submit(contextvars.copy_context().run, step) for step in (self.run_trend,
                                                                                      self.run_financial)]
            for future in futures:
                future.result()

    def collect(self) -> dict:
        """Authoritative statistics and margins, claims and statements of this iteration (+ the demo error)."""
        ctx = self.ctx
        ensure_final_stats(ctx)
        ensure_financial(ctx, self.roles, "financial" in self.rerun)
        self.claims = collect_claims(ctx, self.roles)
        self.statements = normalise_statements(copy.deepcopy(self.trend_data.get("interpretation")))
        if self.inject_error and ctx.iteration == 0:
            self.injected = inject_demo_error(self.claims)
            ctx.emit("orchestrator", "info", "Demo: bewust een fout in de trendclaims gezet.")
        return {"claims": len(self.claims), "statements": len(self.statements), "roles": list(self.roles),
                "injected_error": self.injected}

    # --- Validation: layer 1 (code) + layer 2 (LLM) ---------------------------------------------------
    def validate(self) -> dict:
        ctx = self.ctx
        ctx.emit("validation", "start", "Laag 1: deterministische controles")
        layer1 = T.validate_layer1(ctx, self.claims, self.statements)
        self.errors = [i for i in layer1["issues"] if i["severity"] == "error"]
        ctx.emit("validation", "info", f"Laag 1: {'akkoord' if layer1['pass'] else 'NIET akkoord'} — "
                                       f"{len(self.errors)} fouten, {len(layer1['needs_more_research'])} "
                                       "rollen kunnen aanvullend onderzocht worden.")
        vac = ctx.latest_stats["vacancies"]
        payload = {
            "layer1": {"pass": layer1["pass"], "issues": layer1["issues"][:25], "checks": layer1["checks"]},
            "research_options": layer1["needs_more_research"],
            "roles_sufficient": [r["role_id"] for r in vac["roles"] if r["n_eff"] >= ctx.min_trend_n],
            "coverage": {k: {f: ctx.latest_stats[k][f] for f in ("n_unique", "n_classified", "n_unclassified",
                                                                 "duplicate_ratio_pct", "excluded")}
                         for k in T.DATASETS},
            "bias_notes": vac["bias_notes"], "data_mode": ctx.data_mode,
        }
        val_res = self.runner.run(A.AGENTS["validation"], payload, ctx,
                                  intro="Beoordeel of de bevindingen voldoende onderbouwd zijn (laag 2).")
        self.results["validation"].append(val_res)
        llm_val = dict(val_res.data) if isinstance(val_res.data, dict) else {}
        llm_val["pass"] = as_bool(llm_val.get("pass", False))
        if "judgement" in llm_val:
            llm_val["judgement"] = _as_text(llm_val["judgement"])
        passed = bool(layer1["pass"] and llm_val["pass"])
        actionable = bool(self.errors or layer1["needs_more_research"])
        self.record.update(layer1=layer1, llm_validation=llm_val, passed=passed)
        self.iterations.append(self.record)
        self.final = {"claims": self.claims, "statements": self.statements, "layer1": layer1,
                      "llm_validation": llm_val, "passed": passed}
        stop = passed or not actionable
        if not stop and ctx.iteration == self.max_iterations:
            ctx.emit("orchestrator", "info", f"Maximum van {self.max_iterations} feedback-iteraties bereikt; "
                                             "door met gevalideerde claims.")
            stop = True
        return {"passed": passed, "stop": stop, "layer1_pass": bool(layer1["pass"]), "llm_pass": llm_val["pass"],
                "errors": len(self.errors), "needs_more_research": len(layer1["needs_more_research"]),
                "iteration": ctx.iteration, "judgement": llm_val.get("judgement", "")}

    # --- Orchestrator: additional research? -----------------------------------------------------------
    def decide(self) -> dict:
        ctx, layer1, llm_val = self.ctx, self.final["layer1"], self.final["llm_validation"]
        options = layer1["needs_more_research"]
        decision_res = self.runner.run(A.AGENTS["orchestrator"], {
            "validation": {"pass": layer1["pass"], "issues": self.errors[:20],
                           "llm_needs_more_research": llm_val.get("needs_more_research", [])},
            "research_options": options, "iteration": ctx.iteration,
            "remaining_iterations": self.max_iterations - ctx.iteration, "budget": EXTRA_RESEARCH_BUDGET,
        }, ctx, intro="Bepaal of aanvullend onderzoek nodig is, en waarover.")
        self.results["orchestrator"].append(decision_res)
        decision = sanitize_decision(decision_res.data, options, EXTRA_RESEARCH_BUDGET)
        self.record["decision"] = decision
        self.queries = [{"dataset": e["dataset"], "query": ctx.taxonomy.label(e["role_id"]), "page": e["page"]}
                        for e in decision["extra_research"]]
        self.rerun = {s.get("agent") for s in decision["next_steps"] if s.get("action") == "rerun"}
        if self.queries:
            self.rerun |= {"trend", "financial"}
        # Without new data or a trend/financial rerun, another pass would re-validate identical input
        if not self.queries and not self.rerun & {"trend", "financial"}:
            ctx.emit("orchestrator", "info", "Geen zinvol aanvullend onderzoek mogelijk; door naar Strategy.")
            return {"continue": False, "queries": 0, "rerun": [], "decision": decision}
        ctx.emit("orchestrator", "info", f"Iteratie {ctx.iteration + 1}: {len(self.queries)} extra zoekvragen, "
                                         f"opnieuw: {', '.join(sorted(self.rerun)) or '-'}")
        return {"continue": True, "queries": len(self.queries), "rerun": sorted(self.rerun), "decision": decision}

    # --- Strategy (only validated claims) + deterministic post-check ----------------------------------
    def advise(self) -> dict:
        ctx, final = self.ctx, self.final
        bad_claims = {i.get("claim_id") for i in final["layer1"]["issues"] if i["severity"] == "error"}
        self.valid_claims = [c for c in final["claims"] if c["claim_id"] not in bad_claims]
        self.valid_ids = {c["claim_id"] for c in self.valid_claims}
        bad_statements = {i.get("statement") for i in final["layer1"]["issues"] if "statement" in i}
        self.statements = [dict(s, validated=i not in bad_statements) for i, s in enumerate(final["statements"])]
        # Only the key claims, without their text, keep the payload within the TPM budget; the post-check below
        # still validates against ALL valid claims.
        strategy_payload = {
            "claims": strategy_claims(self.valid_claims), "rules": ctx.assumptions["rules"],
            "question": self.question, "data_mode": ctx.data_mode,
            "validation_status": "gevalideerd" if final["passed"] else "niet volledig gevalideerd",
            "llm_judgement": _as_text(final["llm_validation"].get("judgement")),
        }
        self.payload_chars = {"strategy": len(json.dumps(strategy_payload, ensure_ascii=False, default=str))}
        advice, advice_check, rejected = {}, {"pass": False, "issues": []}, []
        for attempt in range(2):
            intro = "Stel het advies op." if attempt == 0 else \
                "Je vorige advies faalde in de controle. Corrigeer het op basis van previous_issues."
            res = self.runner.run(A.AGENTS["strategy"], strategy_payload, ctx, intro=intro)
            self.results["strategy"].append(res)
            advice = normalise_advice(res.data)
            advice_check = T.validate_advice(ctx, advice, self.valid_claims)
            if advice_check["pass"]:
                break
            strategy_payload["previous_issues"] = advice_check["issues"]
        valid_rec_ids = set(advice_check.get("valid_ids", []))
        recommendations = [r for r in advice.get("recommendations", []) if r.get("id") in valid_rec_ids]
        for rec in advice.get("recommendations", []):
            if rec.get("id") not in valid_rec_ids:
                rejected.append({**rec, "issues": [i["message"] for i in advice_check["issues"]
                                                   if i.get("recommendation") == rec.get("id")]})
        rationale_ok = not any(i.get("recommendation") == "rationale" for i in advice_check["issues"])
        confidence = str(advice.get("confidence", "laag")).strip().lower()
        if not final["passed"] and confidence == "hoog":
            confidence = "middel"
        if not recommendations:
            # Nothing survived the post-check (or the model returned nothing): say so explicitly instead of
            # showing an empty advice next to a confident rationale.
            recommendations = [{"id": "R1", "action": "geen_advies", "role_id": None, "to_role_id": None,
                                "text": NO_ADVICE_TEXT, "claim_refs": [], "source_ids": []}]
            confidence = "laag"
            rationale_ok = False
            ctx.warnings.append("Geen enkel advies doorstond de post-check; standaard 'geen advies' getoond.")
        ctx.emit("strategy", "info", f"Post-check advies: {len(recommendations)} geldig, {len(rejected)} afgewezen.")
        emit_claim_spans(self.valid_claims, self.valid_ids, recommendations)
        self.advice, self.advice_check, self.rejected = advice, advice_check, rejected
        self.recommendations, self.rationale_ok, self.confidence = recommendations, rationale_ok, confidence
        self.advised = True
        return {"recommendations": len(recommendations), "rejected": len(rejected), "confidence": confidence,
                "post_check_passed": bool(advice_check.get("pass"))}

    # --- consolidated report ------------------------------------------------------------------------
    def report(self, trace_id: str | None = None, save: bool = True) -> dict:
        if not self.advised:
            raise RuntimeError("advise() moet vóór report() draaien")
        ctx, final, injected = self.ctx, self.final, self.injected
        caught = None
        if injected:
            first_issues = self.iterations[0]["layer1"]["issues"]
            caught = {"value_error_caught": any(i.get("claim_id") == injected["value_claim"] for i in first_issues),
                      "source_error_caught": any(i.get("claim_id") == injected["source_claim"] for i in first_issues)}
        elapsed = round(time.perf_counter() - self.t0, 2)
        metrics = agent_metrics(self.results)
        report = {
            "run_id": ctx.run_id, "started_at": self.started_at.isoformat(timespec="seconds"),
            "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "backend": self.runner.backend, "model": MODEL_DEPLOYMENT_NAME if self.runner.backend == "foundry" else None,
            "data_mode": ctx.data_mode, "synthetic_data": ctx.data_mode == "mock", "trace_id": trace_id,
            "question": self.question,
            "params": {"min_trend_n": ctx.min_trend_n, "max_iterations": self.max_iterations,
                       "page_size": ctx.analysis["page_size"], "max_pages": ctx.analysis["max_pages"],
                       "tool_budget": ctx.tool_budget},
            "assumptions": ctx.assumptions,
            "iterations": self.iterations,
            "research": {"coverage_notes": A.coverage_notes(ctx), "search_log": ctx.search_log,
                         "records": {k: [{f: r.get(f) for f in ("id", "title", "company", "location", "posted",
                                                                 "source", "url", "flags")}
                                         for r in ctx.store[k].values()] for k in T.DATASETS}},
            "vacancies": ctx.latest_stats.get("vacancies"), "tenders": ctx.latest_stats.get("tenders"),
            "financial": {r: {k: v for k, v in ctx.financial[r].items() if k != "claims"} for r in self.roles},
            "claims": [dict(compact_claim(c), derived_by=c["derived_by"], validated=c["claim_id"] in self.valid_ids)
                       for c in final["claims"]],
            "interpretation": self.statements,
            "validation": {"passed": final["passed"], "layer1": final["layer1"], "llm": final["llm_validation"]},
            "strategy": {"recommendations": self.recommendations, "rejected": self.rejected,
                         "rationale": self.advice.get("rationale", "") if self.rationale_ok else
                         "(onderbouwing afgewezen door de post-check: bevatte getallen zonder bron)",
                         "sources": sorted({s for r in self.recommendations for s in r.get("source_ids", [])}),
                         "confidence": self.confidence, "check": self.advice_check},
            "demo_injected_error": dict(injected, **caught) if injected else None,
            "metrics": {"latency_s_total": elapsed, "per_agent": metrics, "tool_calls_total": len(ctx.tool_calls),
                        "tokens_total": sum(m["input_tokens"] + m["output_tokens"] for m in metrics.values()),
                        "iterations": len(self.iterations),
                        "fallbacks": sum(m["fallbacks"] for m in metrics.values()),
                        "payload_chars": self.payload_chars},
            "tool_calls": ctx.tool_calls, "events": ctx.events, "warnings": ctx.warnings, "approval": None,
        }
        ctx.emit("orchestrator", "done", f"Run {ctx.run_id} klaar in {elapsed}s")
        if save:
            save_report(report)
        return report


def run_qradar(runner: A.AgentRunner | None = None, backend: str | None = None, data_mode: str | None = None,
               assumptions: dict | None = None, inject_error: bool = False, question: str | None = None,
               faults: dict | None = None, on_event=None, save: bool = True) -> dict:
    """Run one complete market-research run and return the consolidated report (dict)."""
    run = QRadarRun(runner=runner, backend=backend, data_mode=data_mode, assumptions=assumptions,
                    inject_error=inject_error, question=question, faults=faults, on_event=on_event)
    with span("qradar.run", **{"qradar.run_id": run.ctx.run_id, "qradar.backend": run.runner.backend,
                               "qradar.data_mode": run.ctx.data_mode, "qradar.inject_error": inject_error}) as run_span:
        trace_id = current_trace_id()
        run.begin()
        for iteration in range(run.max_iterations + 1):
            with span("qradar.iteration", **{"qradar.iteration": iteration}):
                run.start_iteration(iteration)
                run.research()
                run.analyse_parallel()
                run.collect()
                if run.injected and iteration == 0:
                    set_attrs(run_span, **{"qradar.demo.injected_error": run.injected})
                if run.validate()["stop"]:
                    break
                if not run.decide()["continue"]:
                    break
        run.advise()
        set_attrs(run_span, **{"qradar.iterations": len(run.iterations),
                               "qradar.validation.pass": run.final["passed"],
                               "qradar.recommendations": len(run.recommendations)})
    return run.report(trace_id=trace_id, save=save)


def save_report(report: dict) -> Path:
    RUNS_DIR.mkdir(exist_ok=True)
    path = RUNS_DIR / f"{report['run_id']}.json"
    for target in (path, RUNS_DIR / "latest.json"):
        with open(target, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=1, default=str)
    return path


def print_event(event: dict):
    print(f"  [iter {event['iteration']}] {event['agent']:<13s} {event['status']:<5s} {event['detail']}")


def print_report(report: dict):
    print("\n" + "=" * 72)
    print("Q-RADAR MARKTRAPPORT" + ("  —  SYNTHETISCHE MOCK-DATA" if report["synthetic_data"] else ""))
    print("=" * 72)
    print(f"  Run            : {report['run_id']}  (backend {report['backend']}, data {report['data_mode']})")
    for it in report["iterations"]:
        l1 = it["layer1"]
        print(f"  Iteratie {it['iteration']}     : laag 1 {'akkoord' if l1['pass'] else 'niet akkoord'} "
              f"({l1['n_errors']} fouten, {len(l1['needs_more_research'])} rollen aanvullend), "
              f"laag 2 {'akkoord' if it['llm_validation'].get('pass') else 'niet akkoord'}")
    if report["demo_injected_error"]:
        d = report["demo_injected_error"]
        print(f"  Demo-fout      : waarde {'GEVANGEN' if d['value_error_caught'] else 'GEMIST'}, "
              f"ontbrekende bron {'GEVANGEN' if d['source_error_caught'] else 'GEMIST'}")
    fin = report["financial"]
    print(f"\n  {'Rol':24s} {'vraag-index':>11s} {'groei':>9s} {'marge (basis)':>14s}  onzekerheid  bron")
    for r in report["vacancies"]["roles"]:
        if r["n"] == 0:
            continue
        growth = (f"{'+' if r['growth_pct'] > 0 else ''}{T.fmt_nl(r['growth_pct'])}%"
                  if r["growth_pct"] is not None else "onv. data")
        base = next((s for s in fin.get(r["role_id"], {}).get("scenarios", []) if s["scenario"] == "base"), None)
        margin = f"{T.fmt_nl(base['margin_pct'])}%*" if base else "n.v.t."
        print(f"  {r['label']:24s} {T.fmt_nl(r['vraag_index']):>11s} {growth:>9s} {margin:>14s}  "
              f"{r['uncertainty']:11s}  {r['stat_id']}")
    print("  * indicatief/aanname — geen bewijs van commerciële haalbaarheid")
    print("\n  Aanbevelingen (vereisen menselijke goedkeuring):")
    for rec in report["strategy"]["recommendations"]:
        print(f"   {rec.get('id')} [{rec.get('action')}] {rec.get('text', '')}")
        print(f"       claims: {', '.join(map(str, rec.get('claim_refs') or [])) or '-'}")
    for rec in report["strategy"]["rejected"]:
        print(f"   ✗ {rec.get('id')} afgewezen door post-check: {'; '.join(map(str, rec.get('issues') or []))}")
    print(f"  Vertrouwen: {report['strategy']['confidence']} — {report['strategy']['rationale']}")
    m = report["metrics"]
    print(f"\n  Metrics: {m['latency_s_total']}s, {m['tool_calls_total']} tool-calls, {m['tokens_total']} tokens, "
          f"{m['iterations']} iteratie(s), {m['fallbacks']} fallback(s)")
    for w in report["warnings"]:
        print(f"  ⚠️  {w}")
    print("=" * 72)


# =============================================================================
# Part B — linear portal workflow (WorkflowAgentDefinition)
# =============================================================================

def create_workflow_agent(workflow_agent_name: str = "qradar-linear-workflow") -> str:
    """
    Create a LINEAR workflow agent: Research -> Trend -> Validation -> Strategy.
    No parallel branch, no feedback loop and no tool calls (data inline): that is what
    portal workflows support today. The full orchestration is run_qradar() above.
    """
    from azure.ai.projects import AIProjectClient
    from azure.ai.projects.models import WorkflowAgentDefinition
    from azure.identity import DefaultAzureCredential

    client = AIProjectClient(endpoint=PROJECT_CONNECTION_STRING, credential=DefaultAzureCredential(),
                             allow_preview=True)
    steps = [("step_research", A.AGENTS["research"].name), ("step_trend", A.AGENTS["trend"].name),
             ("step_validation", A.AGENTS["validation"].name), ("step_strategy", A.AGENTS["strategy"].name)]
    workflow_yaml = (
        "kind: Workflow\n"
        f"name: {workflow_agent_name}\n"
        "description: Q-Radar linear demo - research, trend, validation, strategy (data inline)\n"
        "trigger:\n"
        "  kind: OnConversationStart\n"
        "  id: trigger_start\n"
        "  actions:\n"
    )
    for step_id, agent_name in steps:
        workflow_yaml += (
            "    - kind: InvokeAzureAgent\n"
            f"      id: {step_id}\n"
            "      agent:\n"
            f"        name: {agent_name}\n"
            "      conversationId: =System.ConversationId\n"
            "      input:\n"
            '        messages: ""\n'
            "      output:\n"
            "        autoSend: true\n"
        )
    workflow_yaml += "    - kind: EndConversation\n      id: step_end\n"

    try:
        result = client.agents.create_version(agent_name=workflow_agent_name,
                                              definition=WorkflowAgentDefinition(workflow=workflow_yaml),
                                              description="Q-Radar lineaire workflow (SDK-created)")
    finally:
        client.close()
    print(f"  Workflow agent: {result.name} (version {result.version})")
    print("  Visible in Foundry portal → Build → Agents (kind: workflow)")
    return result.name


INLINE_CLAIM_KEYS = ("claim_id", "value", "ci95", "significant", "label", "source_ids")   # the ID names the rest


def build_inline_query(report: dict) -> str:
    """All data inline so the workflow steps do not need tool calls. Claims: the validated key claims per dataset
    and metric (same selection as the Strategy payload) in their most compact form, to keep the prompt small."""
    vac, tnd = report["vacancies"], report["tenders"]
    claims = strategy_claims([c for c in report.get("claims") or [] if c.get("validated")], INLINE_CLAIM_KEYS)
    data = {
        "data_mode": report["data_mode"],
        "vacatures": [{k: r[k] for k in ("role_id", "n_eff", "vraag_index", "growth_pct", "growth_ci95", "uncertainty")}
                      for r in vac["roles"] if r["n"]],
        "inhuuropdrachten": [{k: r[k] for k in ("role_id", "n_eff", "growth_pct", "uncertainty")}
                             for r in tnd["roles"] if r["n"]],
        "claims": claims,
        "rules": report["assumptions"]["rules"],
        "bias_notes": vac["bias_notes"],
    }
    return ("Alle data van deze run staat hieronder — roep GEEN tools aan en werk uitsluitend met deze data.\n"
            "Market Research Agent: vat de dekking samen. Trend Analysis Agent: interpreteer met claim_refs. "
            "Validation Agent: beoordeel de onderbouwing. Strategy Agent: geef advies met claim_refs en source_ids.\n"
            "Claim-ID's: C-VAC-<rol>-count|index|growth = vacatures, C-TND-<rol>-growth = inhuuropdrachten, "
            "C-FIN-<rol>-margin_pct-base = indicatieve marge in het basisscenario.\n\n"
            "PAYLOAD (JSON):\n" + json.dumps(data, ensure_ascii=False))


WORKFLOW_POLL_INTERVAL_S = 8
WORKFLOW_TERMINAL_STATUSES = ("completed", "failed", "cancelled", "incomplete")
WORKFLOW_MIGRATION_URL = "https://learn.microsoft.com/azure/foundry/agents/concepts/workflow#migration-guide"


def workflow_poll_window_s() -> float:
    """How long run_portal_workflow polls the background run: QRADAR_WORKFLOW_POLL_S, default 240 seconds."""
    try:
        return max(0.0, float(os.getenv("QRADAR_WORKFLOW_POLL_S") or 240))
    except ValueError:
        return 240.0


def run_portal_workflow(workflow_name: str, report: dict) -> str:
    """Invoke the workflow agent with background=True and poll until a terminal status or the end of the window."""
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential

    client = AIProjectClient(endpoint=PROJECT_CONNECTION_STRING, credential=DefaultAzureCredential(),
                             allow_preview=True)
    try:
        openai_client = client.get_openai_client()
        print(f"\n=== Portal Workflow: {workflow_name} ===")
        print("  Steps: research → trend → validation → strategy (lineair, data inline, geen tools)")
        conversation = openai_client.conversations.create()
        window = workflow_poll_window_s()
        latest = None   # last known state of the background run; None = no run was started
        try:
            latest = resp = openai_client.responses.create(
                conversation=conversation.id,
                extra_body={"agent_reference": {"name": workflow_name, "type": "agent_reference"}},
                input=build_inline_query(report), background=True)
            print(f"  Response ID : {resp.id}  status={resp.status}")
            for attempt in range(max(1, math.ceil(window / WORKFLOW_POLL_INTERVAL_S))):
                if latest.status in WORKFLOW_TERMINAL_STATUSES:
                    break
                time.sleep(WORKFLOW_POLL_INTERVAL_S)
                latest = openai_client.responses.retrieve(resp.id)
                tokens = getattr(getattr(latest, "usage", None), "total_tokens", 0)
                print(f"  [{attempt + 1}] status={latest.status}  tokens={tokens}")
        finally:
            # A background run still uses its conversation: delete it only once the run stopped (or never started)
            stopped = latest is None or latest.status in WORKFLOW_TERMINAL_STATUSES
            if stopped:
                try:
                    openai_client.conversations.delete(conversation_id=conversation.id)
                except Exception:
                    pass
        error = getattr(latest, "error", None)
        if error:
            print(f"  Fout        : {getattr(error, 'code', None) or '-'} — {getattr(error, 'message', None) or error}")
        details = getattr(latest, "incomplete_details", None)
        if details:
            print(f"  Onvolledig  : {getattr(details, 'reason', None) or details}")
        if not stopped:
            print(f"  Workflow na ~{window:.0f}s nog niet klaar (status={latest.status}); de run loopt mogelijk nog. "
                  f"Conversation {conversation.id} is daarom niet verwijderd. Bekijk de run in de portal of verhoog "
                  "QRADAR_WORKFLOW_POLL_S.")
        output_text = (getattr(latest, "output_text", None) or "") if stopped else ""
        print("\nWorkflow output:\n" + (output_text[:3000] or "  (geen tekstuitvoer via de API; bekijk de run in de portal)"))
        return output_text
    finally:
        client.close()


def print_part_b_failure(exc: Exception):
    """Part B is optional: explain the likely cause (portal workflows retired) and keep the Part A result."""
    print(f"\n⚠️  Part B (portal-workflow) is mislukt: {type(exc).__name__}: {str(exc)[:500]}")
    print("    Waarschijnlijke oorzaak: volgens de SDK (docstring van WorkflowAgentDefinition) zijn portal-workflows "
          "sinds 1 december 2026 uitgefaseerd in Microsoft Foundry.")
    print("    Part A hierboven is de volledige Q-Radar: het rapport is opgeslagen en blijft bruikbaar.")
    print(f"    Migratiepad: Microsoft Agent Framework — {WORKFLOW_MIGRATION_URL}")


# =============================================================================
# Main
# =============================================================================

def main():
    T.ensure_utf8_console()
    parser = argparse.ArgumentParser(description="Q-Radar challenge 4: orchestration + portal workflow")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--inject-error", action="store_true", help="demo: Validation must catch a faulty claim")
    parser.add_argument("--question", default=None, help="optional question for the Strategy Agent")
    parser.add_argument("--skip-workflow", action="store_true")
    parser.add_argument("--redeploy", action="store_true")
    args = parser.parse_args()

    runner = A.AgentRunner("offline" if args.offline else None)
    try:
        try:
            ensure_agents_deployed(runner, redeploy=args.redeploy)
        except Exception as exc:   # first Foundry call: login, endpoint, role or network problems
            print("\n❌ " + A.explain_foundry_error(exc))
            sys.exit(1)

        print("\n=== Step 2: Q-Radar orchestration (Python) ===")
        report = run_qradar(runner=runner, inject_error=args.inject_error, question=args.question,
                            on_event=print_event)
        print_report(report)
        print(f"  Rapport opgeslagen: {RUNS_DIR / (report['run_id'] + '.json')}")

        if runner.backend == "foundry" and not args.skip_workflow:
            print("\n" + "=" * 72 + "\nPART B — LINEAR PORTAL WORKFLOW\n" + "=" * 72)
            try:
                name = create_workflow_agent(WORKFLOW_AGENT_NAME)
                run_portal_workflow(name, report)
            except Exception as exc:   # Part B is optional; Part A above is the complete Q-Radar
                print_part_b_failure(exc)
        elif args.skip_workflow:
            print("\nPart B (portal workflow) overgeslagen (--skip-workflow).")
        else:
            print("\nPart B (portal workflow) overgeslagen: vereist Foundry (PROJECT_CONNECTION_STRING).")
    finally:
        runner.close()


if __name__ == "__main__":
    main()
