"""
Challenge 2: Monitor with Application Insights — SDK Track (Q-Radar)
Traces a COMPLETE Q-Radar run (orchestrator + 5 specialists), not a single test agent.

Usage:
    python monitor.py              # Foundry agents + Azure Monitor (Application Insights)
    python monitor.py --local      # offline run, spans exported locally to traces/<run_id>.json (no Azure)
    python monitor.py --inject-error

IMPORTANT: Environment variables must be set BEFORE importing azure.ai.projects!
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv


# Load environment FIRST — tracing env vars must be set before SDK import
def _find_repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / ".env").exists():
            return parent
    return Path(__file__).resolve().parents[2]


env_path = _find_repo_root() / ".env"
load_dotenv(env_path)

HERE = Path(__file__).resolve().parent
TRACES_DIR = HERE / "traces"
sys.path.insert(0, str(HERE.parent / "challenge-1-build"))
sys.path.insert(0, str(HERE.parent / "challenge-4-deploy"))

PROJECT_CONNECTION_STRING = os.getenv("PROJECT_CONNECTION_STRING")
APPINSIGHTS_CONN_STRING = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")


def setup_tracing(local: bool):
    """Configure OpenTelemetry instrumentation and (unless --local) Azure Monitor export."""
    import telemetry

    print("=== Setting up tracing ===")
    if local:
        exporter = telemetry.setup_tracing(azure=False)
        print("✅ Lokale TracerProvider (geen netwerk); spans worden naar traces/ geschreven")
        return exporter
    if os.getenv("AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING") != "true":
        print("❌ AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING is not set to 'true' in .env")
        sys.exit(1)
    if not APPINSIGHTS_CONN_STRING:
        print("❌ APPLICATIONINSIGHTS_CONNECTION_STRING ontbreekt in .env (of gebruik --local)")
        sys.exit(1)
    try:
        exporter = telemetry.setup_tracing(azure=True, connection_string=APPINSIGHTS_CONN_STRING)
    except Exception as exc:   # e.g. a malformed connection string
        print(f"❌ Azure Monitor configureren mislukt ({type(exc).__name__}: {str(exc)[:200]}).")
        print("   Controleer APPLICATIONINSIGHTS_CONNECTION_STRING in .env, of gebruik --local.")
        sys.exit(1)
    print("✅ AIProjectInstrumentor configured")
    print("✅ Azure Monitor exporter connected (+ lokale kopie van de spans)")
    return exporter


def run_traced_qradar(local: bool, inject_error: bool) -> dict:
    """Run the full Q-Radar pipeline; every agent, tool call and claim becomes a span."""
    import agents as A
    import deploy

    print("\n=== Running traced Q-Radar run ===")
    runner = A.AgentRunner("offline" if local else None)
    try:
        if runner.backend == "foundry":
            try:
                deploy.ensure_agents_deployed(runner)
            except Exception as exc:   # first Foundry call: login, endpoint, role or network problems
                print("\n❌ " + A.explain_foundry_error(exc))
                sys.exit(1)
        report = deploy.run_qradar(runner=runner, inject_error=inject_error,
                                   on_event=lambda e: print(f"  [iter {e['iteration']}] {e['agent']:<13s} "
                                                            f"{e['detail']}"))
    finally:
        runner.close()
    print(f"✅ Run {report['run_id']} klaar — trace_id {report['trace_id']}")
    return report


def show_claim_trail(exporter, report: dict):
    """Demo for the jury: from a claim in the advice back to the tool call that produced the number."""
    import telemetry

    telemetry.flush()
    spans = telemetry.spans_as_dicts(exporter, report["trace_id"])
    TRACES_DIR.mkdir(exist_ok=True)
    path = TRACES_DIR / f"{report['run_id']}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(spans, f, ensure_ascii=False, indent=1, default=str)
    names = {}
    for s in spans:
        key = s["name"].split(".")[0] + "." + s["name"].split(".")[1] if s["name"].startswith("qradar.") else s["name"]
        names[key] = names.get(key, 0) + 1
    print(f"\n=== Trace: {len(spans)} spans → {path.name} ===")
    for key, count in sorted(names.items()):
        print(f"  {key:28s} {count}")

    recs = report["strategy"]["recommendations"]
    if not recs:
        return
    rec = recs[0]
    print(f"\n=== Bewering → toolaanroep (aanbeveling {rec['id']}) ===")
    print(f"  Advies: {rec['text']}")
    for claim_id in rec["claim_refs"]:
        trail = telemetry.claim_trail(spans, claim_id)
        if not trail or not trail["tool"]:
            print(f"  - {claim_id}: geen span gevonden")
            continue
        c, t, a = trail["claim"]["attributes"], trail["tool"], trail["agent"]
        print(f"  - claim {claim_id}: {c.get('qradar.claim.text')}")
        print(f"      ← {t['name']} (call {t['attributes'].get('qradar.call_id')}, agent "
              f"{t['attributes'].get('qradar.agent')}, {t['duration_ms']} ms) args={t['attributes'].get('qradar.tool.args')}")
        if a:
            print(f"      ← binnen span {a['name']} (iteratie {a['attributes'].get('qradar.iteration')})")
        print(f"      bronnen: {c.get('qradar.claim.source_ids')}")


def verify_traces(local: bool, report: dict):
    """Wait for traces to propagate and explain where to find them."""
    if local:
        return
    print("\n=== Verifying traces in App Insights ===")
    print("⏳ Waiting for traces to propagate (30 seconds)...")
    time.sleep(30)
    print("✅ Traces should now be visible in Application Insights / Foundry portal → Tracing")
    print("   KQL (Application Insights → Logs) — claims met hun toolaanroep in deze run:")
    print(f"""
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
   | where operation_Id == "{report['trace_id']}"
   | project claim_id, tool, agent, args, tool_ms
""")


def main():
    import tools as T

    T.ensure_utf8_console()
    parser = argparse.ArgumentParser(description="Q-Radar challenge 2: trace a full run")
    parser.add_argument("--local", action="store_true", help="offline + local span export (no Azure)")
    parser.add_argument("--inject-error", action="store_true")
    args = parser.parse_args()
    local = args.local or not PROJECT_CONNECTION_STRING
    if local and not args.local:
        print("ℹ️  PROJECT_CONNECTION_STRING ontbreekt → lokale modus (offline agents, lokale trace).")

    exporter = setup_tracing(local)
    report = run_traced_qradar(local, args.inject_error)
    show_claim_trail(exporter, report)
    verify_traces(local, report)
    print("\n🎉 Monitoring is active! Elke bewering in het advies is herleidbaar tot een toolaanroep.")


if __name__ == "__main__":
    main()
