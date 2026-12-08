# 🎉 Lab Complete — Q-Radar (Qualogy)

You have built, instrumented, evaluated and orchestrated a multi-agent system that does market research
and can back up every statement it makes.

---

## Recap

| # | Challenge | What you built |
|---|-----------|---------------------|
| 0 | **Setup** | Foundry resource, project `qradar-project`, `gpt-5.4`, Log Analytics and Application Insights via `deploy.sh` |
| 1 | **Build Agents** | Market Research Agent and Trend Analysis Agent with deterministic tools, a fixed taxonomy and a synthetic dataset with real data-quality problems |
| 2 | **Monitor** | Tracing of a full run: every claim can be traced via `call_id` to the tool call that produced the number |
| 3 | **Evaluate** | Hard metrics, LLM judge with its own rubric, single-agent baseline, and Coherence/Fluency in the portal |
| 4 | **Production Workflow** | 7 steps in Python, 4 of them LLM agents (feedback loop, post-check); collection and margins run as code after we measured what each agent contributed, and an attempt at a linear portal workflow (may fail because of the phase-out) |
| — | **Dashboard** | Streamlit: start, live progress, uncertainty, assumptions as sliders, sources, approve with a reason |

### What you practised

- Designing agents with bounded roles, and *not* letting the LLM calculate
- Grounding via tools and claims with source IDs, and validation by recalculation
- A feedback loop with a budget and a maximum, which stays repeatable and evaluable
- Distributed tracing with OpenTelemetry, down to the level of a single statement
- Evaluation that measures what matters: correctness, sources and robustness against attacks, compared with a baseline
- Responsible AI in practice: PII stripping, injection neutralisation, bias correction and human-in-the-loop

---

## Next steps

- **Real data:** Adzuna keys in `.env`, `check_sources.py --live`, then `QRADAR_DATA_MODE=live`.
  Only connect TenderNed after checking the API and the terms.
- **Measure the manual time** with a colleague, and record it in the dashboard (Impact tab).
- **Have the hand labels reviewed** and extend the evaluation set with real vacancy texts.
- **Periodic monitoring:** a weekly Container Apps Job that compares trends across multiple runs.
- **Internal skill gap:** available expertise next to market demand (only with permission and data minimisation).

---

## Clean up Azure resources

> **Important:** the resources from challenge 0 cost money for as long as they exist.

What is deleted: the resource group `foundry-hackathon-rg-<suffix>` with the Foundry resource and the
project (including all `qradar-*` agents), the model deployment, Log Analytics and Application Insights.

### Option 1 — Script

```bash
bash qradar/cleanup.sh
```

The script reads `qradar/.env` (that file is written by `deploy.sh`) and asks for confirmation.

### Option 2 — Azure Portal

1. [portal.azure.com](https://portal.azure.com) → **Resource groups**
2. Open `foundry-hackathon-rg-<suffix>` → **Delete resource group**

### Option 3 — Azure CLI

```bash
az group delete --name foundry-hackathon-rg-<suffix> --yes --no-wait
```
