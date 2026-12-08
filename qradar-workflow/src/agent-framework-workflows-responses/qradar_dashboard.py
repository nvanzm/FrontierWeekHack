"""
Q-Radar dashboard: a custom interface (ChatGPT look) for the Q-Radar workflow.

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
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path

import qradar_workflow as W
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from qradar_workflow import T  # qradar_core (formatting helpers)

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"   # <qradar-workflow>/frontend


# =============================================================================
# Report -> the JSON document the page needs
# =============================================================================

@dataclass(frozen=True)
class PriceList:
    """Assumed price per 1 million tokens, in euro. The real price of the deployment is not known to the code."""

    input_per_m: float = 2.0
    output_per_m: float = 8.0

    @classmethod
    def from_env(cls) -> PriceList:
        return cls(float(os.getenv("QRADAR_PRICE_IN_EUR_PER_M", cls.input_per_m)),
                   float(os.getenv("QRADAR_PRICE_OUT_EUR_PER_M", cls.output_per_m)))

    def cost(self, tokens_in: int, tokens_out: int) -> float:
        return (tokens_in * self.input_per_m + tokens_out * self.output_per_m) / 1e6


class RoleNames:
    """Turns raw role ids that an LLM may have written ("ai_engineer") into the labels shown to people."""

    def __init__(self, labels: dict[str, str]):
        self._labels = labels

    def label(self, role_id: str | None) -> str | None:
        return self._labels.get(role_id) if role_id else None

    def humanize(self, text: str | None) -> str:
        text = text or ""
        for role_id, label in self._labels.items():
            text = re.sub(re.escape(role_id), label, text, flags=re.IGNORECASE)
        return text


class ReportViewBuilder:
    """Condenses the consolidated run report into a small JSON document (tokens, cost and guardrails included)."""

    AGENT_LABELS = {"orchestrator": "Orchestrator", "research": "Market Research", "trend": "Trend Analysis",
                    "financial": "Financial", "validation": "Validation", "strategy": "Strategy"}
    FLAG_LABELS = {"pii_stripped": "Personal data removed", "injection_suspected": "Prompt injection neutralised",
                   "evergreen": "Evergreen vacancy down-weighted", "recruiter": "Recruiter repost down-weighted",
                   "salary_rejected": "Unrealistic salary rejected", "rate_rejected": "Unrealistic rate rejected",
                   "bad_date": "Invalid date"}
    HUMAN_APPROVAL = "A human approves every recommendation; nothing is executed automatically."

    def __init__(self, prices: PriceList):
        self._prices = prices

    def build(self, report: dict) -> dict:
        roles = [r for r in report["vacancies"]["roles"] if r["n"] > 0]
        names = RoleNames({r["role_id"]: r["label"] for r in roles})
        strategy = report["strategy"]
        return {
            "run_id": report["run_id"], "question": report.get("question"), "backend": report["backend"],
            "model": report.get("model"), "data_mode": report["data_mode"], "synthetic": report["synthetic_data"],
            "demo_error": report.get("demo_injected_error"),
            "confidence": strategy["confidence"], "rationale": names.humanize(strategy["rationale"]),
            "recommendations": [self._recommendation(r, names) for r in strategy["recommendations"]],
            "rejected": [{"id": r.get("id"), "text": names.humanize(r.get("text")),
                          "issues": [names.humanize(i) for i in r.get("issues", [])]} for r in strategy["rejected"]],
            "roles": self._role_rows(roles, report["financial"]),
            "usage": self._usage(report),
            "guardrails": self._guardrails(report, names),
        }

    @staticmethod
    def _recommendation(rec: dict, names: RoleNames) -> dict:
        return {"id": rec.get("id"), "action": rec.get("action"), "text": names.humanize(rec.get("text")),
                "claims": rec.get("claim_refs") or [], "role": names.label(rec.get("role_id")),
                "to_role": names.label(rec.get("to_role_id"))}

    @staticmethod
    def _role_rows(roles: list[dict], financial: dict) -> list[dict]:
        rows = []
        for r in roles:
            base = T.base_scenario(financial.get(r["role_id"]))
            rows.append({"label": r["label"], "index": r["demand_index"], "growth": r["growth_pct"],
                         "growth_text": T.fmt_growth(r["growth_pct"]), "margin": base["margin_pct"] if base else None,
                         "margin_text": f"{T.fmt_num(base['margin_pct'])}%" if base else "n/a",
                         "uncertainty": r["uncertainty"], "index_text": T.fmt_num(r["demand_index"])})
        return rows

    def _usage(self, report: dict) -> dict:
        agents, tokens_in, tokens_out = [], 0, 0
        for key, m in report["metrics"]["per_agent"].items():
            tokens_in, tokens_out = tokens_in + m["input_tokens"], tokens_out + m["output_tokens"]
            agents.append({"key": key, "label": self.AGENT_LABELS.get(key, key), "calls": m["calls"],
                           "latency_s": m["latency_s"], "tokens_in": m["input_tokens"], "tokens_out": m["output_tokens"],
                           "tool_calls": m["tool_calls"], "fallbacks": m["fallbacks"], "backend": m["backend"],
                           "cost_eur": self._prices.cost(m["input_tokens"], m["output_tokens"])})
        metrics = report["metrics"]
        return {"tokens_in": tokens_in, "tokens_out": tokens_out, "tokens_total": tokens_in + tokens_out,
                "agents": agents, "cost_eur": self._prices.cost(tokens_in, tokens_out),
                "price_in": self._prices.input_per_m, "price_out": self._prices.output_per_m,
                "latency_s": metrics["latency_s_total"], "tool_calls": metrics["tool_calls_total"],
                "iterations": metrics["iterations"], "fallbacks": metrics["fallbacks"]}

    def _guardrails(self, report: dict, names: RoleNames) -> dict:
        iterations = [self._iteration(it, names) for it in report["iterations"]]
        last_checks = iterations[-1]["checks"] if iterations else {}
        check, strategy = report["strategy"]["check"], report["strategy"]
        records = report["research"]["records"]
        return {
            "claims_checked": last_checks.get("claims_checked"), "claims_valid": last_checks.get("claims_valid"),
            "statements_valid": last_checks.get("statements_valid"),
            "iterations": [{k: v for k, v in it.items() if k != "checks"} for it in iterations],
            "final_pass": bool(report["validation"]["passed"]),
            "post_check": {"pass": bool(check.get("pass")), "n_recommendations": check.get("n_recommendations"),
                           "n_valid": check.get("n_valid"), "rejected": len(strategy["rejected"])},
            "hygiene": [{"flag": f, "label": self.FLAG_LABELS.get(f, f), "count": n}
                        for f, n in self._hygiene(records).most_common()],
            "records_total": sum(len(v) for v in records.values()),
            "warnings": [names.humanize(w) for w in report["warnings"]],
            "human_approval": self.HUMAN_APPROVAL}

    @staticmethod
    def _iteration(it: dict, names: RoleNames) -> dict:
        l1, l2 = it["layer1"], it["llm_validation"]
        severities = Counter(i.get("severity", "info") for i in l1["issues"])
        return {"iteration": it["iteration"], "l1_pass": bool(l1["pass"]), "l1_errors": l1["n_errors"],
                "l1_warnings": severities.get("warning", 0), "l1_info": severities.get("info", 0),
                "extra_research": len(l1["needs_more_research"]),
                "l1_errors_list": [names.humanize(i["message"]) for i in l1["issues"] if i.get("severity") == "error"][:4],
                "l2_pass": bool(l2.get("pass")),
                "l2_issues": [names.humanize(i.get("message", "")) for i in l2.get("issues", [])][:4],
                "checks": l1.get("checks", {})}

    @staticmethod
    def _hygiene(records: dict) -> Counter:
        counts: Counter = Counter()
        for recs in records.values():
            for rec in recs:
                for flag, value in (rec.get("flags") or {}).items():
                    counts[flag] += value if isinstance(value, int) and not isinstance(value, bool) else 1
        return counts


# =============================================================================
# Running the workflow and streaming it
# =============================================================================

class ErrorTranslator:
    """Turns exceptions into messages a person can act on."""

    @staticmethod
    def friendly(exc: Exception) -> str:
        text = str(exc)
        if "DefaultAzureCredential" in text or "az login" in text or "Azure CLI not found" in text:
            return ("Not signed in to Azure (or `az` is not on the PATH of this terminal). Run `az login` and start the "
                    "dashboard again from a terminal where `az` works.")
        if "429" in text:
            return "Not enough quota (tokens per minute): raise the TPM capacity of the model deployment."
        return f"{type(exc).__name__}: {text[:400]}"


class RunStreamer:
    """Runs the workflow once at a time and turns its events into server-sent events for the page."""

    TRIGGER = "start market research"

    def __init__(self, view_builder: ReportViewBuilder, workflow_factory: Callable = W.build_workflow):
        self._views = view_builder
        self._workflow_factory = workflow_factory
        self._lock = asyncio.Lock()

    @classmethod
    def to_message(cls, text: str) -> str:
        """A bare question becomes a full chat message; an empty one starts the standard run."""
        text = (text or "").strip()
        if not text:
            return "Start market research"
        return text if text.lower().startswith(cls.TRIGGER) else f"Start market research question: {text}"

    @staticmethod
    def sse(payload: dict) -> str:
        return f"data: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"

    async def stream(self, message: str) -> AsyncIterator[str]:
        if self._lock.locked():
            yield self.sse({"type": "error", "message": "A run is already in progress; wait until it has finished."})
            return
        async with self._lock:
            counts: Counter = Counter()
            W.SESSION.last_report = None
            try:
                yield self.sse({"type": "start", "message": message, "backend": W.BACKEND})
                async for event in self._workflow_factory().run(message, stream=True):
                    node = getattr(event, "executor_id", None)
                    if event.type == "executor_invoked" and node:
                        counts[node] += 1
                        yield self.sse({"type": "node", "id": node, "state": "running", "runs": counts[node]})
                    elif event.type == "executor_completed" and node:
                        yield self.sse({"type": "node", "id": node, "state": "done", "runs": counts[node]})
                    elif event.type in ("failed", "error"):
                        raise RuntimeError(str(getattr(event, "data", event.type)))
                if W.SESSION.last_report is None:
                    raise RuntimeError("The workflow did not produce a report.")
                yield self.sse({"type": "report", "view": self._views.build(W.SESSION.last_report),
                                "text": W.format_report(W.SESSION.last_report)})
            except Exception as exc:
                yield self.sse({"type": "error", "message": ErrorTranslator.friendly(exc)})


# =============================================================================
# The web app
# =============================================================================

class FrontendAssets:
    """The built React app (frontend/dist). Build it once with `npm install && npm run build` in qradar-workflow/frontend/."""

    MISSING_PAGE = (
        "<!DOCTYPE html><meta charset=utf-8><title>Q-Radar</title>"
        "<body style='font:16px system-ui;background:#171717;color:#ececec;padding:48px;max-width:640px;margin:auto'>"
        "<h1>The dashboard has not been built yet</h1><p>Run these commands once, then reload this page:</p>"
        "<pre style='background:#212121;padding:16px;border-radius:8px'>cd qradar-workflow/src/"
        "agent-framework-workflows-responses/dashboard\nnpm install\nnpm run build</pre></body>")

    def __init__(self, directory: Path = FRONTEND_DIR / "dist"):
        self._dir = directory

    @property
    def available(self) -> bool:
        return (self._dir / "index.html").exists()

    def index(self):
        if not self.available:
            return HTMLResponse(self.MISSING_PAGE, status_code=503)
        return FileResponse(self._dir / "index.html", headers={"Cache-Control": "no-cache"})

    def mount_on(self, app: FastAPI) -> None:
        if (self._dir / "assets").exists():
            app.mount("/assets", StaticFiles(directory=self._dir / "assets"), name="assets")


class DashboardApp:
    """The FastAPI application: three JSON/SSE endpoints plus the static frontend."""

    def __init__(self, prices: PriceList | None = None, assets: FrontendAssets | None = None):
        self.prices = prices or PriceList.from_env()
        self.views = ReportViewBuilder(self.prices)
        self.streamer = RunStreamer(self.views)
        self.assets = assets or FrontendAssets()
        self.app = FastAPI(title="Q-Radar dashboard")
        self._register_routes()
        self.assets.mount_on(self.app)

    def _register_routes(self) -> None:
        app = self.app
        app.add_api_route("/", self.assets.index, methods=["GET"], include_in_schema=False)
        app.add_api_route("/api/info", self.info, methods=["GET"])
        app.add_api_route("/api/saved", self.saved, methods=["GET"])
        app.add_api_route("/api/run", self.run, methods=["POST"])
        app.add_exception_handler(Exception, self._unhandled)

    async def info(self) -> dict:
        return {"backend": W.BACKEND, "price_in": self.prices.input_per_m, "price_out": self.prices.output_per_m}

    async def saved(self, run: str = "latest"):
        """View a finished run again (reads qradar/backend/runs/<run>.json)."""
        if not re.fullmatch(r"[A-Za-z0-9_-]+", run):
            return JSONResponse({"error": "Invalid run id."}, status_code=400)
        path = W.P.RUNS_DIR / f"{run}.json"
        if not path.exists():
            return JSONResponse({"error": f"Run {run} not found."}, status_code=404)
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            return {"view": self.views.build(report), "text": W.format_report(report)}
        except (KeyError, TypeError, ValueError):
            return JSONResponse({"error": f"Run {run} was written by an older version and cannot be shown."},
                                status_code=422)

    async def run(self, request: Request) -> StreamingResponse:
        message = RunStreamer.to_message((await request.json()).get("message"))
        return StreamingResponse(self.streamer.stream(message), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache"})

    @staticmethod
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"error": ErrorTranslator.friendly(exc)}, status_code=500)

    def serve(self, port: int, open_browser: bool) -> None:
        if not self.assets.available:
            print("The dashboard has not been built yet. Run `npm install && npm run build` in qradar-workflow/frontend/ first.")
        if open_browser:
            threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
        uvicorn.run(self.app, host="127.0.0.1", port=port, log_level="warning")


DASHBOARD = DashboardApp()
app = DASHBOARD.app          # for `uvicorn qradar_dashboard:app`


def build_view(report: dict) -> dict:
    """Module-level shortcut used by the tests."""
    return DASHBOARD.views.build(report)


def main() -> None:
    DASHBOARD.serve(port=int(os.getenv("QRADAR_DASH_PORT", "8091")),
                    open_browser=os.getenv("QRADAR_DASH_OPEN", "true").strip().lower() == "true")


if __name__ == "__main__":
    main()
