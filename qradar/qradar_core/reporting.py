"""The text report: one finished run printed as plain monospace for a terminal (no markdown)."""

from __future__ import annotations

import qradar_core as T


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
