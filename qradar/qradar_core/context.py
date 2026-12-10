"""RunContext: all state of one run (record store, tool-call log, budgets, assumptions). Thread-safe."""

from __future__ import annotations

import contextlib
import copy
import os
import threading
import time
import uuid
from collections import Counter
from datetime import datetime, timezone

from .classification import classify_record
from .config import DATA_MODES, DATASETS, load_assumptions
from .dedupe import dedupe_records
from .taxonomy import get_taxonomy
from .telemetry import set_attrs, span


class RunContext:
    """All state of one Q-Radar run. Thread-safe: the workflow executors and the dashboard drive it from
    worker threads."""

    def __init__(
        self,
        run_id: str | None = None,
        data_mode: str | None = None,
        assumptions: dict | None = None,
        faults: dict | None = None,
        tool_budget: int | None = None,
        on_event=None,
    ):
        self.run_id = run_id or datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        self.data_mode = (data_mode or os.getenv("QRADAR_DATA_MODE") or "mock").lower()
        if self.data_mode not in DATA_MODES:
            raise ValueError(f"QRADAR_DATA_MODE must be one of {DATA_MODES}, not '{self.data_mode}'")
        self.assumptions = copy.deepcopy(assumptions) if assumptions else load_assumptions()
        self.faults = dict(faults or {})
        self.tool_budget = int(tool_budget or os.getenv("QRADAR_MAX_TOOL_CALLS") or 200)
        self.on_event = on_event
        self.taxonomy = get_taxonomy()
        self.store: dict[str, dict[str, dict]] = {k: {} for k in DATASETS}
        self.ingest_stats = {k: Counter() for k in DATASETS}
        self.search_log: list[dict] = []
        self.tool_calls: list[dict] = []
        self.events: list[dict] = []
        self.llm_class: dict[str, dict] = {}
        self.latest_stats: dict[str, dict] = {}
        self.latest_claims: dict[str, list] = {}
        self.financial: dict[str, dict] = {}
        self.warnings: list[str] = []
        self.iteration = 0
        self._det_class: dict[str, dict] = {}
        self._unique_cache: dict = {}
        self._lock = threading.RLock()
        self._tls = threading.local()

    # --- configuration ----------------------------------------------------
    @property
    def analysis(self) -> dict:
        return self.assumptions["analysis"]

    @property
    def min_trend_n(self) -> int:
        return int(self.analysis["min_trend_n"])

    def current_call_id(self) -> str | None:
        return getattr(self._tls, "call_id", None)

    # --- events (dashboard progress) --------------------------------------
    def emit(self, agent: str, status: str, detail: str = ""):
        event = {
            "t": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "agent": agent,
            "status": status,
            "detail": detail,
            "iteration": self.iteration,
        }
        with self._lock:
            self.events.append(event)
        if self.on_event:
            with contextlib.suppress(Exception):
                self.on_event(event)

    # --- tool execution (all agents go through here) ------------------------
    def call_tool(self, name: str, args: dict | None = None, agent: str = "orchestrator") -> dict:
        """Execute a tool. The budget limits LLM-driven calls; deterministic orchestrator calls are exempt."""
        from .toolbox import TOOL_FUNCTIONS  # late import: the toolbox needs RunContext

        fn = TOOL_FUNCTIONS.get(name)
        if args is not None and not isinstance(args, dict):  # e.g. a JSON list or 0/false: answer, never raise
            return {"error": f"Invalid arguments for {name}: expected a JSON object."}
        args = dict(args or {})
        with self._lock:
            llm_calls = sum(1 for c in self.tool_calls if not c["agent"].startswith("orchestrator"))
            if not agent.startswith("orchestrator") and llm_calls >= self.tool_budget:
                return {"error": f"Tool budget of {self.tool_budget} calls reached. Finish with the data you have."}
            call_id = f"TC-{len(self.tool_calls) + 1:04d}"
            entry = {"call_id": call_id, "agent": agent, "tool": name, "args": args, "iteration": self.iteration}
            self.tool_calls.append(entry)
        started = time.perf_counter()
        with span(
            f"qradar.tool.{name}",
            **{
                "qradar.call_id": call_id,
                "qradar.agent": agent,
                "qradar.tool.args": args,
                "qradar.run_id": self.run_id,
            },
        ) as sp:
            previous = getattr(self._tls, "call_id", None)
            self._tls.call_id = call_id
            try:
                result = fn(self, **args) if fn else {"error": f"Unknown tool '{name}'."}
            except TypeError as exc:
                result = {"error": f"Invalid arguments for {name}: {exc}"}
            except Exception as exc:  # never crash the agent loop on a tool error
                result = {"error": f"{type(exc).__name__}: {exc}"}
            finally:
                self._tls.call_id = previous
            entry["duration_ms"] = round((time.perf_counter() - started) * 1000, 1)
            entry["result_summary"] = self._summarize(result)
            entry["error"] = result.get("error") if isinstance(result, dict) else None
            set_attrs(
                sp, **{"qradar.tool.result": entry["result_summary"], "qradar.tool.duration_ms": entry["duration_ms"]}
            )
        if isinstance(result, dict):
            result.setdefault("call_id", call_id)
        return result

    # --- derived data ---------------------------------------------------------
    def unique(self, kind: str):
        with self._lock:
            records = list(self.store[kind].values())
            key = (kind, len(records))
            if key not in self._unique_cache:
                self._unique_cache[key] = dedupe_records(
                    records, float(self.analysis["dedupe_title_similarity"]), int(self.analysis["dedupe_max_days"])
                )
            return self._unique_cache[key]

    def det_classification(self, rec: dict) -> dict:
        with self._lock:
            cached = self._det_class.get(rec["id"])
        if cached is None:
            cached = classify_record(rec, self.taxonomy, int(self.analysis["max_skills_per_record"]))
            with self._lock:
                self._det_class[rec["id"]] = cached
        return cached

    def classification(self, rec: dict) -> dict:
        """Deterministic classification; for records the rules cannot classify, the validated LLM label."""
        det = self.det_classification(rec)
        llm = self.llm_class.get(rec["id"])
        if det["role"] is None and llm:
            role = None if llm["role"] == "unclassifiable" else llm["role"]
            skills = llm.get("skills") or det["skills"]
            return {
                **det,
                "role": role,
                "skills": skills,
                "skills_counted": [] if det["skill_listing"] else skills,
                "method": "llm",
            }
        return det

    # --- logging helpers ----------------------------------------------------
    @staticmethod
    def _summarize(result) -> dict:
        """A compact, loggable view of a tool result (long texts cut, lists as a count)."""
        if not isinstance(result, dict):
            return {"type": type(result).__name__}
        out = {}
        for key, value in result.items():
            if isinstance(value, (str, int, float, bool)) or value is None:
                out[key] = value if not isinstance(value, str) else value[:200]
            elif isinstance(value, list):
                out[key] = f"<{len(value)} items>"
            else:
                out[key] = "<object>"
        return out
