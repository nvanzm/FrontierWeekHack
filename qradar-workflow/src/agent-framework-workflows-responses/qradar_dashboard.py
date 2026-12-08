"""
Q-Radar dashboard: a custom interface (ChatGPT look) for the same workflow as in the DevUI.

    cd qradar-workflow/src/agent-framework-workflows-responses
    .venv/Scripts/python.exe qradar_dashboard.py          # opens http://127.0.0.1:8091

You ask a question, the workflow graph lights up node by node, then the graph moves up and the result appears
below it: recommendations, demand per role, tokens and cost, and the guardrails (validation, post-check, hygiene).

Environment variables (besides QRADAR_BACKEND and the Foundry settings from .env):
    QRADAR_DASH_PORT=8091          QRADAR_DASH_OPEN=true|false
    QRADAR_PRICE_IN_EUR_PER_M=2.0  QRADAR_PRICE_OUT_EUR_PER_M=8.0   (assumption: price per 1 million tokens, in euro)
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import threading
import webbrowser
from collections import Counter
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

import qradar_workflow as W
from qradar_workflow import T  # qradar_core (formatting helpers)

PAGE = Path(__file__).resolve().parent / "dashboard" / "index.html"
PRICE_IN = float(os.getenv("QRADAR_PRICE_IN_EUR_PER_M", "2.0"))
PRICE_OUT = float(os.getenv("QRADAR_PRICE_OUT_EUR_PER_M", "8.0"))

# Every agent that can appear in a report. "research" and "financial" no longer run in the pipeline, but a
# saved run from before that change still replays here, so their labels stay.
AGENT_LABELS = {"orchestrator": "Orchestrator", "research": "Market Research", "trend": "Trend Analysis",
                "financial": "Financial", "validation": "Validation", "strategy": "Strategy"}
FLAG_LABELS = {"pii_stripped": "Personal data removed", "injection_suspected": "Prompt injection neutralised",
               "evergreen": "Evergreen vacancy down-weighted", "recruiter": "Recruiter repost down-weighted",
               "salary_rejected": "Unrealistic salary rejected", "rate_rejected": "Unrealistic rate rejected",
               "bad_date": "Invalid date"}

app = FastAPI(title="Q-Radar dashboard")
_run_lock = asyncio.Lock()


# =============================================================================
# Report -> what the page needs
# =============================================================================

def build_view(report: dict) -> dict:
    """Condense the consolidated report into a small JSON document for the page (tokens, cost, guardrails included)."""
    roles = [r for r in report["vacancies"]["roles"] if r["n"] > 0]
    labels = {r["role_id"]: r["label"] for r in roles}

    def human(text: str) -> str:
        for rid, label in labels.items():
            text = re.sub(re.escape(rid), label, text or "", flags=re.IGNORECASE)
        return text

    fin = report["financial"]
    role_rows = []
    for r in roles:
        base = T.base_scenario(fin.get(r["role_id"]))
        role_rows.append({"label": r["label"], "index": r["demand_index"], "growth": r["growth_pct"],
                          "growth_text": T.fmt_growth(r["growth_pct"]), "margin": base["margin_pct"] if base else None,
                          "margin_text": f"{T.fmt_num(base['margin_pct'])}%" if base else "n/a",
                          "uncertainty": r["uncertainty"], "index_text": T.fmt_num(r["demand_index"])})

    # tokens and cost -------------------------------------------------------------------------------------------
    agents, tin, tout = [], 0, 0
    for key, m in report["metrics"]["per_agent"].items():
        tin, tout = tin + m["input_tokens"], tout + m["output_tokens"]
        agents.append({"key": key, "label": AGENT_LABELS.get(key, key), "calls": m["calls"], "latency_s": m["latency_s"],
                       "tokens_in": m["input_tokens"], "tokens_out": m["output_tokens"], "tool_calls": m["tool_calls"],
                       "fallbacks": m["fallbacks"], "backend": m["backend"],
                       "cost_eur": (m["input_tokens"] * PRICE_IN + m["output_tokens"] * PRICE_OUT) / 1e6})

    # guardrails ------------------------------------------------------------------------------------------------
    iterations = []
    for it in report["iterations"]:
        l1, l2 = it["layer1"], it["llm_validation"]
        sev = Counter(i.get("severity", "info") for i in l1["issues"])
        iterations.append({
            "iteration": it["iteration"], "l1_pass": bool(l1["pass"]), "l1_errors": l1["n_errors"],
            "l1_warnings": sev.get("warning", 0), "l1_info": sev.get("info", 0), "extra_research": len(l1["needs_more_research"]),
            "l1_errors_list": [human(i["message"]) for i in l1["issues"] if i.get("severity") == "error"][:4],
            "l2_pass": bool(l2.get("pass")), "l2_issues": [human(i.get("message", "")) for i in l2.get("issues", [])][:4],
            "checks": l1.get("checks", {})})
    hygiene = Counter()
    for recs in report["research"]["records"].values():
        for rec in recs:
            for flag, value in (rec.get("flags") or {}).items():
                hygiene[flag] += value if isinstance(value, int) and not isinstance(value, bool) else 1
    last_checks = iterations[-1]["checks"] if iterations else {}
    check = report["strategy"]["check"]
    strat = report["strategy"]
    records_total = sum(len(v) for v in report["research"]["records"].values())

    return {
        "run_id": report["run_id"], "question": report.get("question"), "backend": report["backend"],
        "model": report.get("model"), "data_mode": report["data_mode"], "synthetic": report["synthetic_data"],
        "demo_error": report.get("demo_injected_error"),
        "confidence": strat["confidence"], "rationale": human(strat["rationale"]),
        "recommendations": [{"id": r.get("id"), "action": r.get("action"), "text": human(r.get("text", "")),
                             "claims": r.get("claim_refs") or [], "role": labels.get(r.get("role_id")),
                             "to_role": labels.get(r.get("to_role_id"))} for r in strat["recommendations"]],
        "rejected": [{"id": r.get("id"), "text": human(r.get("text", "")), "issues": [human(i) for i in r.get("issues", [])]}
                     for r in strat["rejected"]],
        "roles": role_rows,
        "usage": {"tokens_in": tin, "tokens_out": tout, "tokens_total": tin + tout, "agents": agents,
                  "cost_eur": (tin * PRICE_IN + tout * PRICE_OUT) / 1e6, "price_in": PRICE_IN, "price_out": PRICE_OUT,
                  "latency_s": report["metrics"]["latency_s_total"], "tool_calls": report["metrics"]["tool_calls_total"],
                  "iterations": report["metrics"]["iterations"], "fallbacks": report["metrics"]["fallbacks"]},
        "guardrails": {
            "claims_checked": last_checks.get("claims_checked"), "claims_valid": last_checks.get("claims_valid"),
            "statements_valid": last_checks.get("statements_valid"), "iterations": iterations,
            "final_pass": bool(report["validation"]["passed"]),
            "post_check": {"pass": bool(check.get("pass")), "n_recommendations": check.get("n_recommendations"),
                           "n_valid": check.get("n_valid"), "rejected": len(strat["rejected"])},
            "hygiene": [{"flag": f, "label": FLAG_LABELS.get(f, f), "count": n} for f, n in hygiene.most_common()],
            "records_total": records_total, "warnings": [human(w) for w in report["warnings"]],
            "human_approval": "A human approves every recommendation; nothing is executed automatically."},
    }


# =============================================================================
# Routes
# =============================================================================

@app.get("/")
async def index():
    return FileResponse(PAGE)


@app.get("/api/info")
async def info():
    return {"backend": W.BACKEND, "price_in": PRICE_IN, "price_out": PRICE_OUT}


@app.get("/api/saved")
async def saved(run: str = "latest"):
    """View a finished run again (reads qradar/challenge-4-deploy/runs/<run>.json)."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+", run):
        return JSONResponse({"error": "Invalid run id."}, status_code=400)
    path = W.P.RUNS_DIR / f"{run}.json"
    if not path.exists():
        return JSONResponse({"error": f"Run {run} not found."}, status_code=404)
    report = json.loads(path.read_text(encoding="utf-8"))
    return {"view": build_view(report), "text": W.format_report(report)}


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"


@app.post("/api/run")
async def run(request: Request):
    """Run the workflow and stream node events (server-sent events), then the finished view."""
    message = ((await request.json()).get("message") or "").strip() or "Start market research"
    if not message.lower().startswith("start market research"):
        message = f"Start market research question: {message}"

    async def stream():
        if _run_lock.locked():
            yield _sse({"type": "error", "message": "A run is already in progress; wait until it has finished."})
            return
        async with _run_lock:
            counts: Counter = Counter()
            W.LAST_REPORT = None
            try:
                yield _sse({"type": "start", "message": message, "backend": W.BACKEND})
                async for event in W.build_workflow().run(message, stream=True):
                    node = getattr(event, "executor_id", None)
                    if event.type == "executor_invoked" and node:
                        counts[node] += 1
                        yield _sse({"type": "node", "id": node, "state": "running", "runs": counts[node]})
                    elif event.type == "executor_completed" and node:
                        yield _sse({"type": "node", "id": node, "state": "done", "runs": counts[node]})
                    elif event.type in ("failed", "error"):
                        raise RuntimeError(str(getattr(event, "data", event.type)))
                if W.LAST_REPORT is None:
                    raise RuntimeError("The workflow did not produce a report.")
                yield _sse({"type": "report", "view": build_view(W.LAST_REPORT), "text": W.format_report(W.LAST_REPORT)})
            except Exception as exc:  # noqa: BLE001 - shown to the user in the page
                yield _sse({"type": "error", "message": _friendly(exc)})

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


def _friendly(exc: Exception) -> str:
    text = str(exc)
    if "DefaultAzureCredential" in text or "az login" in text or "Azure CLI not found" in text:
        return ("Not signed in to Azure (or `az` is not on the PATH of this terminal). Run `az login` and start the "
                "dashboard again from a terminal where `az` works.")
    if "429" in text:
        return "Not enough quota (tokens per minute): raise the TPM capacity of the model deployment."
    return f"{type(exc).__name__}: {text[:400]}"


@app.exception_handler(Exception)
async def _unhandled(_, exc: Exception):
    return JSONResponse({"error": _friendly(exc)}, status_code=500)


def main() -> None:
    port = int(os.getenv("QRADAR_DASH_PORT", "8091"))
    if os.getenv("QRADAR_DASH_OPEN", "true").strip().lower() == "true":
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
