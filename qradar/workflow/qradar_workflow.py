# Copyright (c) Microsoft. All rights reserved.
"""
Q-Radar as a Microsoft Agent Framework workflow, for the dashboard graph view.

The graph (one node per Q-Radar step):

    orchestrator_start -> market_research -> trend_analysis -> financial -> validation
         validation --(not reliable)--> orchestrator_decide --(more research)--> market_research   (loop, max 2x)
         validation --(reliable)------> strategy
         orchestrator_decide --(nothing more to do)--> strategy

Three of these nodes run deterministically (KIND == "code"): orchestrator_start, market_research and financial.
Collection and margin estimation were measured to contribute nothing a model had to decide, so they call their
tools directly. The graph keeps the nodes, marked, because where the model is and is not used is the point.

The nodes do NOT re-implement Q-Radar. They call the steps of `QRadarRun` (qradar/backend/qradar_core/pipeline.py),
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


QRADAR_DIR = HERE.parent   # the Q-Radar backend lives next to this folder: <qradar>/backend
sys.path.insert(0, str(QRADAR_DIR / "backend"))

BACKEND = os.getenv("QRADAR_BACKEND", "offline").strip().lower()
if BACKEND == "foundry":
    # The Agent Framework template calls these FOUNDRY_PROJECT_ENDPOINT / AZURE_AI_MODEL_DEPLOYMENT_NAME; the
    # Q-Radar core reads PROJECT_CONNECTION_STRING / MODEL_DEPLOYMENT_NAME. Map them BEFORE importing the core.
    os.environ.setdefault("PROJECT_CONNECTION_STRING", os.environ["FOUNDRY_PROJECT_ENDPOINT"])
    os.environ.setdefault("MODEL_DEPLOYMENT_NAME", os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"])

import qradar_core as T  # noqa: E402  (Q-Radar core)
from qradar_core import agents as A  # noqa: E402
from qradar_core import pipeline as P  # noqa: E402


class WorkflowSession:
    """State shared by the nodes of one process: the agent runner, the runs in flight and the latest report.

    The messages between nodes carry only a run id (they stay serialisable); the nodes look the run up here.
    """

    def __init__(self, backend: str = BACKEND):
        self.backend = backend
        self.runs: dict[str, P.QRadarRun] = {}
        self.last_report: dict | None = None   # the report of the latest finished run (read by the dashboard)
        self._runner: A.AgentRunner | None = None
        self._agents_checked = False

    @property
    def runner(self) -> A.AgentRunner:
        if self._runner is None:
            self._runner = A.AgentRunner(self.backend)
        return self._runner

    def ensure_foundry_agents(self) -> None:
        """Create/refresh the qradar-* agents once per process (Foundry backend only)."""
        if self.runner.backend == "foundry" and not self._agents_checked:
            self.runner.ensure_agents(list(A.AGENTS.values()))
        self._agents_checked = True

    def new_run(self, inject_error: bool, question: str) -> P.QRadarRun:
        run = P.QRadarRun(runner=self.runner, inject_error=inject_error, question=question)
        self.runs[run.ctx.run_id] = run
        return run

    def finish(self, run_id: str, report: dict) -> None:
        self.runs.pop(run_id, None)
        self.last_report = report


SESSION = WorkflowSession()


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


@dataclass(frozen=True)
class ChatRequest:
    """The options in a chat message: 'inject' (e.g. '--inject-error', 'demo-error') builds a deliberate error into
    the run; 'question: ...' passes a question to the Strategy Agent."""

    inject_error: bool = False
    question: str | None = None

    QUESTION_MARKER = "question:"

    @classmethod
    def parse(cls, text: str) -> ChatRequest:
        lowered = text.lower()
        question = None
        if cls.QUESTION_MARKER in lowered:
            question = text[lowered.index(cls.QUESTION_MARKER) + len(cls.QUESTION_MARKER):].strip() or None
        return cls(inject_error="inject" in lowered or "demo-error" in lowered, question=question)


# =============================================================================
# Nodes
# =============================================================================

class Step(Executor):
    """
    One Q-Radar step as a workflow node. KIND says whether the step asks a model anything ("llm") or runs as
    deterministic Python ("code"); the dashboard draws the two kinds of node differently.
    """

    KIND = "llm"


class OrchestratorStart(Step):
    """Orchestrator (part 1): read the request, create the run and the first research queries (deterministic)."""

    KIND = "code"

    def __init__(self, session: WorkflowSession = SESSION):
        super().__init__(id="orchestrator_start")
        self.session = session

    @handler
    async def start(self, message: str, ctx: WorkflowContext[Handoff]) -> None:
        request = ChatRequest.parse(message)
        await asyncio.to_thread(self.session.ensure_foundry_agents)
        run = self.session.new_run(request.inject_error, request.question)
        run.begin()
        await ctx.send_message(Handoff(run.ctx.run_id, self.id, {
            "backend": run.runner.backend, "data_mode": run.ctx.data_mode, "inject_error": request.inject_error,
            "question": request.question, "queries": len(run.queries),
            "note": "Orchestrator: main flow in code; the LLM only decides on additional research."}))


class MarketResearch(Step):
    """
    Market research: collect, de-duplicate and sanitise vacancies and contract-staff tenders.

    Runs deterministically (MarketCollector). The Market Research Agent that used to drive these three tools
    never deviated from the query list the orchestrator computes, so the model was dropped from this step; its
    specification is still deployed and still demonstrated by `python -m qradar_core.agents`.
    """

    KIND = "code"

    def __init__(self, session: WorkflowSession = SESSION):
        super().__init__(id="market_research")
        self.session = session

    @handler
    async def research(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = self.session.runs[message.run_id]
        iteration = run.start_iteration()
        summary = await asyncio.to_thread(run.research)
        await ctx.send_message(Handoff(message.run_id, self.id, {"iteration": iteration, **summary}))


class TrendAnalysis(Step):
    """Trend Analysis Agent: classify and compute demand and growth (pandas) per role and skill."""

    def __init__(self, session: WorkflowSession = SESSION):
        super().__init__(id="trend_analysis")
        self.session = session

    @handler
    async def analyse(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = self.session.runs[message.run_id]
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

    def __init__(self, session: WorkflowSession = SESSION):
        super().__init__(id="financial")
        self.session = session

    @handler
    async def estimate(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = self.session.runs[message.run_id]
        estimated = await asyncio.to_thread(run.run_financial)
        await ctx.send_message(Handoff(message.run_id, self.id, {
            "ran": estimated is not None, "backend": "code", "roles": list(run.roles),
            "margins_estimated": len(estimated or [])}))


class Validation(Step):
    """Validation Agent: layer 1 (code recomputes every claim) + layer 2 (LLM judgement)."""

    def __init__(self, session: WorkflowSession = SESSION):
        super().__init__(id="validation")
        self.session = session

    @handler
    async def validate(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = self.session.runs[message.run_id]
        collected = await asyncio.to_thread(run.collect)
        verdict = await asyncio.to_thread(run.validate)
        summary = {**{k: v for k, v in collected.items() if k != "injected_error"},
                   "demo_error_injected": bool(collected.get("injected_error")), **verdict}
        await ctx.send_message(Handoff(message.run_id, self.id, summary,
                                       route="advise" if verdict["stop"] else "loop"))


class OrchestratorDecide(Step):
    """Orchestrator (part 2): the one LLM decision - is more research needed, and on what? Code enforces the limits."""

    def __init__(self, session: WorkflowSession = SESSION):
        super().__init__(id="orchestrator_decide")
        self.session = session

    @handler
    async def decide(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = self.session.runs[message.run_id]
        decision = await asyncio.to_thread(run.decide)
        await ctx.send_message(Handoff(
            message.run_id, self.id,
            {"extra_queries": decision["queries"], "rerun": decision["rerun"],
             "next_steps": decision["decision"]["next_steps"]},
            route="research" if decision["continue"] else "advise"))


class Strategy(Step):
    """Strategy Agent + deterministic post-check; yields the final report as the workflow output."""

    def __init__(self, session: WorkflowSession = SESSION):
        super().__init__(id="strategy")
        self.session = session

    @handler
    async def advise(self, message: Handoff, ctx: WorkflowContext[Never, str]) -> None:
        run = self.session.runs[message.run_id]
        await asyncio.to_thread(run.advise)
        report = await asyncio.to_thread(run.report, None, True)
        self.session.finish(message.run_id, report)
        await ctx.yield_output(ReportFormatter().format(report))


# =============================================================================
# Final output
# =============================================================================

class RoleNames:
    """Turns raw role ids that an LLM may have written ("ai_engineer") into the labels shown to people."""

    def __init__(self, labels: dict[str, str]):
        self._labels = labels

    def label(self, role_id: str | None) -> str | None:
        return self._labels.get(role_id) if role_id else None

    def humanize(self, text: str | None) -> str:
        text = text or ""
        for role_id, label in self._labels.items():
            text = re.sub(re.escape(role_id), label, text, flags=re.IGNORECASE)
        return text


class ReportFormatter:
    """The final answer as plain monospace text (no markdown): aligned columns, rules and emoji.

    The full JSON of a run is saved under qradar/backend/runs.
    """

    ACTIONS = {"hire": ("🟢", "HIRE"), "upskill": ("🔵", "UPSKILL"), "monitor": ("🟡", "MONITOR")}
    LEVELS = {"low": "🟢 low", "medium": "🟠 medium", "high": "🔴 high"}
    CONFIDENCE = {"low": "🔴 low", "medium": "🟠 medium", "high": "🟢 high"}
    WIDTH = 78
    BAR_WIDTH = 14

    def __init__(self):
        self._rule = "─" * self.WIDTH

    def format(self, report: dict) -> str:
        roles = [r for r in report["vacancies"]["roles"] if r["n"] > 0]
        names = RoleNames({r["role_id"]: r["label"] for r in roles})
        lines = [*self._header(report, names), *self._recommendations(report["strategy"], names),
                 *self._demand(roles, report["financial"]), *self._validation(report), *self._footer(report, names)]
        return "\n".join(lines)

    def _bar(self, value: float) -> str:
        filled = max(0, min(self.BAR_WIDTH, round(value / 100 * self.BAR_WIDTH)))
        return "█" * filled + "░" * (self.BAR_WIDTH - filled)

    def _wrap(self, text: str, indent: str = "  ") -> list[str]:
        return textwrap.wrap(text, width=self.WIDTH, initial_indent=indent, subsequent_indent=indent) or [indent]

    def _header(self, report: dict, names: RoleNames) -> list[str]:
        metrics, strategy = report["metrics"], report["strategy"]
        last = report["iterations"][-1] if report["iterations"] else None
        passed = bool(last and last["layer1"]["pass"] and last["llm_validation"].get("pass"))
        return ["Q-RADAR MARKET REPORT" + ("  (synthetic mock data)" if report["synthetic_data"] else ""), self._rule,
                f"Confidence : {self.CONFIDENCE.get(strategy['confidence'], strategy['confidence'])}",
                f"Validation : {'✅ passed' if passed else '⚠️  not fully passed'}",
                f"Run        : {metrics['iterations']} iterations · {metrics['tool_calls_total']} tool calls · "
                f"{metrics['latency_s_total']} s · backend {report['backend']} · data {report['data_mode']}", "",
                *self._wrap(names.humanize(strategy["rationale"])), ""]

    def _recommendations(self, strategy: dict, names: RoleNames) -> list[str]:
        out = ["✅ RECOMMENDATIONS (advice only)", self._rule]
        recs = strategy["recommendations"]
        for action, (icon, title) in self.ACTIONS.items():
            group = [r for r in recs if r.get("action") == action]
            if not group:
                continue
            out += ["", f"{icon} {title}"]
            for rec in group:
                out += self._wrap(f"{rec.get('id')}  {names.humanize(rec.get('text', ''))}")
                out.append("      sources: " + (", ".join(map(str, rec.get("claim_refs") or [])) or "-"))
        for rec in recs:
            if rec.get("action") not in self.ACTIONS:
                out += self._wrap(f"{rec.get('id')} [{rec.get('action')}]  {names.humanize(rec.get('text', ''))}")
        for rec in strategy["rejected"]:
            out.append(f"  ❌ {rec.get('id')} rejected by the post-check: "
                       f"{'; '.join(map(str, rec.get('issues') or []))}")
        return out

    def _demand(self, roles: list[dict], financial: dict) -> list[str]:
        width = max([len(r["label"]) for r in roles] + [4])
        out = ["", "📊 DEMAND PER ROLE (vacancies)", self._rule,
               f"{'Role':<{width}}  {'Index':>5}  {'':<{self.BAR_WIDTH}}  {'Growth':>17}  {'Margin':>6}  Uncertainty"]
        for r in roles:
            base = T.base_scenario(financial.get(r["role_id"]))
            margin = f"{T.fmt_num(base['margin_pct'])}%" if base else "n/a"
            growth_pct = r["growth_pct"]
            if growth_pct is None:
                growth = "➖ " + T.fmt_growth(growth_pct, "insufficient data")
            else:
                growth = ("📈 " if growth_pct > 0 else "📉 ") + T.fmt_growth(growth_pct)
            out.append(f"{r['label']:<{width}}  {T.fmt_num(r['demand_index']):>5}  {self._bar(r['demand_index'])}  "
                       f"{growth:>17}  {margin:>6}  {self.LEVELS.get(r['uncertainty'], r['uncertainty'])}")
        return out

    def _validation(self, report: dict) -> list[str]:
        out = ["", "🔁 VALIDATION PER ITERATION", self._rule]
        for it in report["iterations"]:
            l1 = it["layer1"]
            out.append(f"  Iteration {it['iteration']}:  layer 1 {'✅' if l1['pass'] else '❌'} "
                       f"({l1['n_errors']} errors, {len(l1['needs_more_research'])} roles need more research)   "
                       f"layer 2 {'✅' if it['llm_validation'].get('pass') else '❌'}")
        demo = report.get("demo_injected_error")
        if demo:
            out.append(f"  Demo error: inflated value {'✅ caught' if demo['value_error_caught'] else '❌ missed'}, "
                       f"missing source {'✅ caught' if demo['source_error_caught'] else '❌ missed'}")
        return out

    def _footer(self, report: dict, names: RoleNames) -> list[str]:
        out = []
        for warning in report["warnings"]:
            out += self._wrap(f"⚠️  {warning}")
        return out + ["", self._rule, f"Run {report['run_id']}",
                      "Amounts are indicative (assumption), not proof of commercial viability."]


# =============================================================================
# The workflow
# =============================================================================

def _nodes(session: WorkflowSession = SESSION) -> list[Step]:
    """One node per Q-Radar step, in the order of the chain."""
    return [OrchestratorStart(session), MarketResearch(session), TrendAnalysis(session), Financial(session),
            Validation(session), OrchestratorDecide(session), Strategy(session)]


def node_kinds() -> dict[str, str]:
    """{executor id: "llm" | "code"} for every node in the workflow (the dashboard graph mirrors it)."""
    return {node.id: type(node).KIND for node in _nodes()}


def build_workflow(session: WorkflowSession = SESSION):
    start, research, trend, financial, validation, decide, strategy = _nodes(session)

    return (
        WorkflowBuilder(
            name="Q-Radar",
            description="Market radar for the Dutch IT market: 3 LLM agents (trend analysis, validation, "
                        "strategy) plus an orchestrator that decides on extra research; collection and margins "
                        "run as deterministic code. Feedback loop (max. 2x) and post-check. Type: Start market "
                        "research (optional: --inject-error, or 'question: ...').",
            start_executor=start,
            output_from=[strategy],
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
