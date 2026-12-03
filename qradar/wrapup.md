# 🎉 Lab Complete — Q-Radar (Qualogy)

Je hebt een multi-agentsysteem gebouwd, geïnstrumenteerd, geëvalueerd en georkestreerd dat marktonderzoek doet
en elke bewering kan onderbouwen.

---

## Recap

| # | Challenge | Wat je hebt gebouwd |
|---|-----------|---------------------|
| 0 | **Setup** | Foundry-resource, project `qradar-project`, `gpt-5.4`, Log Analytics en Application Insights via `deploy.sh` |
| 1 | **Build Agents** | Market Research Agent en Trend Analysis Agent met deterministische tools, een vaste taxonomie en een synthetische dataset met echte datakwaliteitsproblemen |
| 2 | **Monitor** | Tracing van een volledige run: elke claim is via `call_id` te herleiden tot de toolaanroep die het getal maakte |
| 3 | **Evaluate** | Harde metrics, LLM-judge met eigen rubric, single-agent-baseline, en Coherence/Fluency in de portal |
| 4 | **Production Workflow** | 1 orchestrator + 5 specialisten in Python (parallel, feedbackloop, post-check) en een poging tot een lineaire portal-workflow (kan door de uitfasering falen) |
| — | **Dashboard** | Streamlit: start, live voortgang, onzekerheid, aannames als schuifjes, bronnen, goedkeuren met reden |

### Wat je hebt geoefend

- Agents ontwerpen met afgebakende rollen, en het LLM níet laten rekenen
- Grounding via tools en claims met bron-ID's, en validatie door herberekening
- Een feedbackloop met budget en maximum, die herhaalbaar en evalueerbaar blijft
- Distributed tracing met OpenTelemetry, tot op het niveau van één bewering
- Evaluatie die meet wat ertoe doet: correctheid, bronnen en robuustheid tegen aanvallen, vergeleken met een baseline
- Responsible AI in de praktijk: PII-stripping, injectie-neutralisatie, biascorrectie en human-in-the-loop

---

## Volgende stappen

- **Echte data:** Adzuna-sleutels in `.env`, `check_sources.py --live`, daarna `QRADAR_DATA_MODE=live`.
  TenderNed pas koppelen na controle van de API en de voorwaarden.
- **Handmatige tijd meten** bij een collega, en vastleggen in het dashboard (tab Impact).
- **Handlabels laten nakijken** en de evaluatieset uitbreiden met echte vacatureteksten.
- **Periodieke monitoring:** een wekelijkse Container Apps Job die trends over meerdere runs vergelijkt.
- **Interne skill-gap:** beschikbare expertise naast de marktvraag (alleen met toestemming en dataminimalisatie).

---

## Azure-resources opruimen

> **Belangrijk:** de resources uit challenge 0 kosten geld zolang ze bestaan.

Wat wordt verwijderd: de resource group `foundry-hackathon-rg-<suffix>` met de Foundry-resource en het
project (inclusief alle `qradar-*` agents), de modeldeployment, Log Analytics en Application Insights.

### Optie 1 — Script

```bash
bash qradar/cleanup.sh
```

Het script leest `qradar/.env` (dat bestand schrijft `deploy.sh`) en vraagt om bevestiging.

### Optie 2 — Azure Portal

1. [portal.azure.com](https://portal.azure.com) → **Resource groups**
2. Open `foundry-hackathon-rg-<suffix>` → **Delete resource group**

### Optie 3 — Azure CLI

```bash
az group delete --name foundry-hackathon-rg-<suffix> --yes --no-wait
```
