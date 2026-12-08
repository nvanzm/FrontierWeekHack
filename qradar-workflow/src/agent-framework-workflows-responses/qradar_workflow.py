# Copyright (c) Microsoft. All rights reserved.
"""
Q-Radar as a Microsoft Agent Framework workflow, for the DevUI graph view.

The graph (one node per Q-Radar step):

    orchestrator_start -> market_research -> trend_analysis -> financial -> validation
         validation --(not reliable)--> orchestrator_decide --(more research)--> market_research   (loop, max 2x)
         validation --(reliable)------> strategy
         orchestrator_decide --(nothing more to do)--> strategy

Three of these nodes run deterministically (KIND == "code"): orchestrator_start, market_research and financial.
Collection and margin estimation were measured to contribute nothing a model had to decide, so they call their
tools directly. The graph keeps the nodes, marked, because where the model is and is not used is the point.

The nodes do NOT re-implement Q-Radar. They call the steps of `QRadarRun` (qradar/challenge-4-deploy/deploy.py),
the same class that `run_qradar()` uses, so the logic, the validation and the unit tests are shared.

Backend: offline by default (deterministic stand-ins for the LLM decisions, no Azure, no cost). Set
QRADAR_BACKEND=foundry to run the real Foundry agents (creates qradar-* agents in your project).
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agent_framework import Executor, WorkflowBuilder, WorkflowContext, handler
from dotenv import load_dotenv
from typing_extensions import Never

HERE = Path(__file__).resolve().parent
load_dotenv(HERE / ".env")


def _find_qradar_dir() -> Path:
    """The Q-Radar core lives in <repo>/qradar; find it from this file or from QRADAR_DIR."""
    override = os.getenv("QRADAR_DIR")
    if override:
        return Path(override).resolve()
    for parent in HERE.parents:
        if (parent / "qradar" / "challenge-1-build" / "qradar_core" / "__init__.py").exists():
            return parent / "qradar"
    raise RuntimeError("Q-Radar not found: set QRADAR_DIR to the repo's 'qradar' folder.")


QRADAR_DIR = _find_qradar_dir()
for sub in ("challenge-1-build", "challenge-4-deploy"):
    sys.path.insert(0, str(QRADAR_DIR / sub))

BACKEND = os.getenv("QRADAR_BACKEND", "offline").strip().lower()
if BACKEND == "foundry":
    # The Agent Framework template calls these FOUNDRY_PROJECT_ENDPOINT / AZURE_AI_MODEL_DEPLOYMENT_NAME; the
    # Q-Radar core reads PROJECT_CONNECTION_STRING / MODEL_DEPLOYMENT_NAME. Map them BEFORE importing the core.
    os.environ.setdefault("PROJECT_CONNECTION_STRING", os.environ["FOUNDRY_PROJECT_ENDPOINT"])
    os.environ.setdefault("MODEL_DEPLOYMENT_NAME", os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"])

import agents as A  # noqa: E402  (Q-Radar core)
import pipeline as P  # noqa: E402
import qradar_core as T  # noqa: E402

_runner: A.AgentRunner | None = None
_agents_checked = False
LAST_REPORT: dict | None = None   # the consolidated report of the latest finished run (read by the custom dashboard)
RUNS: dict[str, P.QRadarRun] = {}   # run_id -> run; messages carry only the id, so they stay serialisable


def get_runner() -> A.AgentRunner:
    global _runner
    if _runner is None:
        _runner = A.AgentRunner(BACKEND)
    return _runner


def ensure_foundry_agents():
    """Create/refresh the qradar-* agents once per process (Foundry backend only)."""
    global _agents_checked
    runner = get_runner()
    if runner.backend == "foundry" and not _agents_checked:
        runner.ensure_agents(list(A.AGENTS.values()))
    _agents_checked = True


# =============================================================================
# Messages between the nodes
# =============================================================================

@dataclass
class Handoff:
    """What one node tells the next. Only small, JSON-friendly facts: the data itself stays in the QRadarRun."""

    run_id: str
    stage: str                       # the node that sent this message
    summary: dict[str, Any] = field(default_factory=dict)
    route: str = ""                  # used by the conditional edges: "loop" | "research" | "advise" | ""


def _requested_options(text: str) -> dict[str, Any]:
    """Parse the chat message. '--inject-error' (or 'demo-error') builds a deliberate error into the run;
    'question: ...' passes a question to the Strategy Agent."""
    lowered = text.lower()
    options: dict[str, Any] = {"inject_error": "--inject-error" in lowered or "demo-error" in lowered
                               or "inject" in lowered, "question": None}
    marker = "question:"
    if marker in lowered:
        options["question"] = text[lowered.index(marker) + len(marker):].strip() or None
    return options


# =============================================================================
# Nodes
# =============================================================================

class Step(Executor):
    """
    One Q-Radar step as a workflow node. KIND says whether the step asks a model anything ("llm") or runs as
    deterministic Python ("code"); the dashboard reads it to draw the two kinds of node differently.
    """

    KIND = "llm"


def node_kinds() -> dict[str, str]:
    """{executor id: "llm" | "code"} for every node in the workflow, for the dashboard graph."""
    return {node.id: type(node).KIND for node in _nodes()}


class OrchestratorStart(Step):
    """Orchestrator (part 1): read the request, create the run and the first research queries (deterministic)."""

    KIND = "code"

    def __init__(self):
        super().__init__(id="orchestrator_start")

    @handler
    async def start(self, message: str, ctx: WorkflowContext[Handoff]) -> None:
        options = _requested_options(message)
        await asyncio.to_thread(ensure_foundry_agents)
        run = P.QRadarRun(runner=get_runner(), inject_error=options["inject_error"], question=options["question"])
        RUNS[run.ctx.run_id] = run
        run.begin()
        await ctx.send_message(Handoff(run.ctx.run_id, self.id, {
            "backend": run.runner.backend, "data_mode": run.ctx.data_mode, "inject_error": options["inject_error"],
            "question": options["question"], "queries": len(run.queries),
            "note": "Orchestrator: main flow in code; the LLM only decides on additional research."}))


class MarketResearch(Step):
    """
    Market research: collect, de-duplicate and sanitise vacancies and contract-staff tenders.

    Runs deterministically (MarketCollector). The Market Research Agent that used to drive these three tools
    never deviated from the query list the orchestrator computes, so the model was dropped from this step; its
    specification is still deployed and still demonstrated in challenge 1.
    """

    KIND = "code"

    def __init__(self):
        super().__init__(id="market_research")

    @handler
    async def research(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = RUNS[message.run_id]
        iteration = run.start_iteration()
        summary = await asyncio.to_thread(run.research)
        await ctx.send_message(Handoff(message.run_id, self.id, {"iteration": iteration, **summary}))


class TrendAnalysis(Step):
    """Trend Analysis Agent: classify and compute demand and growth (pandas) per role and skill."""

    def __init__(self):
        super().__init__(id="trend_analysis")

    @handler
    async def analyse(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = RUNS[message.run_id]
        result = await asyncio.to_thread(run.run_trend)
        await ctx.send_message(Handoff(message.run_id, self.id, {
            "ran": result is not None, "backend": getattr(result, "backend", "skipped"),
            "tool_calls": len(getattr(result, "tool_call_ids", []) or []),
            "statements": len((run.trend_data or {}).get("interpretation") or [])}))


class Financial(Step):
    """
    Indicative margin scenarios from assumptions.json (label: indicative/assumption).

    Runs deterministically: every margin comes from the estimate_margin tool, which is also where the Financial
    Agent read its numbers. All of those calls together took 41 ms in the measured run.
    """

    KIND = "code"

    def __init__(self):
        super().__init__(id="financial")

    @handler
    async def estimate(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = RUNS[message.run_id]
        estimated = await asyncio.to_thread(run.run_financial)
        await ctx.send_message(Handoff(message.run_id, self.id, {
            "ran": estimated is not None, "backend": "code", "roles": list(run.roles),
            "margins_estimated": len(estimated or [])}))


class Validation(Step):
    """Validation Agent: layer 1 (code recomputes every claim) + layer 2 (LLM judgement)."""

    def __init__(self):
        super().__init__(id="validation")

    @handler
    async def validate(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = RUNS[message.run_id]
        collected = await asyncio.to_thread(run.collect)
        verdict = await asyncio.to_thread(run.validate)
        summary = {**{k: v for k, v in collected.items() if k != "injected_error"},
                   "demo_error_injected": bool(collected.get("injected_error")), **verdict}
        await ctx.send_message(Handoff(message.run_id, self.id, summary,
                                       route="advise" if verdict["stop"] else "loop"))


class OrchestratorDecide(Step):
    """Orchestrator (part 2): the one LLM decision - is more research needed, and on what? Code enforces the limits."""

    def __init__(self):
        super().__init__(id="orchestrator_decide")

    @handler
    async def decide(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = RUNS[message.run_id]
        decision = await asyncio.to_thread(run.decide)
        await ctx.send_message(Handoff(
            message.run_id, self.id,
            {"extra_queries": decision["queries"], "rerun": decision["rerun"],
             "next_steps": decision["decision"]["next_steps"]},
            route="research" if decision["continue"] else "advise"))


class Strategy(Step):
    """Strategy Agent + deterministic post-check; yields the final report as the workflow output."""

    def __init__(self):
        super().__init__(id="strategy")

    @handler
    async def advise(self, message: Handoff, ctx: WorkflowContext[Never, str]) -> None:
        run = RUNS.pop(message.run_id)
        await asyncio.to_thread(run.advise)
        report = await asyncio.to_thread(run.report, None, True)
        global LAST_REPORT
        LAST_REPORT = report
        await ctx.yield_output(format_report(report))


# =============================================================================
# Final output
# =============================================================================

_ACTION = {"hire": ("🟢", "HIRE"), "upskill": ("🔵", "UPSKILL"), "monitor": ("🟡", "MONITOR")}
_LEVEL = {"low": "🟢 low", "medium": "🟠 medium", "high": "🔴 high"}
_CONFIDENCE = {"low": "🔴 low", "medium": "🟠 medium", "high": "🟢 high"}
_RULE = "─" * 78


def _bar(value: float, width: int = 14) -> str:
    filled = max(0, min(width, round(value / 100 * width)))
    return "█" * filled + "░" * (width - filled)


def _wrap(text: str, indent: str, width: int = 78) -> list[str]:
    return textwrap.wrap(text, width=width, initial_indent=indent, subsequent_indent=indent) or [indent]


def format_report(report: dict) -> str:
    """The final answer shown in DevUI. DevUI shows it as plain monospace text (no markdown), so this uses aligned
    columns, rules and emoji instead of markdown. Full JSON: challenge-4-deploy/runs."""
    m, strat = report["metrics"], report["strategy"]
    roles = [r for r in report["vacancies"]["roles"] if r["n"] > 0]
    labels = {r["role_id"]: r["label"] for r in roles}

    def humanize(text: str) -> str:  # raw role ids from the LLM ("ai_engineer", "Security_engineer") -> labels
        for rid, label in labels.items():
            text = re.sub(re.escape(rid), label, text, flags=re.IGNORECASE)
        return text

    last = report["iterations"][-1] if report["iterations"] else None
    ok = bool(last and last["layer1"]["pass"] and last["llm_validation"].get("pass"))
    out = ["📡 Q-RADAR MARKET REPORT" + ("  (synthetic mock data)" if report["synthetic_data"] else ""), _RULE,
           f"Confidence : {_CONFIDENCE.get(strat['confidence'], strat['confidence'])}",
           f"Validation : {'✅ passed' if ok else '⚠️  not fully passed'}",
           f"Run        : {m['iterations']} iterations · {m['tool_calls_total']} tool calls · {m['latency_s_total']} s "
           f"· backend {report['backend']} · data {report['data_mode']}", ""]
    out += _wrap(humanize(strat["rationale"]), "  ") + [""]

    out += ["✅ RECOMMENDATIONS (a human approves)", _RULE]
    recs = strat["recommendations"]
    for action, (icon, title) in _ACTION.items():
        group = [r for r in recs if r.get("action") == action]
        if not group:
            continue
        out += ["", f"{icon} {title}"]
        for rec in group:
            out += _wrap(f"{rec.get('id')}  {humanize(rec.get('text', ''))}", "  ")
            out.append("      sources: " + (", ".join(map(str, rec.get("claim_refs") or [])) or "-"))
    for rec in recs:
        if rec.get("action") not in _ACTION:
            out += _wrap(f"{rec.get('id')} [{rec.get('action')}]  {humanize(rec.get('text', ''))}", "  ")
    for rec in strat["rejected"]:
        out.append(f"  ❌ {rec.get('id')} rejected by the post-check: {'; '.join(map(str, rec.get('issues') or []))}")

    fin = report["financial"]
    w = max([len(r["label"]) for r in roles] + [4])
    out += ["", "📊 DEMAND PER ROLE (vacancies)", _RULE,
            f"{'Role':<{w}}  {'Index':>5}  {'':<14}  {'Growth':>17}  {'Margin':>6}  Uncertainty"]
    for r in roles:
        base = T.base_scenario(fin.get(r["role_id"]))
        margin = f"{T.fmt_num(base['margin_pct'])}%" if base else "n/a"
        gp = r["growth_pct"]
        growth = "➖ " + T.fmt_growth(gp, "insufficient data") if gp is None else \
            ("📈 " if gp > 0 else "📉 ") + T.fmt_growth(gp)
        out.append(f"{r['label']:<{w}}  {T.fmt_num(r['demand_index']):>5}  {_bar(r['demand_index'])}  "
                   f"{growth:>17}  {margin:>6}  {_LEVEL.get(r['uncertainty'], r['uncertainty'])}")

    out += ["", "🔁 VALIDATION PER ITERATION", _RULE]
    for it in report["iterations"]:
        l1 = it["layer1"]
        out.append(f"  Iteration {it['iteration']}:  layer 1 {'✅' if l1['pass'] else '❌'} ({l1['n_errors']} errors, "
                   f"{len(l1['needs_more_research'])} roles need more research)   "
                   f"layer 2 {'✅' if it['llm_validation'].get('pass') else '❌'}")
    if report.get("demo_injected_error"):
        d = report["demo_injected_error"]
        out.append(f"  Demo error: inflated value {'✅ caught' if d['value_error_caught'] else '❌ missed'}, "
                   f"missing source {'✅ caught' if d['source_error_caught'] else '❌ missed'}")
    for warning in report["warnings"]:
        out += _wrap(f"⚠️  {warning}", "  ")
    out += ["", _RULE, f"Run {report['run_id']}",
            "Amounts are indicative (assumption), not proof of commercial viability."]
    return "\n".join(out)


# =============================================================================
# The workflow
# =============================================================================

def _nodes() -> list[Step]:
    """One node per Q-Radar step, in the order of the chain."""
    return [OrchestratorStart(), MarketResearch(), TrendAnalysis(), Financial(), Validation(),
            OrchestratorDecide(), Strategy()]


def build_workflow():
    start, research, trend, financial, validation, decide, strategy = _nodes()

    return (
        WorkflowBuilder(
            name="Q-Radar",
            description="Market radar for the Dutch IT market: 3 LLM agents (trend analysis, validation, "
                        "strategy) plus an orchestrator that decides on extra research; collection and margins "
                        "run as deterministic code. Feedback loop (max. 2x) and post-check. Type: Start market "
                        "research (optional: --inject-error, or 'question: ...').",
            start_executor=start,
            output_executors=[strategy],
        )
        .add_edge(start, research)
        .add_edge(research, trend)
        .add_edge(trend, financial)
        .add_edge(financial, validation)
        .add_edge(validation, decide, condition=lambda m: isinstance(m, Handoff) and m.route == "loop")
        .add_edge(validation, strategy, condition=lambda m: isinstance(m, Handoff) and m.route == "advise")
        .add_edge(decide, research, condition=lambda m: isinstance(m, Handoff) and m.route == "research")
        .add_edge(decide, strategy, condition=lambda m: isinstance(m, Handoff) and m.route == "advise")
        .build()
    )
