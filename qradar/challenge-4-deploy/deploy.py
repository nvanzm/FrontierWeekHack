"""
Challenge 4: Production Workflow — SDK Track (Q-Radar)

Part A — the full orchestration in Python (the real Q-Radar): see pipeline.py.
Part B — a simplified, linear portal workflow (Foundry may no longer allow creating it): see portal_workflow.py.

Usage:
    python deploy.py                    # Foundry if PROJECT_CONNECTION_STRING is set, otherwise offline
    python deploy.py --offline          # offline orchestration (no Azure, no LLM)
    python deploy.py --inject-error     # demo: corrupt a claim in iteration 0; Validation must catch it
    python deploy.py --question "..."   # optional question for the Strategy Agent
    python deploy.py --skip-workflow    # only Part A
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "challenge-1-build"))

import env

env.load_environment()

import agents as A
import qradar_core as T
from pipeline import RUNS_DIR, run_qradar
from portal_workflow import (
    WORKFLOW_AGENT_NAME,
    create_workflow_agent,
    print_part_b_failure,
    run_portal_workflow,
)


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
        growth = T.fmt_growth(r["growth_pct"], "onv. data")
        base = T.base_scenario(fin.get(r["role_id"]))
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


def main():
    env.ensure_utf8_console()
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
