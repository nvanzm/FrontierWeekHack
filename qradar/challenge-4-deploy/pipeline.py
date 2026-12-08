"""
The Q-Radar run: Orchestrator -> Market Research -> (Trend Analysis || Financial) -> Validation (layer 1 code +
layer 2 LLM) -> not reliable? back to the Orchestrator (max 2 extra iterations) -> Strategy (+ a deterministic
post-check on every recommendation) -> one consolidated report (JSON).

QRadarRun is the run as a sequence of steps. run_qradar() drives them in a loop; the Agent Framework workflow
(qradar-workflow/) calls the same steps from its executors, so the logic exists once.
"""

import concurrent.futures
import contextvars
import copy
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "challenge-1-build"))

import agents as A
import qradar_core as T
from agent_output import NO_ADVICE_TEXT, normalize_output, normalize_statements
from qradar_core.telemetry import current_trace_id, set_attrs, span

RUNS_DIR = Path(__file__).resolve().parent / "runs"
EXTRA_RESEARCH_BUDGET = int(os.getenv("QRADAR_EXTRA_RESEARCH_BUDGET", "24"))  # searches per feedback iteration


def _as_object(data) -> dict:
    """What a runner returned, as an object: anything else becomes {} (normalize_output then fills the defaults)."""
    return data if isinstance(data, dict) else {}


def sanitize_decision(decision: dict | None, options: list[dict], budget: int) -> dict:
    """
    The orchestrator LLM may only choose from the research options; code enforces the budget.
    Research only happens through extra_research queries, so a "research" rerun step is dropped.
    """
    decision = normalize_output("orchestrator", _as_object(decision))
    allowed = {(o["dataset"], o["role_id"]): o for o in options}
    extra, seen = [], set()
    for item in decision["extra_research"]:
        key = (item["dataset"], item["role_id"])
        if key in allowed and key not in seen and len(extra) < budget:
            seen.add(key)
            extra.append({"dataset": key[0], "role_id": key[1], "page": allowed[key]["next_page"]})
    steps = [
        s
        for s in decision["next_steps"]
        if (s["agent"] in ("trend", "financial") and s["action"] in ("rerun", "extra_research"))
        or (s["agent"] == "research" and s["action"] == "extra_research")
    ]
    return {"next_steps": steps, "extra_research": extra}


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


def dataset_of(call: dict) -> str | None:
    """Dataset of a logged tool call; None when the (LLM-supplied) argument is invalid, e.g. a list."""
    try:
        return T.parse_dataset((call.get("args") or {}).get("dataset", "vacancies"))
    except (ValueError, AttributeError, TypeError):
        return None


def ensure_final_stats(ctx: T.RunContext):
    """Make sure the statistics reflect all classifications of this iteration (authoritative computation)."""
    calls = [c for c in ctx.tool_calls if c["iteration"] == ctx.iteration]
    for kind in T.DATASETS:
        compute_idx = [i for i, c in enumerate(calls) if c["tool"] == "compute_demand_stats" and dataset_of(c) == kind]
        submit_idx = [i for i, c in enumerate(calls) if c["tool"] == "submit_classifications" and dataset_of(c) == kind]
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
    target["text"] = target["text"].replace(T.fmt_num(original), T.fmt_num(target["value"]), 1)
    second = next(c for c in claims if c["dataset"] == "vacancies" and c["metric"] == "demand_index"
                  and c["subject"] != target["subject"])
    second["source_ids"] = []
    return {"description": "Deliberately injected error: one inflated number and one claim without a source ID.",
            "value_claim": target["claim_id"], "original_value": original, "injected_value": target["value"],
            "source_claim": second["claim_id"]}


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
        return metric in ("n_eff", "demand_index", "growth_pct")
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
            _ = self.runner.openai  # create the client once, before the parallel branch uses it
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
        self.ctx.emit("orchestrator", "start", "Market research started: all roles, page 1 per source.")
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
                                  intro="Collect vacancies and contract-staff tenders for the search queries in the payload.")
            self.results["research"].append(res)
            self.record["guard_executed"] = A.run_research_guard(ctx, self.queries)
            research_data = normalize_output("research", _as_object(res.data))
            self.record["coverage_notes"] = research_data["coverage_notes"] or A.coverage_notes(ctx)
        self.roles = focus_roles(ctx) if ("financial" in self.rerun or not self.roles) else self.roles
        return {"queries": len(self.queries), "records": {k: len(ctx.store[k]) for k in T.DATASETS},
                "guard_executed": self.record.get("guard_executed", []), "roles": list(self.roles)}

    # --- Trend Analysis || Financial ----------------------------------------------------------------
    def run_trend(self):
        if "trend" not in self.rerun:
            return None
        res = self.runner.run(A.AGENTS["trend"], {"datasets": list(T.DATASETS)}, self.ctx,
                              "Run the trend analysis (MODE A).")
        self.results["trend"].append(res)
        self.trend_data = normalize_output("trend", _as_object(res.data))
        return res

    def run_financial(self):
        if "financial" not in self.rerun or not self.roles:
            return None
        res = self.runner.run(A.AGENTS["financial"], {"role_ids": self.roles}, self.ctx,
                              "Calculate indicative margins for all roles in the payload.")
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
        self.statements = normalize_statements(copy.deepcopy(self.trend_data.get("interpretation")))
        if self.inject_error and ctx.iteration == 0:
            self.injected = inject_demo_error(self.claims)
            ctx.emit("orchestrator", "info", "Demo: deliberately injected an error into the trend claims.")
        return {"claims": len(self.claims), "statements": len(self.statements), "roles": list(self.roles),
                "injected_error": self.injected}

    # --- Validation: layer 1 (code) + layer 2 (LLM) ---------------------------------------------------
    def validate(self) -> dict:
        ctx = self.ctx
        ctx.emit("validation", "start", "Layer 1: deterministic checks")
        layer1 = T.validate_layer1(ctx, self.claims, self.statements)
        self.errors = [i for i in layer1["issues"] if i["severity"] == "error"]
        ctx.emit("validation", "info", f"Layer 1: {'passed' if layer1['pass'] else 'NOT passed'} — "
                                       f"{len(self.errors)} errors, {len(layer1['needs_more_research'])} "
                                       "roles can be researched further.")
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
                                  intro="Assess whether the findings are sufficiently substantiated (layer 2).")
        self.results["validation"].append(val_res)
        llm_val = normalize_output("validation", _as_object(val_res.data))
        passed = bool(layer1["pass"] and llm_val["pass"])
        actionable = bool(self.errors or layer1["needs_more_research"])
        self.record.update(layer1=layer1, llm_validation=llm_val, passed=passed)
        self.iterations.append(self.record)
        self.final = {"claims": self.claims, "statements": self.statements, "layer1": layer1,
                      "llm_validation": llm_val, "passed": passed}
        stop = passed or not actionable
        if not stop and ctx.iteration == self.max_iterations:
            ctx.emit("orchestrator", "info", f"Maximum of {self.max_iterations} feedback iterations reached; "
                                             "continuing with validated claims.")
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
        }, ctx, intro="Decide whether additional research is needed, and on what.")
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
            ctx.emit("orchestrator", "info", "No useful additional research possible; moving on to Strategy.")
            return {"continue": False, "queries": 0, "rerun": [], "decision": decision}
        ctx.emit("orchestrator", "info", f"Iteration {ctx.iteration + 1}: {len(self.queries)} extra search queries, "
                                         f"re-run: {', '.join(sorted(self.rerun)) or '-'}")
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
            "validation_status": "validated" if final["passed"] else "not fully validated",
            "llm_judgement": final["llm_validation"]["judgement"],
        }
        self.payload_chars = {"strategy": len(json.dumps(strategy_payload, ensure_ascii=False, default=str))}
        advice, advice_check, rejected = {}, {"pass": False, "issues": []}, []
        for attempt in range(2):
            intro = "Draft the advice." if attempt == 0 else \
                "Your previous advice failed the check. Correct it based on previous_issues."
            res = self.runner.run(A.AGENTS["strategy"], strategy_payload, ctx, intro=intro)
            self.results["strategy"].append(res)
            advice = normalize_output("strategy", _as_object(res.data))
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
        confidence = str(advice.get("confidence", "low")).strip().lower()
        if not final["passed"] and confidence == "high":
            confidence = "medium"
        if not recommendations:
            # Nothing survived the post-check (or the model returned nothing): say so explicitly instead of
            # showing an empty advice next to a confident rationale.
            recommendations = [{"id": "R1", "action": "no_advice", "role_id": None, "to_role_id": None,
                                "text": NO_ADVICE_TEXT, "claim_refs": [], "source_ids": []}]
            confidence = "low"
            rationale_ok = False
            ctx.warnings.append("No advice passed the post-check; showing the default 'no advice'.")
        ctx.emit("strategy", "info", f"Post-check advice: {len(recommendations)} valid, {len(rejected)} rejected.")
        emit_claim_spans(self.valid_claims, self.valid_ids, recommendations)
        self.advice, self.advice_check, self.rejected = advice, advice_check, rejected
        self.recommendations, self.rationale_ok, self.confidence = recommendations, rationale_ok, confidence
        self.advised = True
        return {"recommendations": len(recommendations), "rejected": len(rejected), "confidence": confidence,
                "post_check_passed": bool(advice_check.get("pass"))}

    # --- consolidated report ------------------------------------------------------------------------
    def report(self, trace_id: str | None = None, save: bool = True) -> dict:
        if not self.advised:
            raise RuntimeError("advise() must run before report()")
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
            "backend": self.runner.backend, "model": A.MODEL_DEPLOYMENT_NAME if self.runner.backend == "foundry" else None,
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
                         "(rationale rejected by the post-check: contained numbers without a source)",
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
        ctx.emit("orchestrator", "done", f"Run {ctx.run_id} finished in {elapsed}s")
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
