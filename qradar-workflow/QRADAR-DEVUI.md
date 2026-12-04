# Q-Radar in de Agent Framework DevUI

Dit voegt de Q-Radar-pipeline toe als **Microsoft Agent Framework-workflow**, zodat je hem in de DevUI **visueel** ziet:
de nodes, de parallelle tak, de feedbackloop en het eindrapport. De slogan-voorbeelden (`main.py`,
`main_visualizer.py`) zijn niet aangepast.

| Bestand | Wat het doet |
|---|---|
| `src/agent-framework-workflows-responses/qradar_workflow.py` | Bouwt de workflow (`build_workflow()`): 7 nodes, edges en de eindrapportage |
| `src/agent-framework-workflows-responses/main_qradar_visualizer.py` | Start de DevUI met die workflow (zelfde opties als jouw `main_visualizer.py`) |
| `src/agent-framework-workflows-responses/tests/test_qradar_workflow.py` | 12 tests: structuur van de graaf en end-to-end runs |
| `src/agent-framework-workflows-responses/requirements-qradar-devui.txt` | Extra pakketten (pandas, devui, pytest) |
| `../../qradar/challenge-4-deploy/deploy.py` | **Gerefactord**: `run_qradar()` is nu opgebouwd uit losse stappen in de klasse `QRadarRun` |

## Starten

```bash
cd qradar-workflow/src/agent-framework-workflows-responses

uv sync --frozen
uv pip install --python .venv/Scripts/python.exe --prerelease=allow -r requirements-qradar-devui.txt

uv run --no-sync python main_qradar_visualizer.py        # opent http://127.0.0.1:8090
```

De token voor de DevUI komt uit `DEVUI_AUTH_TOKEN` in je `.env`, net als in `main_visualizer.py`.

Typ daarna in het invoerveld (**Configure & Run**):

| Invoer | Effect |
|---|---|
| `Start marktonderzoek` | Normale run: 2 feedback-iteraties |
| `Start marktonderzoek --inject-error` | Bouwt bewust een fout in; je ziet Validation die vangen en de lus draaien |
| `Start marktonderzoek vraag: Waar investeren we in?` | Geeft een vraag mee aan de Strategy Agent |

Wat je ziet: de nodes kleuren groen naarmate ze klaar zijn; de **Execution Timeline** toont `Run #3` bij
`market_research`, `financial` en `validation` als de lus drie keer is doorlopen; onderaan staat het eindrapport.

## De graaf

```mermaid
flowchart TD
  orchestrator_start --> market_research
  market_research --> trend_analysis
  market_research --> financial
  trend_analysis --> join((fan-in))
  financial --> join
  join --> validation
  validation -. niet betrouwbaar .-> orchestrator_decide
  validation -. betrouwbaar .-> strategy
  orchestrator_decide -. meer onderzoek .-> market_research
  orchestrator_decide -. niets meer te doen .-> strategy
```

| Node | Q-Radar-stap | Aanroep in `QRadarRun` |
|---|---|---|
| `orchestrator_start` | Orchestrator: run opzetten, zoekvragen voor alle 16 rollen | `begin()` |
| `market_research` | Market Research Agent (+ completeness guard) | `start_iteration()`, `research()` |
| `trend_analysis` | Trend Analysis Agent, **parallel met** `financial` | `run_trend()` |
| `financial` | Financial Agent | `run_financial()` |
| `validation` | Validation Agent: laag 1 (code) + laag 2 (LLM); wacht op beide takken (fan-in) | `collect()`, `validate()` |
| `orchestrator_decide` | De ene LLM-beslissing: is aanvullend onderzoek nodig, en waarover? | `decide()` |
| `strategy` | Strategy Agent + post-check; levert het rapport als workflow-uitvoer | `advise()`, `report()` |

De conditionele edges (stippellijnen) kijken naar het veld `route` van het bericht (`Handoff`). De nodes sturen alleen
kleine, serialiseerbare berichten door; de data zelf blijft in de `QRadarRun`. Daardoor is er geen tweede implementatie
van de lus: `run_qradar()` en deze workflow roepen dezelfde stappen aan.

## Backend

Standaard **offline**: dezelfde tools en dezelfde validatie, maar regels in plaats van LLM-beslissingen. Dat kost niets
en vraagt geen inlog. Voor de echte Foundry-agents:

```bash
QRADAR_BACKEND=foundry uv run --no-sync python main_qradar_visualizer.py
```

Dat maakt de `qradar-*` agents aan in je project (`FOUNDRY_PROJECT_ENDPOINT` en `AZURE_AI_MODEL_DEPLOYMENT_NAME` uit
je `.env`, vertaald naar de namen die de Q-Radar-kern gebruikt) en verbruikt tokens. Zorg dat je ingelogd bent (`az login`)
en dat de TPM-capaciteit van het model is verhoogd (zie `qradar/challenge-0-setup/README.md`).

Overige instellingen: `QRADAR_DEVUI_PORT` (standaard 8090), `QRADAR_DEVUI_OPEN=false`, `QRADAR_DEVUI_AUTH=false`.

## Wat is geverifieerd

- **Refactor `run_qradar`:** dezelfde offline run vóór en na de refactor, in vier scenario's (met demo-fout, zonder,
  met een vraag om cijfers te verzinnen, en met een lege API-respons), geeft identieke claims, adviezen en validatieresultaten.
  Alle 277 Q-Radar-tests slagen, inclusief nieuwe tests waarin de stappen handmatig in volgorde worden aangeroepen.
- **Workflow:** 12 tests slagen in de Agent Framework-omgeving. De DevUI draait en toont de graaf; een run via de UI
  eindigt met alle nodes groen en het eindrapport.
- **Resultaat:** hetzelfde advies als de CLI (`deploy.py --offline`).

## Wat niet geverifieerd is, en beperkingen

- **De Foundry-backend in deze workflow is niet gedraaid** (geen inlog beschikbaar). Alleen de omzetting van de
  omgevingsvariabelen is gecontroleerd.
- **De LLM-stappen draaien nog via `azure-ai-projects`** (de bestaande `AgentRunner`), niet via Agent Framework-`Agent`-objecten.
  De DevUI toont dus de graaf, de tijdlijn en de berichten per node, maar niet de modelcalls per agent. Die blijven zichtbaar in
  de Foundry-portal en Application Insights. De volgende stap zou zijn om de stappen `research`, `run_trend`, enzovoort te
  vervangen door `Agent`-objecten met de tools als function tools.
- **Niet als hosted agent te deployen zoals het is:** de workflow importeert `../qradar`, dat buiten de projectmap
  (en dus buiten de Docker-context van `azd`) valt. Voor deployen moet `qradar/` mee in het project.
- `agent-framework-devui` upgradet `agent-framework-core` in deze `.venv` (zie `requirements-qradar-devui.txt`). De
  hosted-agent-template (`main.py`) is daarna niet opnieuw getest. `pyproject.toml` en `uv.lock` zijn niet gewijzigd.
- De wijziging in `qradar/challenge-4-deploy/deploy.py` en de nieuwe test staan lokaal op branch
  `feature/qradar-devui` en zijn nog niet gecommit.
