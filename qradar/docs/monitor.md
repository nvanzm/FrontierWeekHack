# Monitor: from a statement to a tool call

A recommendation such as "Hire AI Engineers: share rose 55.5%" is only trustworthy if you can show where 55.5 comes
from. Every Q-Radar run is one OpenTelemetry trace that records that chain.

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
cd qradar/backend
python -m cli.monitor --local --inject-error   # no Azure: spans go to backend/traces/<run_id>.json
python -m cli.monitor --inject-error           # Foundry + Application Insights (needs setup.md)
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
