"""
Challenge 3: Evaluate — run the Q-Radar evaluation and write its results table.

Usage (from the qradar folder):
    python challenge-3-evaluate/evaluate.py                  # Foundry if configured, else offline
    python challenge-3-evaluate/evaluate.py --offline        # deterministic metrics only (no Azure, no LLM)
    python challenge-3-evaluate/evaluate.py --build-portal   # (re)write eval_portal.jsonl from the dataset
    python challenge-3-evaluate/evaluate.py --write-readme   # also write the results table into README.md
    python challenge-3-evaluate/evaluate.py --baseline-records 100   # smaller baseline request (default 250)

The metrics, the baseline and the judge live in qradar_core/evaluation.py; this program is the command line
around them.
"""

import argparse
import sys
from pathlib import Path

from qradar_core import env

env.load_environment()

from qradar_core import agents as A
from qradar_core.evaluation import (
    BASELINE,
    DEFAULT_BASELINE_RECORDS,
    JUDGE,
    EvaluationRun,
    build_portal_file,
    load_dataset,
)

README_PATH = Path(__file__).resolve().parent / "README.md"


class EvaluateCommand:
    """The command line: parse the options, prepare the runner and run the evaluation (or write the portal file)."""

    def __init__(self, args: argparse.Namespace):
        self._args = args

    @staticmethod
    def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
        parser = argparse.ArgumentParser(description="Q-Radar evaluation")
        parser.add_argument("--offline", action="store_true")
        parser.add_argument("--build-portal", action="store_true")
        parser.add_argument("--write-readme", action="store_true")
        parser.add_argument("--skip-baseline", action="store_true")
        parser.add_argument("--baseline-records", type=int, default=DEFAULT_BASELINE_RECORDS, metavar="N",
                            help="raw records in the baseline's main request (default %(default)s; injection and "
                                 "salary records are always included). Lower this on 429 errors (tokens per minute).")
        args = parser.parse_args(argv)
        if args.baseline_records < 1:
            parser.error("--baseline-records must be at least 1")
        return args

    def run(self) -> None:
        args = self._args
        dataset = load_dataset()
        if args.build_portal:
            print(f"✅ {build_portal_file(dataset)} written ({len(dataset['cases'])} lines)")
            return
        runner = A.AgentRunner("offline" if args.offline else None)
        print(f"=== Q-Radar evaluation (backend: {runner.backend}) ===")
        if not dataset.get("labels_reviewed_by_human"):
            print("⚠️  Hand labels have not yet been reviewed by a human (labels_reviewed_by_human=false).")
        if runner.backend == "foundry":
            self._ensure_agents(runner)
        readme = README_PATH if args.write_readme else None
        EvaluationRun(runner, dataset, args.baseline_records, args.skip_baseline, readme).run()
        runner.close()

    @staticmethod
    def _ensure_agents(runner: A.AgentRunner) -> None:
        """Deploy the agents (incl. baseline + judge) on Foundry; exit with an explanation when that fails."""
        print("Ensuring agents (incl. baseline + judge)...")
        try:
            for line in runner.ensure_agents(list(A.AGENTS.values()) + [BASELINE, JUDGE]):
                print(line)
        except Exception as exc:   # first Foundry call: login, endpoint, role or network problems
            print("\n❌ " + A.explain_foundry_error(exc))
            runner.close()
            sys.exit(1)


def main() -> None:
    env.ensure_utf8_console()
    EvaluateCommand(EvaluateCommand.parse_args()).run()


if __name__ == "__main__":
    main()
