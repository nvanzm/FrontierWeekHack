# Challenge 4: Production Workflow

Tijd: ~20 minuten

Je zet de agents in als één proces: eerst de **volledige orkestratie in Python** (de echte Q-Radar), daarna
een **vereenvoudigde, lineaire workflow** in de Foundry-portal.

## Leerdoelen

- Persistente agents uitrollen (eenmalig aanmaken, nieuwe versie alleen bij gewijzigde prompt of tools)
- Een parallelle tak en een feedbackloop met maximum in Python orkestreren
- Het verschil begrijpen tussen wat de portal-workflow kan en wat Q-Radar nodig heeft
- Eén consolidatierapport (JSON) maken dat het dashboard en de evaluatie gebruiken

## Part A: volledige orkestratie (`pipeline.py`, gestart via `deploy.py`)

| Bestand | Inhoud |
|---|---|
| `pipeline.py` | De run zelf: de klasse `QRadarRun` (één methode per stap) en `run_qradar()` (de lus eromheen) |
| `portal_workflow.py` | Part B: de lineaire portal-workflow (optioneel, mogelijk uitgefaseerd) |
| `deploy.py` | De CLI: agents uitrollen, `run_qradar()` aanroepen, rapport tonen |

`QRadarRun` bestaat uit losse stappen, zodat een andere orkestrator ze kan aanroepen: de Agent Framework-workflow in
`qradar-workflow/` doet dat. Er is dus één implementatie van de logica.

```
ensure_agents_deployed()                      ← alle 6 agents (qradar-*), create_version bij een nieuwe hash
        │
run_qradar()
  ├─ iteratie 0: Market Research (alle 16 rollen, pagina 1, vacatures + inhuuropdrachten)
  │     └─ Trend Analysis ∥ Financial         ← ThreadPoolExecutor, trace-context gekopieerd
  │     └─ Validation: laag 1 (code) + laag 2 (LLM)
  │           niet betrouwbaar? → Orchestrator (LLM) kiest aanvullend onderzoek uit de opties
  ├─ iteratie 1 en 2: alleen het gekozen aanvullende onderzoek + opnieuw rekenen   (max. 2)
  ├─ Strategy (alleen gevalideerde claims) → post-check per advies → 1 herkansing met feedback
  └─ rapport-JSON → runs/<run_id>.json en runs/latest.json
```

**Feedbackloop:** laag 1 geeft `needs_more_research`. Dat zijn rollen met te weinig data (n < N) of met een
bron die nog niet is uitgeput. Daarnaast meldt laag 1 fouten (verkeerd getal, onbekende of ontbrekende bron).
De Orchestrator-agent kiest daaruit. Code dwingt af dat hij alleen bestaande opties kiest, binnen het budget
(`QRADAR_EXTRA_RESEARCH_BUDGET`). Na maximaal 2 iteraties gaat Q-Radar door met de claims die wél gevalideerd
zijn. Het vertrouwen wordt dan begrensd en dat is zichtbaar in het rapport.

```bash
cd qradar/challenge-4-deploy
python deploy.py --offline --inject-error       # zonder Azure
python deploy.py --inject-error                 # Foundry: Part A + Part B
python deploy.py --question "Waar moeten we in investeren?" --skip-workflow
```

Een Foundry-run heeft meer TPM (capaciteit) op de modeldeployment nodig dan de 10 uit de template; zie
[Capaciteit (TPM) verhogen](../challenge-0-setup/README.md#capaciteit-tpm-verhogen).

Verwachte uitvoer (offline, mock-data, met `--inject-error`):

```
Iteratie 0 : laag 1 niet akkoord (2 fouten, 16 rollen aanvullend)
Iteratie 1 : laag 1 niet akkoord (0 fouten, 5 rollen aanvullend)
Iteratie 2 : laag 1 akkoord
Demo-fout  : waarde GEVANGEN, ontbrekende bron GEVANGEN
R1 [werf] Werf AI Engineers: het aandeel in vacatures steeg 55,5% (95%-BI -3,3% tot 150,3%) …
R3 [schoon_bij] Schoon Data Scientists bij richting AI Engineer …
```

Bij synthetische data zegt deze uitkomst niets over de echte markt. Het brede betrouwbaarheidsinterval leidt
terecht tot "vertrouwen: laag".

## Part B: lineaire portal-workflow

> [!WARNING]
> **Portal-workflows zijn uitgefaseerd.** De docstring van `WorkflowAgentDefinition` in de geïnstalleerde SDK
> (`azure-ai-projects` 2.11.0) zegt dat Microsoft Foundry per **1 december 2026** is gestopt met workflows en
> verwijst voor nieuwe workflows naar **Microsoft Agent Framework**
> ([migratiegids](https://learn.microsoft.com/azure/foundry/agents/concepts/workflow#migration-guide)). Dit komt
> uit de SDK-docstring en is **niet geverifieerd in de portal**. Part B is daardoor mogelijk niet meer aan te maken
> of uit te voeren. `deploy.py` vangt een fout in Part B af, meldt die en gaat door: Part A is
> de volledige Q-Radar.

`create_workflow_agent()` maakt via de SDK een `WorkflowAgentDefinition` (YAML in hetzelfde formaat als de
template): **Research → Trend → Validation → Strategy → End**. `run_portal_workflow()` roept die aan met
`background=True` en pollt de status, met **alle data inline** in de prompt (de statistieken en een compacte selectie
van de gevalideerde claims van de laatste run: aantal, index en groei van vacatures, groei van inhuuropdrachten
en de basismarge; geen skill-claims) en de instructie om geen tools aan te roepen. Het pollen duurt maximaal
`QRADAR_WORKFLOW_POLL_S` seconden (standaard 240); de conversatie wordt pas verwijderd als de run klaar is.

### Zelf bouwen in de portal (optioneel)

1. **Build** → **Agents** → **Workflows** → **Create** → **Blank workflow**
2. Voeg vier agent-nodes toe in deze volgorde: `qradar-market-research-agent` → `qradar-trend-analysis-agent` →
   `qradar-validation-agent` → `qradar-strategy-agent` → **End**
3. **Save** als `qradar-linear-workflow-portal`
4. **Preview**: plak de tekst die `build_inline_query()` maakt. Haal die op met
   `python -c "import json,deploy; print(deploy.build_inline_query(json.load(open('runs/latest.json', encoding='utf-8'))))"`.
   Typ geen generieke prompt: dan probeert de eerste agent een tool aan te roepen en blijft de workflow hangen.
5. **Traces**: bekijk per stap de duur en de uitvoer.

### Volledige orkestratie vs. portal-workflow

| | Python-orkestratie (`run_qradar`) | Portal-workflow |
|---|---|---|
| Volgorde | Research → (Trend ∥ Financial) → Validation → loop → Strategy | Lineair: Research → Trend → Validation → Strategy |
| Tools | Ja: handmatige function-call-loop, alle tools | Nee: workflow-stappen kunnen geen function-call-loop afhandelen, dus data inline |
| Feedbackloop | Ja, max. 2 iteraties, budget afgedwongen in code | Nee |
| Financial Agent | Ja, parallel | Nee (marges staan als claims inline) |
| Validatie | Laag 1 in code + laag 2 LLM + post-check per advies | Alleen het LLM-oordeel van de Validation Agent |
| Herhaalbaar en evalueerbaar | Ja (deterministische hoofdstroom, rapport-JSON) | Beperkt |
| Gebruik | De echte Q-Radar, het dashboard, de evaluatie | Demo van Foundry-workflows en het portal-traceoverzicht |

## Productieopties (stretch, buiten de MVP)

- **Prompt-agents met versies** (wat je al hebt): elke `create_version` is een vaste versie die je op naam aanroept.
- **Azure Container Apps Job:** draai `python deploy.py --skip-workflow` wekelijks (cron) met
  `QRADAR_DATA_MODE=live`. Het rapport gaat naar blob storage en het dashboard leest `latest`.
- **Dashboard als Container App:** `streamlit run qradar/app/dashboard.py` met managed identity
  (`DefaultAzureCredential`).
- **CI-kwaliteitspoort:** `pytest qradar/tests` en `evaluate.py --offline` bij elke PR. Blokkeer de merge als
  "% claims met geldige bron" onder 100% zakt of als een aanvalscase faalt.
- **Microsoft Agent Framework:** dezelfde stroom als workflow met fan-out/fan-in en een lus met maximum.

## Succescriteria

- [ ] `deploy.py` draait end-to-end: iteraties → validatie → advies met post-check → rapport-JSON
- [ ] Met `--inject-error` vangt de validatie in iteratie 0 beide fouten, en is de laatste iteratie akkoord
- [ ] Alle zes `qradar-*` agents zijn zichtbaar in de Foundry-portal als persistente agents
- [ ] (Optioneel) De lineaire workflow is aangemaakt (SDK of portal) en getest met data inline. Dit kan falen
  omdat portal-workflows zijn uitgefaseerd; Part A is de echte Q-Radar
- [ ] Je kunt uitleggen waarom de volledige orkestratie in Python zit
