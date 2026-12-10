"""
Challenge 4: Production Workflow — deploy the agents and run Q-Radar end to end.

Part A — the full orchestration in Python (the real Q-Radar): see qradar_core/pipeline.py.
Part B — a simplified, linear portal workflow (Foundry may no longer allow creating it): see portal_workflow.py.

Usage (from the qradar folder):
    python challenge-4-deploy/deploy.py                  # Foundry if PROJECT_CONNECTION_STRING is set, else offline
    python challenge-4-deploy/deploy.py --offline        # offline orchestration (no Azure, no LLM)
    python challenge-4-deploy/deploy.py --inject-error   # demo: corrupt a claim in iteration 0; Validation catches it
    python challenge-4-deploy/deploy.py --question "..." # optional question for the Strategy Agent
    python challenge-4-deploy/deploy.py --skip-workflow  # only Part A
"""

import argparse
import sys

from qradar_core import env

env.load_environment()

from qradar_core import agents as A
from qradar_core.agents import AgentDeployer
from qradar_core.pipeline import RUNS_DIR, run_qradar
from qradar_core.reporting import ReportPrinter

from portal_workflow import (
    WORKFLOW_AGENT_NAME,
    create_workflow_agent,
    print_part_b_failure,
    run_portal_workflow,
)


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
