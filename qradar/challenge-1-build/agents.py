"""
Challenge 1: Build Agents — the Market Research Agent and the Trend Analysis Agent, end to end.

Runs the two agents that do the data work over both datasets and prints what they found: the search coverage, a
demand table per dataset, and the Trend Analysis Agent's interpretation with the claim IDs it cites.

Usage (from the qradar folder):
    python challenge-1-build/agents.py              # Foundry when PROJECT_CONNECTION_STRING is set, else offline
    python challenge-1-build/agents.py --offline    # deterministic offline mode: no Azure, no LLM, mock data
    python challenge-1-build/agents.py --redeploy   # force a new agent version in Foundry

The agent definitions themselves live in qradar_core/agents.py, because the pipeline deploys and orchestrates the
same six agents. This program only drives two of them.
"""

import argparse

from qradar_core import env

env.load_environment()

import qradar_core as T
from qradar_core.agents import AGENTS, AgentRunner, default_queries, run_research_guard
from qradar_core.shapes import as_text, dict_list, ref_list


class AgentDemo:
    """Drives the Market Research and Trend Analysis agents once and prints the result."""

    def __init__(self, runner: AgentRunner):
        self._runner = runner
        self._ctx = T.RunContext()

    @staticmethod
    def print_stats_table(stats: dict) -> None:
        print(f"\n  {stats['dataset_label'].upper()} — {stats['n_unique']} unique of {stats['n_input']} "
              f"(duplicate ratio {T.fmt_num(stats['duplicate_ratio_pct'])}%), minimum for trend: n ≥ {stats['min_trend_n']}")
        print(f"  {'Role':26s} {'n (weighted)':>12s} {'demand index':>12s} {'growth':>10s}  uncertainty")
        for r in stats["roles"]:
            if r["n"] == 0:
                continue
            growth = T.fmt_growth(r["growth_pct"], "insuff. data")
            print(f"  {r['label']:26s} {T.fmt_num(r['n_eff']):>12s} {T.fmt_num(r['demand_index']):>12s} {growth:>10s}"
                  f"  {r['uncertainty']}")

    def research(self) -> object:
        print("\n=== Market Research Agent ===")
        queries = default_queries(self._ctx, page=1)
        research = self._runner.run(AGENTS["research"], {"queries": queries, "n": 50}, self._ctx,
                                    intro="Collect vacancies and contract-staff tenders for all roles in the payload.")
        run_research_guard(self._ctx, queries, n=50)
        for kind in T.DATASETS:
            searches = [e for e in self._ctx.search_log if e["dataset"] == kind]
            truncated = [e["query"] for e in searches if e["n_returned"] >= e["n_requested"]]
            print(f"  {T.DATASET_LABEL[kind]}: {len(searches)} search queries, "
                  f"{len(self._ctx.store[kind])} records retrieved"
                  + (f"; more available for: {', '.join(truncated)}" if truncated else ""))
        print(f"  Coverage: {(research.data or {}).get('coverage_notes', '')}")
        return research

    def trend(self) -> object:
        print("\n=== Trend Analysis Agent ===")
        trend = self._runner.run(AGENTS["trend"], {"datasets": list(T.DATASETS)}, self._ctx,
                                 intro="Run the trend analysis (MODE A).")
        for kind in T.DATASETS:   # authoritative final computation (also when the agent skipped it)
            self._ctx.call_tool("compute_demand_stats", {"dataset": kind}, agent="orchestrator")
            self.print_stats_table(self._ctx.latest_stats[kind])
        print("\n  Interpretation (Trend Analysis Agent):")
        for st in dict_list((trend.data or {}).get("interpretation")):   # non-object items are skipped
            print(f"   - {as_text(st.get('text'))}  [{', '.join(ref_list(st.get('claim_refs')))}]")
        return trend

    def run(self) -> None:
        print(f"Data mode: {self._ctx.data_mode}  (mock = synthetic data, clearly labelled)")
        research, trend = self.research(), self.trend()
        tokens = research.input_tokens + research.output_tokens + trend.input_tokens + trend.output_tokens
        print(f"\n\u2705 Done: {len(self._ctx.tool_calls)} tool calls, {tokens} tokens, "
              f"latency research {research.latency_s}s / trend {trend.latency_s}s")
        if self._ctx.warnings:
            print("\u26a0\ufe0f  " + "\n\u26a0\ufe0f  ".join(self._ctx.warnings))


def main():
    env.ensure_utf8_console()
    parser = argparse.ArgumentParser(description="Q-Radar: Market Research + Trend Analysis")
    parser.add_argument("--offline", action="store_true", help="deterministic offline mode (no Azure)")
    parser.add_argument("--redeploy", action="store_true", help="force new agent versions in Foundry")
    args = parser.parse_args()

    runner = AgentRunner("offline" if args.offline else None)
    print(f"=== Q-Radar — Challenge 1 (backend: {runner.backend}) ===")
    if runner.backend == "offline":
        print("\u2139\ufe0f  Offline mode: the same tools, but rules instead of LLM decisions. No Azure calls.")
    else:
        print("Creating/updating agents...")
        for line in runner.ensure_agents([AGENTS["research"], AGENTS["trend"]], redeploy=args.redeploy):
            print(line)

    try:
        AgentDemo(runner).run()
    finally:
        runner.close()


if __name__ == "__main__":
    main()
