"""
Q-Radar: thin OpenTelemetry helpers.

Spans are created through the global OpenTelemetry API. When no tracer provider is configured (e.g. a plain agents
run without monitoring) every span is a no-op, so the code runs identically with and without tracing.
cli/monitor.py configures Azure Monitor (or a local exporter) before the pipeline runs.

Span names used by Q-Radar (see qradar/challenge-2-monitor/README.md):
    qradar.run                      one full market-research run
    qradar.iteration                one pass of research -> analysis -> validation
    qradar.agent.<key>              one agent invocation (Foundry or offline)
    qradar.tool.<name>              one deterministic tool call (has qradar.call_id)
    qradar.claim                    one claim, linked to the tool call that produced it
    qradar.recommendation           one recommendation that passed the post-check
    qradar.validation               deterministic + LLM validation
"""

import json
from contextlib import contextmanager, suppress

try:
    from opentelemetry import trace as _otel_trace
except Exception:  # opentelemetry not installed -> tracing disabled
    _otel_trace = None


class Telemetry:
    """Creates spans through the global OpenTelemetry API; everything is a no-op without OpenTelemetry."""

    MAX_ATTR_LEN = 4000

    def __init__(self, otel_trace=_otel_trace):
        self._trace = otel_trace
        self._tracer = otel_trace.get_tracer("qradar") if otel_trace else None

    @classmethod
    def _attr_value(cls, value):
        if isinstance(value, (bool, int, float, str)):
            return value if not isinstance(value, str) else value[: cls.MAX_ATTR_LEN]
        if value is None:
            return "null"
        if isinstance(value, (list, tuple)) and all(isinstance(v, str) for v in value):
            return [v[:200] for v in list(value)[:50]]
        try:
            return json.dumps(value, ensure_ascii=False, default=str)[: cls.MAX_ATTR_LEN]
        except Exception:
            return str(value)[: cls.MAX_ATTR_LEN]

    def set_attrs(self, current_span, **attrs):
        """Set attributes on a span (no-op when tracing is disabled)."""
        if current_span is None:
            return
        for key, value in attrs.items():
            with suppress(Exception):
                current_span.set_attribute(key, self._attr_value(value))

    @contextmanager
    def span(self, name: str, **attrs):
        """Start a span as the current span; yields the span (or None without OpenTelemetry)."""
        if self._tracer is None:
            yield None
            return
        with self._tracer.start_as_current_span(name) as current:
            self.set_attrs(current, **attrs)
            yield current

    def current_trace_id(self) -> str | None:
        """Return the hex trace id of the active span, if any."""
        if self._trace is None:
            return None
        ctx = self._trace.get_current_span().get_span_context()
        if not ctx or not ctx.trace_id:
            return None
        return format(ctx.trace_id, "032x")

    def flush(self):
        if self._trace is None:
            return
        provider = self._trace.get_tracer_provider()
        if hasattr(provider, "force_flush"):
            provider.force_flush()


class TracingSetup:
    """Configures OpenTelemetry once per process and remembers the in-memory span exporter."""

    def __init__(self):
        self._configured = False
        self._memory = None

    def setup(self, azure: bool = False, connection_string: str | None = None, capture_local: bool = True):
        """
        azure=True  -> AIProjectInstrumentor (GenAI spans of the Foundry SDK) + Azure Monitor exporter
                       (Application Insights). The caller must have loaded .env BEFORE importing azure.ai.projects.
        azure=False -> local TracerProvider only (no network).
        capture_local -> also keep spans in memory so they can be written to a file or shown in the dashboard.
        Returns the in-memory exporter (or None).
        """
        if self._configured:
            return self._memory
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
            InMemorySpanExporter,
        )

        if azure:
            from azure.ai.projects.telemetry import AIProjectInstrumentor

            AIProjectInstrumentor().instrument()
            from azure.monitor.opentelemetry import configure_azure_monitor

            configure_azure_monitor(connection_string=connection_string, enable_live_metrics=True)
            provider = trace.get_tracer_provider()
        else:
            provider = TracerProvider(resource=Resource.create({"service.name": "q-radar"}))
            trace.set_tracer_provider(provider)
        if capture_local and hasattr(provider, "add_span_processor"):
            self._memory = InMemorySpanExporter()
            provider.add_span_processor(SimpleSpanProcessor(self._memory))
        self._configured = True
        return self._memory


class TraceReader:
    """Reads finished spans back: as plain dicts, and as the trail from a claim to its tool call and agent."""

    @staticmethod
    def spans_as_dicts(exporter, trace_id: str | None = None) -> list[dict]:
        """Convert finished spans from the in-memory exporter to plain dicts (optionally for one trace)."""
        if exporter is None:
            return []
        out = []
        for s in exporter.get_finished_spans():
            tid = format(s.context.trace_id, "032x")
            if trace_id and tid != trace_id:
                continue
            out.append(
                {
                    "name": s.name,
                    "trace_id": tid,
                    "span_id": format(s.context.span_id, "016x"),
                    "parent_id": format(s.parent.span_id, "016x") if s.parent else None,
                    "start_ns": s.start_time,
                    "duration_ms": round((s.end_time - s.start_time) / 1e6, 2),
                    "attributes": dict(s.attributes or {}),
                }
            )
        out.sort(key=lambda d: d["start_ns"])
        return out

    @staticmethod
    def claim_trail(spans: list[dict], claim_id: str) -> dict | None:
        """Follow a claim span to the tool-call span that produced it and the agent span around that call."""
        by_id = {s["span_id"]: s for s in spans}
        claim = next(
            (s for s in spans if s["name"] == "qradar.claim" and s["attributes"].get("qradar.claim_id") == claim_id),
            None,
        )
        if claim is None:
            return None
        call_id = claim["attributes"].get("qradar.claim.call_id")
        tool = next(
            (
                s
                for s in spans
                if s["name"].startswith("qradar.tool.") and s["attributes"].get("qradar.call_id") == call_id
            ),
            None,
        )
        agent, cursor = None, tool
        while cursor is not None and cursor.get("parent_id"):
            cursor = by_id.get(cursor["parent_id"])
            if cursor and (cursor["name"].startswith("qradar.agent.") or cursor["name"] == "qradar.iteration"):
                agent = cursor
                break
        return {"claim": claim, "tool": tool, "agent": agent}


_TELEMETRY = Telemetry()
_TRACING = TracingSetup()
span = _TELEMETRY.span
set_attrs = _TELEMETRY.set_attrs
current_trace_id = _TELEMETRY.current_trace_id
flush = _TELEMETRY.flush
setup_tracing = _TRACING.setup
spans_as_dicts = TraceReader.spans_as_dicts
claim_trail = TraceReader.claim_trail
