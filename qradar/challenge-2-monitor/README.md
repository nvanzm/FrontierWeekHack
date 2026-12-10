# Challenge 2: Monitor

One OpenTelemetry trace per run, from a sentence in the advice down to the tool call that produced its number.

## Objective

A recommendation such as "Hire AI Engineers: share rose 55.5%" is only trustworthy if you can show where 55.5 comes
from. Every Q-Radar run emits one trace in which that chain — recommendation -> claim -> tool call -> agent span ->
source records — is navigable, locally and in Application Insights.

## Success criteria

| # | Criterion | Evidence |
|---|---|---|
| 1 | A run is one trace with spans per iteration, agent, tool, claim and recommendation | [`qradar_core/telemetry.py`](../qradar_core/telemetry.py); the span table below |
| 2 | Every claim span carries the `call_id` of the tool call that computed it | `qradar.claim.call_id` in the attribute table; [`monitor.py`](./monitor.py) prints the chain |
| 3 | The chain is reconstructable without Azure | `python challenge-2-monitor/monitor.py --local` writes `traces/<run_id>.json` (git-ignored) and prints the chain |
| 4 | In Foundry mode the GenAI spans of every model call are attached | `AIProjectInstrumentor`; Foundry portal -> agent -> **Traces** |
| 5 | The program runs as a program, offline | asserted by [`tests/test_entrypoints.py`](../tests/test_entrypoints.py) |

## What we built

[monitor.py](./monitor.py) runs the pipeline with tracing on, then walks the finished report backwards from the first
recommendation to the records behind it and prints the chain. `--local` keeps everything on disk; without it the spans
go to Application Insights, and the program prints the Kusto query that joins claims to tool calls.

## Run it

```bash
cd qradar
python challenge-2-monitor/monitor.py --local --inject-error
```

## Deviation

The Application Insights query below has **not been run against a live workspace**; check the column names on the
first real run. Alerts and dashboards on top of the traces are not built — that was out of scope for the MVP, and the
per-run metrics the dashboard in [challenge 4](../challenge-4-deploy/README.md) shows come from the run report rather
than from App Insights.

---

## Reference

```
qradar.run
└─ qradar.iteration
   ├─ qradar.agent.trend                      <- Foundry: plus the GenAI spans of the model
   │  └─ qradar.tool.compute_demand_stats     <- qradar.call_id = TC-0089, args = {"dataset": "vacancies"}
   └─ ...
qradar.claim                                  <- claim_id = C-VAC-ai_engineer-growth
                                                 qradar.claim.call_id = TC-0089  --> the tool span above
qradar.recommendation                         <- R1, claim_refs = [C-VAC-ai_engineer-growth, ...]
```

| Span | Main attributes |
|---|---|
| `qradar.run` | run id, backend, data mode, validation result, whether an error was injected |
| `qradar.iteration` | iteration number (0 to 2) |
| `qradar.agent.<key>` | agent name, latency, input/output tokens, `qradar.fallback_used` |
| `qradar.tool.<name>` | `qradar.call_id`, calling agent, arguments, result, duration |
| `qradar.validation.layer1` / `.advice` | claims checked, errors, additional research |
| `qradar.claim` | claim id, text, value, source IDs, tool, **`call_id`**, validated |
| `qradar.recommendation` | id, action, text, claim refs, source IDs |

In Foundry mode `AIProjectInstrumentor` adds the GenAI spans of every model call (prompt, completion, tokens). An offline
run produces about 285 spans.

## Run

```bash
cd qradar
python challenge-2-monitor/monitor.py --local --inject-error   # no Azure: spans go to qradar/traces/<run_id>.json
python challenge-2-monitor/monitor.py --inject-error           # Foundry + App Insights (needs challenge 0)
```

The program prints, for the first recommendation, the chain claim -> tool call -> agent span -> sources. It loads `.env`
before importing `azure.ai.projects`, because tracing reads its environment at import time.

## Where to look in Azure

- **Foundry portal:** `qradar-project` -> an agent (for example `qradar-trend-analysis-agent`) -> **Traces** for model and
  function calls with input and output; **Monitor** for runs, tokens and estimated cost.
- **Application Insights -> Logs:** custom spans land in the `dependencies` table. `monitor.py` prints this query with your
  trace ID filled in. It has **not been tested against a live workspace**; check the column names on the first run.

```kusto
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
| project claim_id, tool, agent, args, tool_ms
```

Latency, tokens, tool calls, fallbacks, iterations and rejected advice are also in every run report
(`metrics.per_agent`). Alerts and dashboards on top of them are not built.
