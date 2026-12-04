# 📡 Scenario: Q-Radar — marktradar voor IT-expertise (Qualogy)

## Achtergrond

Qualogy moet expertise in huis hebben die aansluit op wat de markt vraagt. Vacatures, inhuuropdrachten en
technologische ontwikkelingen handmatig volgen kost veel tijd, en groeikansen zie je daardoor vaak te laat.

**Q-Radar** is een multi-agentsysteem dat zelfstandig marktonderzoek doet naar de Nederlandse IT-arbeids- en
consultancymarkt. Het adviseert over **werving, opleiding en investeringen in expertise**. Q-Radar kijkt naar
toekomstige personeelsbehoefte en commerciële kansen, **niet** naar het koppelen van kandidaten aan vacatures.

Q-Radar onderscheidt zich op **aantoonbare betrouwbaarheid**, niet op "multi-agent":

- Getallen komen uit Python-tools of uit `assumptions.json`, nooit uit het LLM. Elke claim heeft bron-ID's en
  wordt bij validatie **herberekend**.
- Validatie in twee lagen (code en LLM-oordeel) met een **feedbackloop** van maximaal 2 iteraties.
- Elke bewering in het advies is in de trace terug te volgen tot de **toolaanroep** die het getal maakte.
- Een evaluatie met harde metrics en een **single-agent-baseline**.

## Missie

Bouw een agentsysteem dat:

1. **Verzamelt**: vacatures en inhuuropdrachten (apart), met cache en offline-fallback.
2. **Analyseert**: vraag, groei en skills volgens een vaste taxonomie, met onzekerheidsmarge.
3. **Rekent**: indicatieve marges op basis van transparante, aanpasbare aannames.
4. **Valideert**: bronnen, getallen, steekproef, duplicaten, injecties. Niet betrouwbaar? Dan aanvullend onderzoek.
5. **Adviseert**: werven, bijscholen of monitoren, elk advies met bronverwijzing. Een mens keurt goed.

## Architectuur: 1 orchestrator + 5 specialisten

```mermaid
flowchart TD
    U[Gebruiker: Start marktonderzoek] --> O[Orchestrator<br/>Python-hoofdstroom + LLM-beslissing over aanvullend onderzoek]
    O --> R[Market Research Agent<br/>search_vacancies · search_tenders · dedupe]
    R --> T[Trend Analysis Agent<br/>get_unclassified · submit_classifications · compute_demand_stats]
    R --> F[Financial Agent<br/>estimate_margin + assumptions.json]
    T --> V[Validation Agent<br/>laag 1: code · laag 2: LLM-oordeel]
    F --> V
    V -->|niet betrouwbaar, max. 2x| O
    V -->|betrouwbaar| S[Strategy Agent<br/>advies met claim- en bron-ID's]
    S --> P[Post-check: getallen en bronnen per advies]
    P --> D[Dashboard: mens keurt goed]
```

| Agent | Tools (deterministisch, Python) | Output (JSON) |
|---|---|---|
| Orchestrator | Python voor de hoofdstroom; LLM alleen voor "aanvullend onderzoek nodig, en waarover?" | `{next_steps[], extra_research[]}` |
| Market Research Agent | `search_vacancies`, `search_tenders`, `dedupe` | `{queries_used[], sources[], coverage_notes}`; records blijven in de run-store |
| Trend Analysis Agent | `get_unclassified`, `submit_classifications`, `compute_demand_stats` (pandas) | `{interpretation[{text, claim_refs}], uncertainty_notes}` + claims uit de tool |
| Financial Agent | `estimate_margin` + `assumptions.json` | scenario's laag/basis/hoog, label **indicatief/aanname** |
| Validation Agent | laag 1 in code (`validate_layer1`), laag 2 LLM | `{pass, issues[], needs_more_research[]}` |
| Strategy Agent | geen tools; daarna deterministische post-check (`validate_advice`) | `{recommendations[], rationale, sources[], confidence}` |

**Waarom de orchestrator deterministisch is:** zo is de demo herhaalbaar en evalueerbaar. De adaptiviteit zit
in één afgebakende LLM-beslissing: welk aanvullend onderzoek, binnen een door code afgedwongen budget en lijst
van opties. **Trend ∥ Financial** draaien parallel (threads, met trace-contextpropagatie).

**Afwijking van de template, met reden:** de records gaan niet via het LLM. `search_*` slaat ze op in een
run-store en geeft alleen aantallen en ID's terug. Dat is goedkoper (minder tokens), voorkomt verzonnen records
en zorgt dat persoonsgegevens en injectieteksten het model niet bereiken.

## Ontwerpregels en waar ze in de code zitten

| Regel | Implementatie |
|---|---|
| Geen verzonnen cijfers, elke bewering een `source_id` | `tools.build_claims`, `validate_layer1` (herberekent elke claim), `ungrounded_numbers` (getallen in LLM-tekst moeten uit de aangehaalde claims komen) |
| Rekenwerk alleen in Python | `demand_stats` (pandas), `estimate_margin`; het LLM rekent niets |
| Vaste taxonomie (16 rollen, 44 skills) | `challenge-1-build/data/taxonomy.json`; `submit_classifications` weigert ID's buiten de lijst |
| Vacatures en inhuuropdrachten apart | aparte datasets, stats en claims; een `dataset` buiten die twee faalt (`mixed_datasets`) |
| Trend alleen bij ≥ N datapunten (N=30, instelbaar) | `analysis.min_trend_n`; anders claim met status "onvoldoende data" |
| Ontdubbelen vóór analyse (fuzzy), duplicaatratio zichtbaar | `dedupe_records`: titel + bedrijf + locatie + datum, met senioriteit- en rol-guard |
| Bias: recruiters, evergreen, skill-opsommingen | wegingen in `assumptions.json`; skill-lijsten > 10 tellen niet mee; bias-notities in dashboard |
| Onzekerheidsmarge | 95%-BI op aandeel en op groei (log-ratio); label laag/middel/hoog |
| Validatie in twee lagen | `validate_layer1` (code) + Validation Agent (LLM, kan laag 1 niet overrulen) |
| Prompt-injectie | `neutralize_injection` bij inname; record uitgesloten; prompts behandelen data als data |
| Privacy/AVG | `strip_pii` (e-mail, telefoon, namen, profiel-URL's) bij inname; handmatig gecontroleerd op alle 907 mock-records (e-mail, telefoon, profiel-URL's), plus unit tests op voorbeeldzinnen |
| Human-in-the-loop | goedkeuren/afwijzen met reden in het dashboard; niets wordt automatisch uitgevoerd |
| Geen scraping | alleen API's (Adzuna-code klaar, TenderNed nog te verifiëren); `check_sources.py` |
| Cache en offline-fallback | live → cache → mock; mock/cache duidelijk gelabeld in de UI |
| Max. tool-calls en iteraties; tokens en latency loggen | `QRADAR_MAX_TOOL_CALLS`, `max_tool_rounds`, `max_iterations=2`; metrics per agent in het rapport |

## Challenges (zelfde nummering en bestandsnamen als `factory/`)

| # | Challenge | Wat je doet | Bestanden |
|---|---|---|---|
| 0 | [Setup](./challenge-0-setup/README.md) | Foundry, model en App Insights uitrollen | `deploy.sh`, `.env.template` |
| 1 | [Build Agents](./challenge-1-build/README.md) | Market Research + Trend Analysis Agent op mock-data | `agents.py`, `qradar_core/`, `data/` |
| 2 | [Monitor](./challenge-2-monitor/README.md) | Volledige Q-Radar-run traceren: bewering → toolaanroep | `monitor.py` |
| 3 | [Evaluate](./challenge-3-evaluate/README.md) | Harde metrics + LLM-judge + baseline; portal-evaluatie | `evaluate.py`, `eval_portal.jsonl` |
| 4 | [Production Workflow](./challenge-4-deploy/README.md) | Volledige orkestratie + lineaire portal-workflow | `pipeline.py`, `deploy.py`, `evaluation_dataset.json` |
| — | Dashboard | Streamlit-app voor de demo | `app/dashboard.py` |

## Repository-overzicht: wat staat waar

| Map | Wat |
|---|---|
| `qradar/` | Het project: de pipeline, de agents, evaluatie, het dashboard en de tests |
| `qradar/challenge-1-build/qradar_core/` | De deterministische kern (tools, claims, validatie). Geen Azure, geen LLM |
| `qradar/challenge-4-deploy/pipeline.py` | De Q-Radar-run (`QRadarRun`, `run_qradar`): de **enige** implementatie van de stroom |
| `qradar-workflow/` | Q-Radar als visuele workflow in de Agent Framework DevUI, plus het slogan-voorbeeldproject van de template |
| `qradar/reports/`, `qradar/research_notes/` | Onderzoeksnotities over databronnen; geen code |
| `factory/`, `claims/`, `callcenter/` | De template-scenario's, ongewijzigd |

**Meerdere workflows?** Er is één pipeline met drie manieren om hem te bekijken of te starten. `run_qradar()` (CLI, dashboard, evaluatie) en de DevUI-graaf roepen dezelfde stappen aan. De lineaire portal-workflow (Part B) is een aparte, vereenvoudigde variant in Foundry, optioneel en mogelijk uitgefaseerd.

## Snelstart

```bash
# vanuit de repo-root
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r qradar/requirements.txt

# 1. Alles offline (geen Azure, geen kosten): deterministische agents op mock-data
python qradar/challenge-1-build/agents.py --offline
python qradar/challenge-4-deploy/deploy.py --offline --inject-error
python qradar/challenge-2-monitor/monitor.py --local
python qradar/challenge-3-evaluate/evaluate.py --offline
pytest qradar/tests -q
ruff check qradar                  # lint (configuratie in qradar/pyproject.toml)
streamlit run qradar/app/dashboard.py

# 2. Met Microsoft Foundry: eerst challenge 0 (maakt Azure-resources aan, kost geld)
bash qradar/challenge-0-setup/deploy.sh      # schrijft qradar/.env
#    → verhoog daarna de TPM-capaciteit van de modeldeployment (zie challenge 0)
python qradar/challenge-4-deploy/deploy.py   # maakt de qradar-* agents en draait alles in Foundry
```

> [!IMPORTANT]
> **Twee dingen om te weten vóór een Foundry-run:**
> 1. **Quota.** `deploy.sh` (kopie van de template) rolt `gpt-5.4` uit met capaciteit 10, wat bij GlobalStandard
>    neerkomt op ongeveer 10K tokens per minuut. Q-Radar doet per run tientallen modelcalls met grotere payloads.
>    Verhoog de capaciteit daarom eerst (zie [challenge 0](./challenge-0-setup/README.md#capaciteit-tpm-verhogen)),
>    anders krijg je 429-fouten. De SDK-client probeert eerst opnieuw (`max_retries=6`); lukt het daarna nog niet,
>    dan valt die ene stap terug op de deterministische variant, met een waarschuwing in het rapport. Bij te
>    weinig capaciteit is je run dan grotendeels offline.
> 2. **Portal-workflows zijn uitgefaseerd.** Volgens de docstring van `WorkflowAgentDefinition` in de
>    geïnstalleerde SDK is Microsoft Foundry per **1 december 2026** gestopt met workflows (niet in de portal
>    geverifieerd). Voor nieuwe workflows
>    verwijst de SDK naar Microsoft Agent Framework
>    ([migratiegids](https://learn.microsoft.com/azure/foundry/agents/concepts/workflow#migration-guide)).
>    Part B van challenge 4 (de lineaire portal-workflow) kan daardoor falen. Dat is niet in de portal
>    geverifieerd. Part A, de volledige Python-orkestratie, is Q-Radar zelf en heeft hier geen last van.

**Backend-keuze:** `QRADAR_BACKEND=auto` gebruikt Foundry zodra `PROJECT_CONNECTION_STRING` in `.env` staat,
anders offline. Offline draaien dezelfde tools en dezelfde validatie, maar zijn de LLM-beslissingen vervangen door
regels. Dat is bedoeld als fallback en testmodus, niet als vervanging van de agents. Faalt een Foundry-agent of
geeft die ongeldige JSON, dan valt alleen díe stap terug op de deterministische variant en komt er een
waarschuwing in het rapport (`QRADAR_OFFLINE_FALLBACK=true`).

## Demo-script (3 minuten)

| Tijd | Wat | Waar |
|---|---|---|
| 0:00–0:30 | Probleem en doel: "Welke expertise vraagt de markt? Handmatig kost dat **[gemeten tijd]**." | Dashboard-header |
| 0:30–1:45 | Live run met **Demo: bouw bewust een fout in** aan. Toon de voortgang per agent, de 3 iteraties (aanvullend onderzoek), de grafiek vraag-index × onzekerheid, de marges met schuifjes en de aanbevelingen. | Dashboard |
| 1:45–2:20 | Vertrouwen: banner "Demo-fout gevangen". Tab **Trace**: claim → `compute_demand_stats` (call-ID, agent, args) → bronnen. Daarna een advies goedkeuren mét reden. | Tabs Aanbevelingen en Trace |
| 2:20–2:45 | Evaluatietabel: Q-Radar vs. single-agent-baseline (bronnen, getallen, aanvallen) | [challenge-3 README](./challenge-3-evaluate/README.md) |
| 2:45–3:00 | Route naar product: live Adzuna/TenderNed, wekelijkse run als Container Apps Job, interne skills-data | Slide |

**Fallback:** werkt het netwerk of Foundry niet, kies dan backend `offline` en databron `mock`. De run duurt dan
ongeveer 1 seconde. Via **Laad laatste opgeslagen run** heb je ook altijd een eerder resultaat bij de hand.

## Pitch-checklist

**Innovation**
- [ ] Agents controleren elkaar: Validation (code + LLM) stuurt via de Orchestrator aanvullend onderzoek aan (max. 2×).
- [ ] Het LLM rekent nooit: elke claim wordt herberekend en elk advies doorloopt een getallen- en bronnencheck.
- [ ] Elke bewering is in Application Insights terug te volgen tot de toolaanroep.

**Usability**
- [ ] Eén knop, live voortgang per agent, onzekerheid en bronnen per advies, aannames als schuifjes.
- [ ] Mock/cache-data en "indicatief/aanname" zijn altijd zichtbaar gelabeld.
- [ ] Goedkeuren of afwijzen met reden: de mens beslist.

**Impact**
- [ ] Tijdwinst: alleen het **gemeten** cijfer noemen (handmatig bij een collega gemeten vs. de runtijd).
- [ ] Kwaliteit: evaluatietabel met baseline, met eerlijke vermelding van wat nog niet gemeten is.
- [ ] Route naar product en hergebruik (periodieke monitoring, interne skill-gap).

**Bias en Responsible AI (één zin in de pitch)**
- [ ] "Vacatures zijn geen marktvraag: we ontdubbelen, wegen recruiter- en evergreen-vacatures, tonen onzekerheid,
  verwijderen persoonsgegevens, negeren instructies in vacatureteksten en laten elk advies door een mens goedkeuren."

## Succesmetrics

| Metric | Status |
|---|---|
| Tijdwinst | **Nog te meten.** Laat een collega hetzelfde onderzoek handmatig doen (zelfde rollen, zelfde vraag), noteer de minuten en leg ze vast in het dashboard (tab Impact). Doelwaarde: [N minuten vs. M uur], in te vullen na de meting. |
| Classificatie-accuraatheid, % claims met geldige bron, vergelijking met baseline | Zie [challenge-3 README](./challenge-3-evaluate/README.md). Offline gemeten; de baseline en de LLM-judge vereisen Foundry. |

## Teamplanning (5 personen, ca. een dag)

| Rol | Taken | Startpunt |
|---|---|---|
| A: Data/tools | bronnencheck (`check_sources.py --live`), Adzuna/TenderNed-koppeling, cache, unit tests | `challenge-1-build/qradar_core/`, `check_sources.py`, `tests/` |
| B: Agents/orkestratie | prompts, `create_version`, tool-loop, parallelle tak, feedbackloop | `agents.py`, `agent_output.py`, `challenge-4-deploy/pipeline.py` |
| C: Evaluatie | handlabels nakijken, `evaluate.py` in Foundry, judge-oordelen handmatig checken | `challenge-3-evaluate/` |
| D: Dashboard | Streamlit, voortgang, schuifjes, goedkeuringsknop | `app/dashboard.py` |
| E: Pitch/risico | demo-script, handmatige tijd meten, bronnen- en ethiekverhaal | deze README |

Uur 0–1: setup en bronnencheck · 1–4: tools en de eerste end-to-end-run in Foundry · 4–6: tracing en eerste
evaluatie · 6–8: dashboard en verbeteren op basis van de evaluatie · 8–9: demo-repetitie. **Features bevriezen na uur 6.**

## Wat is geverifieerd en wat niet

**Geverifieerd (lokaal, offline-backend, mock-data):** alle scripts draaien end-to-end. De feedbackloop vangt
de ingebouwde fout in iteratie 0. alle tests slagen (`pytest qradar/tests -q`; het aantal staat in de pytest-uitvoer), waaronder de
Foundry-function-call-loop met een **nep**-OpenAI-client. Persoonsgegevens (e-mail, telefoon, profiel-URL's) zijn
handmatig gecontroleerd op alle 907 mock-records; dat is geen onderdeel van pytest. Het dashboard is met
Streamlit AppTest met de hand headless gedraaid zonder fouten (ook geen onderdeel van pytest). De dataviz-kleuren
zijn gecontroleerd met een externe validator voor licht en donker thema, die niet in deze repo zit.

**Niet geverifieerd:**
- Elke call naar Microsoft Foundry: agents aanmaken, de tool-loop tegen de echte service, ondersteuning van de
  JSON-modus, de workflow-YAML met 4 agents en background-polling.
- KQL in Application Insights.
- Adzuna: velden, NL-dekking, salarissen en voorwaarden.
- TenderNed: API, voorwaarden en CPV-filter. De CPV-codes in de mock-data zijn illustratief.
- De tarieven en salarissen in `assumptions.json` zijn **placeholders**.
- De handlabels in de evaluatieset zijn niet door een mens nagekeken.
- De tijdwinst is niet gemeten.

## Uitbreidingen (na de MVP)

- **Microsoft Agent Framework:** de Python-orkestratie (`run_qradar`) is één-op-één te vertalen naar een
  Agent Framework-workflow met fan-out/fan-in (Trend ∥ Financial) en een lus met maximum. Dit is ook de route
  die de SDK noemt nu portal-workflows worden uitgefaseerd (zie hierboven). Bewust niet in de eerste ronde: de
  template gebruikt `azure-ai-projects`, en de Agent Framework-API is in dit project niet geverifieerd.
- **Container Apps Job:** wekelijkse run (cron) die `runs/latest.json` ververst; het dashboard als Container App.
- **Interne Qualogy-data:** beschikbare skills en bezetting, voor een echte skill-gap-analyse (alleen met
  toestemming en dataminimalisatie).
- **Meer bronnen** via toegestane API's: CBS/UWV als macro-context, inhuurplatforms met open data.
