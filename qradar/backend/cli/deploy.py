"""
Deploy and run Q-Radar.

Part A — the full orchestration in Python (the real Q-Radar): see pipeline.py.
Part B — a simplified, linear portal workflow (Foundry may no longer allow creating it): see portal_workflow.py.

Usage:
    python -m cli.deploy                    # Foundry if PROJECT_CONNECTION_STRING is set, otherwise offline
    python -m cli.deploy --offline          # offline orchestration (no Azure, no LLM)
    python -m cli.deploy --inject-error     # demo: corrupt a claim in iteration 0; Validation must catch it
    python -m cli.deploy --question "..."   # optional question for the Strategy Agent
    python -m cli.deploy --skip-workflow    # only Part A
"""

import argparse
import sys

from qradar_core import env

env.load_environment()

import qradar_core as T
from qradar_core import agents as A
from qradar_core.pipeline import RUNS_DIR, run_qradar
from qradar_core.portal_workflow import (
    WORKFLOW_AGENT_NAME,
    create_workflow_agent,
    print_part_b_failure,
    run_portal_workflow,
)


class AgentDeployer:
    """Creates all Q-Radar agents on Foundry when missing or changed; reuses existing ones."""

    def __init__(self, runner: A.AgentRunner):
        self._runner = runner

    def ensure(self, redeploy: bool = False) -> list[str]:
        print("=== Step 1: Ensure Agents Are Deployed ===")
        if self._runner.backend != "foundry":
            print("  Offline mode: no Foundry agents needed (same tools, rules instead of an LLM).")
            return []
        for line in self._runner.ensure_agents(list(A.AGENTS.values()), redeploy=redeploy):
            print(line)
        return [spec.name for spec in A.AGENTS.values()]


class ReportPrinter:
    """Prints a finished run as a text report for the terminal."""

    RULE = "=" * 72

    @staticmethod
    def print_event(event: dict) -> None:
        print(f"  [iter {event['iteration']}] {event['agent']:<13s} {event['status']:<5s} {event['detail']}")

    def print(self, report: dict) -> None:
        print("\n" + self.RULE)
        print("Q-RADAR MARKET REPORT" + ("  —  SYNTHETIC MOCK DATA" if report["synthetic_data"] else ""))
        print(self.RULE)
        print(f"  Run            : {report['run_id']}  (backend {report['backend']}, data {report['data_mode']})")
        self._print_validation(report)
        self._print_roles(report)
        self._print_recommendations(report["strategy"])
        metrics = report["metrics"]
        print(f"\n  Metrics: {metrics['latency_s_total']}s, {metrics['tool_calls_total']} tool calls, "
              f"{metrics['tokens_total']} tokens, {metrics['iterations']} iteration(s), "
              f"{metrics['fallbacks']} fallback(s)")
        for warning in report["warnings"]:
            print(f"  ⚠️  {warning}")
        print(self.RULE)

    @staticmethod
    def _print_validation(report: dict) -> None:
        for it in report["iterations"]:
            l1 = it["layer1"]
            print(f"  Iteration {it['iteration']}    : layer 1 {'passed' if l1['pass'] else 'not passed'} "
                  f"({l1['n_errors']} errors, {len(l1['needs_more_research'])} roles need more research), "
                  f"layer 2 {'passed' if it['llm_validation'].get('pass') else 'not passed'}")
        demo = report["demo_injected_error"]
        if demo:
            print(f"  Demo error     : value {'CAUGHT' if demo['value_error_caught'] else 'MISSED'}, "
                  f"missing source {'CAUGHT' if demo['source_error_caught'] else 'MISSED'}")

    @staticmethod
    def _print_roles(report: dict) -> None:
        financial = report["financial"]
        print(f"\n  {'Role':24s} {'demand index':>12s} {'growth':>17s} {'margin (base)':>14s}  uncertainty  source")
        for r in report["vacancies"]["roles"]:
            if r["n"] == 0:
                continue
            growth = T.fmt_growth(r["growth_pct"], "insufficient data")
            base = T.base_scenario(financial.get(r["role_id"]))
            margin = f"{T.fmt_num(base['margin_pct'])}%*" if base else "n/a"
            print(f"  {r['label']:24s} {T.fmt_num(r['demand_index']):>12s} {growth:>17s} {margin:>14s}  "
                  f"{r['uncertainty']:11s}  {r['stat_id']}")
        print("  * indicative/assumption — no proof of commercial feasibility")

    @staticmethod
    def _print_recommendations(strategy: dict) -> None:
        print("\n  Recommendations (advice only):")
        for rec in strategy["recommendations"]:
            print(f"   {rec.get('id')} [{rec.get('action')}] {rec.get('text', '')}")
            print(f"       claims: {', '.join(map(str, rec.get('claim_refs') or [])) or '-'}")
        for rec in strategy["rejected"]:
            print(f"   ✗ {rec.get('id')} rejected by post-check: {'; '.join(map(str, rec.get('issues') or []))}")
        print(f"  Confidence: {strategy['confidence']} — {strategy['rationale']}")


class DeployCommand:
    """The command line: deploy the agents, run Q-Radar (Part A) and, on Foundry, the portal workflow (Part B)."""

    def __init__(self, args: argparse.Namespace):
        self._args = args

    @staticmethod
    def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
        parser = argparse.ArgumentParser(description="Q-Radar: orchestration + portal workflow")
        parser.add_argument("--offline", action="store_true")
        parser.add_argument("--inject-error", action="store_true", help="demo: Validation must catch a faulty claim")
        parser.add_argument("--question", default=None, help="optional question for the Strategy Agent")
        parser.add_argument("--skip-workflow", action="store_true")
        parser.add_argument("--redeploy", action="store_true")
        return parser.parse_args(argv)

    def run(self) -> None:
        args = self._args
        runner = A.AgentRunner("offline" if args.offline else None)
        try:
            try:
                AgentDeployer(runner).ensure(redeploy=args.redeploy)
            except Exception as exc:   # first Foundry call: login, endpoint, role or network problems
                print("\n❌ " + A.explain_foundry_error(exc))
                sys.exit(1)

            print("\n=== Step 2: Q-Radar orchestration (Python) ===")
            report = run_qradar(runner=runner, inject_error=args.inject_error, question=args.question,
                                on_event=ReportPrinter.print_event)
            ReportPrinter().print(report)
            print(f"  Report saved: {RUNS_DIR / (report['run_id'] + '.json')}")
            self._portal_workflow(runner, report)
        finally:
            runner.close()

    def _portal_workflow(self, runner: A.AgentRunner, report: dict) -> None:
        if self._args.skip_workflow:
            print("\nPart B (portal workflow) skipped (--skip-workflow).")
        elif runner.backend != "foundry":
            print("\nPart B (portal workflow) skipped: requires Foundry (PROJECT_CONNECTION_STRING).")
        else:
            print("\n" + "=" * 72 + "\nPART B — LINEAR PORTAL WORKFLOW\n" + "=" * 72)
            try:
                name = create_workflow_agent(WORKFLOW_AGENT_NAME)
                run_portal_workflow(name, report)
            except Exception as exc:   # Part B is optional; Part A above is the complete Q-Radar
                print_part_b_failure(exc)


def main() -> None:
    env.ensure_utf8_console()
    DeployCommand(DeployCommand.parse_args()).run()


if __name__ == "__main__":
    main()
