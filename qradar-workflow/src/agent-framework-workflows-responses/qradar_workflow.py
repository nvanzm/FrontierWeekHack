# Copyright (c) Microsoft. All rights reserved.
"""
Q-Radar as a Microsoft Agent Framework workflow, for the DevUI graph view.

The graph (one node per Q-Radar step):

    orchestrator_start -> market_research -> [ trend_analysis | financial ] -> validation
         validation --(not reliable)--> orchestrator_decide --(more research)--> market_research   (loop, max 2x)
         validation --(reliable)------> strategy
         orchestrator_decide --(nothing more to do)--> strategy

The nodes do NOT re-implement Q-Radar. They call the steps of `QRadarRun` (qradar/challenge-4-deploy/deploy.py),
the same class that `run_qradar()` uses, so the logic, the validation and the unit tests are shared.

Backend: offline by default (deterministic stand-ins for the LLM decisions, no Azure, no cost). Set
QRADAR_BACKEND=foundry to run the real Foundry agents (creates qradar-* agents in your project).
"""

from __future__ import annotations

import asyncio
import os
import sys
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
        if (parent / "qradar" / "challenge-1-build" / "tools.py").exists():
            return parent / "qradar"
    raise RuntimeError("Q-Radar niet gevonden: zet QRADAR_DIR naar de map 'qradar' van de repo.")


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
import deploy as D  # noqa: E402
import tools as T  # noqa: E402

_runner: A.AgentRunner | None = None
_agents_checked = False
RUNS: dict[str, D.QRadarRun] = {}   # run_id -> run; messages carry only the id, so they stay serialisable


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
    """Parse the chat message. '--inject-error' (or 'demo-fout') builds a deliberate error into the run;
    'vraag: ...' passes a question to the Strategy Agent."""
    lowered = text.lower()
    options: dict[str, Any] = {"inject_error": "--inject-error" in lowered or "demo-fout" in lowered
                               or "inject" in lowered, "question": None}
    marker = "vraag:"
    if marker in lowered:
        options["question"] = text[lowered.index(marker) + len(marker):].strip() or None
    return options


# =============================================================================
# Nodes
# =============================================================================

class OrchestratorStart(Executor):
    """Orchestrator (part 1): read the request, create the run and the first research queries."""

    def __init__(self):
        super().__init__(id="orchestrator_start")

    @handler
    async def start(self, message: str, ctx: WorkflowContext[Handoff]) -> None:
        options = _requested_options(message)
        await asyncio.to_thread(ensure_foundry_agents)
        run = D.QRadarRun(runner=get_runner(), inject_error=options["inject_error"], question=options["question"])
        RUNS[run.ctx.run_id] = run
        run.begin()
        await ctx.send_message(Handoff(run.ctx.run_id, self.id, {
            "backend": run.runner.backend, "data_mode": run.ctx.data_mode, "inject_error": options["inject_error"],
            "question": options["question"], "queries": len(run.queries),
            "note": "Orchestrator: hoofdstroom in code; het LLM beslist alleen over aanvullend onderzoek."}))


class MarketResearch(Executor):
    """Market Research Agent: collect, de-duplicate and sanitise vacancies and inhuuropdrachten."""

    def __init__(self):
        super().__init__(id="market_research")

    @handler
    async def research(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = RUNS[message.run_id]
        iteration = run.start_iteration()
        summary = await asyncio.to_thread(run.research)
        await ctx.send_message(Handoff(message.run_id, self.id, {"iteration": iteration, **summary}))


class TrendAnalysis(Executor):
    """Trend Analysis Agent: classify and compute demand and growth (pandas) per role and skill."""

    def __init__(self):
        super().__init__(id="trend_analysis")

    @handler
    async def analyse(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = RUNS[message.run_id]
        result = await asyncio.to_thread(run.run_trend)
        await ctx.send_message(Handoff(message.run_id, self.id, {
            "ran": result is not None, "backend": getattr(result, "backend", "overgeslagen"),
            "tool_calls": len(getattr(result, "tool_call_ids", []) or []),
            "statements": len((run.trend_data or {}).get("interpretation") or [])}))


class Financial(Executor):
    """Financial Agent: indicative margin scenarios from assumptions.json (label: indicatief/aanname)."""

    def __init__(self):
        super().__init__(id="financial")

    @handler
    async def estimate(self, message: Handoff, ctx: WorkflowContext[Handoff]) -> None:
        run = RUNS[message.run_id]
        result = await asyncio.to_thread(run.run_financial)
        await ctx.send_message(Handoff(message.run_id, self.id, {
            "ran": result is not None, "backend": getattr(result, "backend", "overgeslagen"),
            "roles": list(run.roles), "tool_calls": len(getattr(result, "tool_call_ids", []) or [])}))


class Validation(Executor):
    """Validation Agent: layer 1 (code recomputes every claim) + layer 2 (LLM judgement). Waits for both branches."""

    def __init__(self):
        super().__init__(id="validation")

    @handler
    async def validate(self, messages: list[Handoff], ctx: WorkflowContext[Handoff]) -> None:
        run = RUNS[messages[0].run_id]
        collected = await asyncio.to_thread(run.collect)
        verdict = await asyncio.to_thread(run.validate)
        summary = {**{k: v for k, v in collected.items() if k != "injected_error"},
                   "demo_error_injected": bool(collected.get("injected_error")), **verdict}
        await ctx.send_message(Handoff(messages[0].run_id, self.id, summary,
                                       route="advise" if verdict["stop"] else "loop"))


class OrchestratorDecide(Executor):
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


class Strategy(Executor):
    """Strategy Agent + deterministic post-check; yields the final report as the workflow output."""

    def __init__(self):
        super().__init__(id="strategy")

    @handler
    async def advise(self, message: Handoff, ctx: WorkflowContext[Never, str]) -> None:
        run = RUNS.pop(message.run_id)
        await asyncio.to_thread(run.advise)
        report = await asyncio.to_thread(run.report, None, True)
        await ctx.yield_output(format_report(report))


# =============================================================================
# Final output
# =============================================================================

def format_report(report: dict) -> str:
    """The final answer shown in DevUI: a compact Dutch summary (the full JSON is saved in challenge-4-deploy/runs)."""
    m = report["metrics"]
    lines = [f"# Q-Radar marktrapport" + ("  (synthetische mock-data)" if report["synthetic_data"] else ""),
             f"Run `{report['run_id']}` · backend **{report['backend']}** · data **{report['data_mode']}** · "
             f"{m['iterations']} iteratie(s) · {m['tool_calls_total']} tool-calls · {m['latency_s_total']} s", ""]
    for it in report["iterations"]:
        l1 = it["layer1"]
        lines.append(f"- Iteratie {it['iteration']}: laag 1 {'akkoord' if l1['pass'] else 'niet akkoord'} "
                     f"({l1['n_errors']} fouten, {len(l1['needs_more_research'])} rollen voor aanvullend onderzoek), "
                     f"laag 2 {'akkoord' if it['llm_validation'].get('pass') else 'niet akkoord'}")
    if report.get("demo_injected_error"):
        d = report["demo_injected_error"]
        lines.append(f"- **Demo-fout**: opgeblazen waarde {'GEVANGEN' if d['value_error_caught'] else 'GEMIST'}, "
                     f"ontbrekende bron {'GEVANGEN' if d['source_error_caught'] else 'GEMIST'}")
    lines += ["", "## Vraag per rol (vacatures)", "", "| Rol | Vraag-index | Groei | Marge (indicatief) | Onzekerheid |",
              "|---|---|---|---|---|"]
    fin = report["financial"]
    for r in report["vacancies"]["roles"]:
        if r["n"] == 0:
            continue
        growth = (f"{'+' if r['growth_pct'] > 0 else ''}{T.fmt_nl(r['growth_pct'])}%"
                  if r["growth_pct"] is not None else "onvoldoende data")
        base = next((s for s in fin.get(r["role_id"], {}).get("scenarios", []) if s["scenario"] == "base"), None)
        margin = f"{T.fmt_nl(base['margin_pct'])}%" if base else "n.v.t."
        lines.append(f"| {r['label']} | {T.fmt_nl(r['vraag_index'])} | {growth} | {margin} | {r['uncertainty']} |")
    lines += ["", "## Aanbevelingen (een mens keurt goed)", ""]
    for rec in report["strategy"]["recommendations"]:
        lines.append(f"- **{rec.get('id')} [{rec.get('action')}]** {rec.get('text', '')}  \n"
                     f"  claims: {', '.join(map(str, rec.get('claim_refs') or [])) or '-'}")
    for rec in report["strategy"]["rejected"]:
        lines.append(f"- ✗ {rec.get('id')} afgewezen door de post-check: "
                     f"{'; '.join(map(str, rec.get('issues') or []))}")
    lines += ["", f"**Vertrouwen:** {report['strategy']['confidence']} — {report['strategy']['rationale']}"]
    for warning in report["warnings"]:
        lines.append(f"⚠️ {warning}")
    lines.append("\n_Bedragen zijn indicatief (aanname), geen bewijs van commerciële haalbaarheid._")
    return "\n".join(lines)


# =============================================================================
# The workflow
# =============================================================================

def build_workflow():
    start = OrchestratorStart()
    research = MarketResearch()
    trend = TrendAnalysis()
    financial = Financial()
    validation = Validation()
    decide = OrchestratorDecide()
    strategy = Strategy()

    return (
        WorkflowBuilder(
            name="Q-Radar",
            description="Marktradar voor de Nederlandse IT-markt: 1 orchestrator + 5 specialisten, met "
                        "parallelle tak, feedbackloop (max. 2x) en post-check. Typ: Start marktonderzoek "
                        "(optioneel: --inject-error, of 'vraag: ...').",
            start_executor=start,
            output_executors=[strategy],
        )
        .add_edge(start, research)
        .add_fan_out_edges(research, [trend, financial])
        .add_fan_in_edges([trend, financial], validation)
        .add_edge(validation, decide, condition=lambda m: isinstance(m, Handoff) and m.route == "loop")
        .add_edge(validation, strategy, condition=lambda m: isinstance(m, Handoff) and m.route == "advise")
        .add_edge(decide, research, condition=lambda m: isinstance(m, Handoff) and m.route == "research")
        .add_edge(decide, strategy, condition=lambda m: isinstance(m, Handoff) and m.route == "advise")
        .build()
    )
