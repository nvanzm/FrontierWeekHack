"""
Challenge 2: Monitor — trace a COMPLETE Q-Radar run (all 7 steps: agents and deterministic code).

Usage (from the qradar folder):
    python challenge-2-monitor/monitor.py              # Foundry agents + Azure Monitor (App Insights)
    python challenge-2-monitor/monitor.py --local      # offline run, spans to qradar/traces/<run_id>.json
    python challenge-2-monitor/monitor.py --inject-error

IMPORTANT: Environment variables must be set BEFORE importing azure.ai.projects!
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from qradar_core import env

# Load environment FIRST — tracing env vars must be set before SDK import
env.load_environment()

import qradar_core as T

TRACES_DIR = T.config.QRADAR_DIR / "traces"


class TracingSetup:
    """Configures OpenTelemetry instrumentation and (unless local) the Azure Monitor export."""

    def __init__(self, local: bool, connection_string: str | None = None):
        self._local = local
        self._connection_string = connection_string

    def configure(self):
        from qradar_core import telemetry

        print("=== Setting up tracing ===")
        if self._local:
            exporter = telemetry.setup_tracing(azure=False)
            print("✅ Local TracerProvider (no network); spans are written to traces/")
            return exporter
        if os.getenv("AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING") != "true":
            self._fail("❌ AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING is not set to 'true' in .env")
        if not self._connection_string:
            self._fail("❌ APPLICATIONINSIGHTS_CONNECTION_STRING is missing in .env (or use --local)")
        try:
            exporter = telemetry.setup_tracing(azure=True, connection_string=self._connection_string)
        except Exception as exc:   # e.g. a malformed connection string
            self._fail(f"❌ Failed to configure Azure Monitor ({type(exc).__name__}: {str(exc)[:200]}).\n"
                       "   Check APPLICATIONINSIGHTS_CONNECTION_STRING in .env, or use --local.")
        print("✅ AIProjectInstrumentor configured")
        print("✅ Azure Monitor exporter connected (+ local copy of the spans)")
        return exporter

    @staticmethod
    def _fail(message: str) -> None:
        print(message)
        sys.exit(1)


class TracedRun:
    """Runs the full Q-Radar pipeline; every agent, tool call and claim becomes a span."""

    def __init__(self, local: bool, inject_error: bool):
        self._local = local
        self._inject_error = inject_error

    def run(self) -> dict:
        from qradar_core import agents as A
        from qradar_core import pipeline
        from qradar_core.agents import AgentDeployer

        print("\n=== Running traced Q-Radar run ===")
        runner = A.AgentRunner("offline" if self._local else None)
        try:
            if runner.backend == "foundry":
                try:
                    AgentDeployer(runner).ensure()
                except Exception as exc:   # first Foundry call: login, endpoint, role or network problems
                    print("\n❌ " + A.explain_foundry_error(exc))
                    sys.exit(1)
            report = pipeline.run_qradar(
                runner=runner, inject_error=self._inject_error,
                on_event=lambda e: print(f"  [iter {e['iteration']}] {e['agent']:<13s} {e['detail']}"))
        finally:
            runner.close()
        print(f"✅ Run {report['run_id']} finished — trace_id {report['trace_id']}")
        return report


class ClaimTrail:
    """Demo for the jury: from a claim in the advice back to the tool call that produced the number."""

    def __init__(self, exporter, traces_dir: Path = TRACES_DIR):
        self._exporter = exporter
        self._traces_dir = traces_dir

    def show(self, report: dict) -> None:
        from qradar_core import telemetry

        telemetry.flush()
        spans = telemetry.spans_as_dicts(self._exporter, report["trace_id"])
        path = self._save(spans, report["run_id"])
        print(f"\n=== Trace: {len(spans)} spans → {path.name} ===")
        for key, count in sorted(self._span_counts(spans).items()):
            print(f"  {key:28s} {count}")
        recs = report["strategy"]["recommendations"]
        if recs:
            self._print_trail(spans, recs[0])

    def _save(self, spans: list[dict], run_id: str) -> Path:
        self._traces_dir.mkdir(exist_ok=True)
        path = self._traces_dir / f"{run_id}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(spans, f, ensure_ascii=False, indent=1, default=str)
        return path

    @staticmethod
    def _span_counts(spans: list[dict]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for span in spans:
            parts = span["name"].split(".")
            key = parts[0] + "." + parts[1] if span["name"].startswith("qradar.") else span["name"]
            counts[key] = counts.get(key, 0) + 1
        return counts

    @staticmethod
    def _print_trail(spans: list[dict], rec: dict) -> None:
        from qradar_core import telemetry

        print(f"\n=== Claim → tool call (recommendation {rec['id']}) ===")
        print(f"  Advice: {rec['text']}")
        for claim_id in rec["claim_refs"]:
            trail = telemetry.claim_trail(spans, claim_id)
            if not trail or not trail["tool"]:
                print(f"  - {claim_id}: no span found")
                continue
            claim, tool, agent = trail["claim"]["attributes"], trail["tool"], trail["agent"]
            print(f"  - claim {claim_id}: {claim.get('qradar.claim.text')}")
            print(f"      ← {tool['name']} (call {tool['attributes'].get('qradar.call_id')}, agent "
                  f"{tool['attributes'].get('qradar.agent')}, {tool['duration_ms']} ms) "
                  f"args={tool['attributes'].get('qradar.tool.args')}")
            if agent:
                print(f"      ← inside span {agent['name']} (iteration {agent['attributes'].get('qradar.iteration')})")
            print(f"      sources: {claim.get('qradar.claim.source_ids')}")


class TraceVerifier:
    """Waits for traces to propagate to Application Insights and explains where to find them."""

    PROPAGATION_WAIT_S = 30

    def __init__(self, local: bool):
        self._local = local

    def verify(self, report: dict) -> None:
        if self._local:
            return
        print("\n=== Verifying traces in App Insights ===")
        print(f"⏳ Waiting for traces to propagate ({self.PROPAGATION_WAIT_S} seconds)...")
        time.sleep(self.PROPAGATION_WAIT_S)
        print("✅ Traces should now be visible in Application Insights / Foundry portal → Tracing")
        print("   KQL (Application Insights → Logs) — claims with their tool call in this run:")
        print(self._kql(report["trace_id"]))

    @staticmethod
    def _kql(trace_id: str) -> str:
        return f"""
   dependencies
   | where timestamp > ago(1h) and name == "qradar.claim"
   | extend claim_id = tostring(customDimensions["qradar.claim_id"]),
            call_id  = tostring(customDimensions["qradar.claim.call_id"])
   | join kind=inner (
       dependencies | where name startswith "qradar.tool."
       | extend call_id = tostring(customDimensions["qradar.call_id"]),
                agent   = tostring(customDimensions["qradar.agent"]),
                args    = tostring(customDimensions["qradar.tool.args"])
       | project operation_Id, call_id, tool = name, agent, args, tool_ms = duration
     ) on operation_Id, call_id
   | where operation_Id == "{trace_id}"
   | project claim_id, tool, agent, args, tool_ms
"""


class MonitorCommand:
    """The command line: set up tracing, run Q-Radar traced, show the claim trail and verify the export."""

    def __init__(self, args: argparse.Namespace):
        self._args = args

    @staticmethod
    def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
        parser = argparse.ArgumentParser(description="Q-Radar: trace a full run")
        parser.add_argument("--local", action="store_true", help="offline + local span export (no Azure)")
        parser.add_argument("--inject-error", action="store_true")
        return parser.parse_args(argv)

    def run(self) -> None:
        local = self._args.local or not os.getenv("PROJECT_CONNECTION_STRING")
        if local and not self._args.local:
            print("ℹ️  PROJECT_CONNECTION_STRING is missing → local mode (offline agents, local trace).")
        exporter = TracingSetup(local, os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")).configure()
        report = TracedRun(local, self._args.inject_error).run()
        ClaimTrail(exporter).show(report)
        TraceVerifier(local).verify(report)
        print("\n🎉 Monitoring is active! Every claim in the advice is traceable to a tool call.")


def main() -> None:
    env.ensure_utf8_console()
    MonitorCommand(MonitorCommand.parse_args()).run()


if __name__ == "__main__":
    main()
