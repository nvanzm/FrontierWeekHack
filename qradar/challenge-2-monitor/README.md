# Challenge 2: Monitor with Application Insights

Time: ~20 minutes

## Goal

By the end of this challenge you have:

- ✅ GenAI tracing on for a **full Q-Radar run** (orchestrator + 5 specialists), not for a single test agent
- ✅ Every tool call, every claim and every recommendation as a span in Application Insights
- ✅ The **"statement → tool call"** demo: from a number in the advice back to the tool call that calculated it

## Why this is our reliability demo

A recommendation like *"Hire AI Engineers: share rose 55.5%"* can only be trusted if you can show where
55.5 comes from. Q-Radar records that chain in the trace:

```
qradar.run
└─ qradar.iteration (2)
   ├─ qradar.agent.trend                      ← Trend Analysis Agent (Foundry: + GenAI spans of the model)
   │  └─ qradar.tool.compute_demand_stats     ← qradar.call_id = TC-0089, args = {"dataset": "vacancies"}
   └─ ...
qradar.claim                                  ← qradar.claim_id = C-VAC-ai_engineer-growth
                                                 qradar.claim.call_id = TC-0089  ──► the tool span above
                                                 qradar.claim.source_ids = S-VAC-role.ai_engineer, V-0019, …
qradar.recommendation                         ← R1, claim_refs = [C-VAC-ai_engineer-growth, …]
```

| Span | Main attributes |
|---|---|
| `qradar.run` | `qradar.run_id`, `qradar.backend`, `qradar.data_mode`, `qradar.validation.pass`, `qradar.demo.injected_error` |
| `qradar.iteration` | `qradar.iteration` (0, 1, 2) |
| `qradar.agent.<key>` | `gen_ai.agent.name`, `qradar.latency_s`, `gen_ai.usage.input_tokens/output_tokens`, `qradar.fallback_used` |
| `qradar.tool.<name>` | `qradar.call_id`, `qradar.agent`, `qradar.tool.args`, `qradar.tool.result`, `qradar.tool.duration_ms` |
| `qradar.validation.layer1` / `.advice` | number of claims, errors, additional research |
| `qradar.claim` | `qradar.claim_id`, `.text`, `.value`, `.source_ids`, `.tool`, **`.call_id`**, `.validated` |
| `qradar.recommendation` | `.id`, `.action`, `.text`, `.claim_refs`, `.source_ids` |

In Foundry mode, `AIProjectInstrumentor` adds the GenAI spans of every `responses.create` to that:
prompt, completion and tokens. That way you also see what the model "saw".

## Run

```bash
cd qradar/challenge-2-monitor
python monitor.py --local --inject-error   # without Azure: spans locally to traces/<run_id>.json
python monitor.py --inject-error           # with Foundry + Application Insights (after challenge 0)
```

As in the template, the environment variables are loaded **before** `azure.ai.projects` is imported.
`AIProjectInstrumentor().instrument()` and `configure_azure_monitor(...)` follow. For the first recommendation
the script shows the chain claim → tool call → agent span → sources. That output was verified locally:
285 spans per run, of which 101 tool spans and 156 claim spans.

### Foundry portal

1. [Foundry portal](https://ai.azure.com/nextgen) → `qradar-project` → for example `qradar-trend-analysis-agent` → **Traces**.
2. Open a run: you see the model calls and the function calls (`compute_demand_stats`, …) with input and output.
3. **Monitor** tab: runs, tokens and estimated cost per agent.

### Application Insights (KQL)

**Investigate → Logs.** `monitor.py` prints this query with the trace ID of your run filled in. Custom spans from
OpenTelemetry end up in the `dependencies` table. This query has **not** been tested against a live workspace:
check the column names on the first run.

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

**Agents (preview)** dashboard: agent runs, tool calls (errors, duration) and token usage per model.

## Success criteria

- [ ] `monitor.py` runs and shows the chain claim → tool call for a recommendation
- [ ] In the Foundry portal you see the Q-Radar agents with their function calls
- [ ] In Application Insights, for a `qradar.claim` you find the `qradar.tool.*` span with the same `call_id`
- [ ] With `--inject-error` you see the validation errors in iteration 0 and the recalculation in iteration 1
- [ ] You can explain where you look when an agent behaves strangely (fallback, tool error, tokens)
