# Challenge 2: Monitor with Application Insights

Tijd: ~20 minuten

## Doel

Aan het eind van deze challenge heb je:

- ✅ GenAI-tracing aan voor een **volledige Q-Radar-run** (orchestrator + 5 specialisten), niet voor één testagent
- ✅ Elke tool-call, elke claim en elk advies als span in Application Insights
- ✅ De demo **"bewering → toolaanroep"**: van een getal in het advies terug naar de tool-call die het berekende

## Waarom dit onze betrouwbaarheidsdemo is

Een advies als *"Werf AI Engineers: aandeel steeg 55,5%"* is alleen te vertrouwen als je kunt laten zien waar
55,5 vandaan komt. Q-Radar legt die keten vast in de trace:

```
qradar.run
└─ qradar.iteration (2)
   ├─ qradar.agent.trend                      ← Trend Analysis Agent (Foundry: + GenAI-spans van het model)
   │  └─ qradar.tool.compute_demand_stats     ← qradar.call_id = TC-0089, args = {"dataset": "vacancies"}
   └─ ...
qradar.claim                                  ← qradar.claim_id = C-VAC-ai_engineer-growth
                                                 qradar.claim.call_id = TC-0089  ──► de tool-span hierboven
                                                 qradar.claim.source_ids = S-VAC-role.ai_engineer, V-0019, …
qradar.recommendation                         ← R1, claim_refs = [C-VAC-ai_engineer-growth, …]
```

| Span | Belangrijkste attributen |
|---|---|
| `qradar.run` | `qradar.run_id`, `qradar.backend`, `qradar.data_mode`, `qradar.validation.pass`, `qradar.demo.injected_error` |
| `qradar.iteration` | `qradar.iteration` (0, 1, 2) |
| `qradar.agent.<key>` | `gen_ai.agent.name`, `qradar.latency_s`, `gen_ai.usage.input_tokens/output_tokens`, `qradar.fallback_used` |
| `qradar.tool.<naam>` | `qradar.call_id`, `qradar.agent`, `qradar.tool.args`, `qradar.tool.result`, `qradar.tool.duration_ms` |
| `qradar.validation.layer1` / `.advice` | aantal claims, fouten, aanvullend onderzoek |
| `qradar.claim` | `qradar.claim_id`, `.text`, `.value`, `.source_ids`, `.tool`, **`.call_id`**, `.validated` |
| `qradar.recommendation` | `.id`, `.action`, `.text`, `.claim_refs`, `.source_ids` |

In Foundry-modus voegt `AIProjectInstrumentor` daar de GenAI-spans van elke `responses.create` aan toe:
prompt, completion en tokens. Daarmee zie je ook wat het model "zag".

## Uitvoeren

```bash
cd qradar/challenge-2-monitor
python monitor.py --local --inject-error   # zonder Azure: spans lokaal naar traces/<run_id>.json
python monitor.py --inject-error           # met Foundry + Application Insights (na challenge 0)
```

Net als in de template worden de omgevingsvariabelen geladen **vóór** de import van `azure.ai.projects`.
Daarna volgen `AIProjectInstrumentor().instrument()` en `configure_azure_monitor(...)`. Het script toont
voor de eerste aanbeveling de keten claim → tool-call → agent-span → bronnen. Die output is lokaal
geverifieerd: 285 spans per run, waarvan 101 tool-spans en 156 claim-spans.

### Foundry-portal

1. [Foundry-portal](https://ai.azure.com/nextgen) → `qradar-project` → bijvoorbeeld `qradar-trend-analysis-agent` → **Traces**.
2. Open een run: je ziet de modelcalls en de function calls (`compute_demand_stats`, …) met in- en output.
3. **Monitor**-tab: runs, tokens en geschatte kosten per agent.

### Application Insights (KQL)

**Investigate → Logs.** `monitor.py` print deze query met de trace-ID van je run ingevuld. Custom spans van
OpenTelemetry komen in de tabel `dependencies`. Deze query is **niet** getest tegen een live workspace:
controleer de kolomnamen bij de eerste run.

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

**Agents (preview)**-dashboard: agentruns, tool-calls (fouten, duur) en tokenverbruik per model.

## Succescriteria

- [ ] `monitor.py` draait en toont de keten claim → tool-call voor een aanbeveling
- [ ] In de Foundry-portal zie je de Q-Radar-agents met hun function calls
- [ ] In Application Insights vind je bij een `qradar.claim` de `qradar.tool.*`-span met hetzelfde `call_id`
- [ ] Met `--inject-error` zie je in iteratie 0 de validatiefouten en in iteratie 1 de herberekening
- [ ] Je kunt uitleggen waar je kijkt als een agent zich vreemd gedraagt (fallback, tool-fout, tokens)
