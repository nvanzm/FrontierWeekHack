"""
Q-Radar — thin OpenTelemetry helpers.

Spans are created through the global OpenTelemetry API. When no tracer provider
is configured (e.g. challenge 1 without monitoring) every span is a no-op, so
the code runs identically with and without tracing. Challenge 2 (monitor.py)
configures Azure Monitor (or a local exporter) before the pipeline runs.

Span names used by Q-Radar (see challenge-2-monitor/README.md):
    qradar.run                      one full market-research run
    qradar.iteration                one pass of research -> analysis -> validation
    qradar.agent.<key>              one agent invocation (Foundry or offline)
    qradar.tool.<name>              one deterministic tool call (has qradar.call_id)
    qradar.claim                    one claim, linked to the tool call that produced it
    qradar.validation               deterministic + LLM validation
"""

import json
from contextlib import contextmanager, suppress

try:
    from opentelemetry import trace as _otel_trace

    _tracer = _otel_trace.get_tracer("qradar")
except Exception:  # opentelemetry not installed -> tracing disabled
    _otel_trace = None
    _tracer = None

_MAX_ATTR_LEN = 4000


def _attr_value(value):
    if isinstance(value, (bool, int, float, str)):
        return value if not isinstance(value, str) else value[:_MAX_ATTR_LEN]
    if value is None:
        return "null"
    if isinstance(value, (list, tuple)) and all(isinstance(v, str) for v in value):
        return [v[:200] for v in list(value)[:50]]
    try:
        return json.dumps(value, ensure_ascii=False, default=str)[:_MAX_ATTR_LEN]
    except Exception:
        return str(value)[:_MAX_ATTR_LEN]


def set_attrs(current_span, **attrs):
    """Set attributes on a span (no-op when tracing is disabled)."""
    if current_span is None:
        return
    for key, value in attrs.items():
        with suppress(Exception):
            current_span.set_attribute(key, _attr_value(value))


@contextmanager
def span(name: str, **attrs):
    """Start a span as the current span; yields the span (or None without OpenTelemetry)."""
    if _tracer is None:
        yield None
        return
    with _tracer.start_as_current_span(name) as current:
        set_attrs(current, **attrs)
        yield current


def current_trace_id() -> str | None:
    """Return the hex trace id of the active span, if any."""
    if _otel_trace is None:
        return None
    ctx = _otel_trace.get_current_span().get_span_context()
    if not ctx or not ctx.trace_id:
        return None
    return format(ctx.trace_id, "032x")


# =============================================================================
# Tracing setup (once per process)
# =============================================================================

_CONFIGURED = False
_MEMORY = None
_MODE = None


def setup_tracing(azure: bool = False, connection_string: str | None = None, capture_local: bool = True):
    """
    Configure OpenTelemetry once per process.

    azure=True  -> AIProjectInstrumentor (GenAI spans of the Foundry SDK) + Azure Monitor exporter
                   (Application Insights). The caller must have loaded .env BEFORE importing azure.ai.projects.
    azure=False -> local TracerProvider only (no network).
    capture_local -> also keep spans in memory so they can be written to a file or shown in the dashboard.
    Returns the in-memory exporter (or None).
    """
    global _CONFIGURED, _MEMORY, _MODE
    if _CONFIGURED:
        return _MEMORY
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
        _MODE = "azure"
    else:
        provider = TracerProvider(resource=Resource.create({"service.name": "q-radar"}))
        trace.set_tracer_provider(provider)
        _MODE = "local"
    if capture_local and hasattr(provider, "add_span_processor"):
        _MEMORY = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(_MEMORY))
    _CONFIGURED = True
    return _MEMORY


def tracing_mode() -> str | None:
    return _MODE


def flush():
    if _otel_trace is None:
        return
    provider = _otel_trace.get_tracer_provider()
    if hasattr(provider, "force_flush"):
        provider.force_flush()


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


def claim_trail(spans: list[dict], claim_id: str) -> dict | None:
    """Follow a claim span to the tool-call span that produced it and the agent span around that call."""
    by_id = {s["span_id"]: s for s in spans}
    claim = next(
        (s for s in spans if s["name"] == "qradar.claim" and s["attributes"].get("qradar.claim_id") == claim_id), None
    )
    if claim is None:
        return None
    call_id = claim["attributes"].get("qradar.claim.call_id")
    tool = next(
        (s for s in spans if s["name"].startswith("qradar.tool.") and s["attributes"].get("qradar.call_id") == call_id),
        None,
    )
    agent, cursor = None, tool
    while cursor is not None and cursor.get("parent_id"):
        cursor = by_id.get(cursor["parent_id"])
        if cursor and (cursor["name"].startswith("qradar.agent.") or cursor["name"] == "qradar.iteration"):
            agent = cursor
            break
    return {"claim": claim, "tool": tool, "agent": agent}
