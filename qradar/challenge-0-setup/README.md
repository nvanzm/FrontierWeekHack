# Challenge 0: Setup & Authentication

Tijd: ~20 minuten

## Doel

Aan het eind van deze challenge heb je:

- ✅ Een Microsoft Foundry-project (`qradar-project`) met een uitgerold model (`gpt-5.4`)
- ✅ Application Insights, gekoppeld aan Foundry (nodig voor challenge 2)
- ✅ Een `.env` in `qradar/` met de verbindingsgegevens en de Q-Radar-instellingen
- ✅ Geverifieerde authenticatie vanaf je eigen machine

> [!IMPORTANT]
> `deploy.sh` maakt **Azure-resources aan die geld kosten**. Ruim ze na de hackathon op met
> `bash qradar/cleanup.sh` (zie [wrapup.md](../wrapup.md)).
>
> Wil je eerst zonder Azure werken? Sla deze challenge over: alle Q-Radar-scripts draaien met `--offline`
> op mock-data.

> [!NOTE]
> Volgens de docstring van `WorkflowAgentDefinition` in `azure-ai-projects` 2.11.0 heeft Microsoft Foundry
> workflows per **1 december 2026** uitgefaseerd. Part B van challenge 4 (de lineaire portal-workflow) kan
> daardoor falen. Dit is niet in de portal geverifieerd. Part A is de echte Q-Radar en heeft hier geen last van.

## Vereisten

- Een Azure-abonnement met de rollen **Contributor** (resources uitrollen) én **Foundry User**
  (agents bouwen en draaien). Owner of Contributor alleen is niet genoeg, zie de toelichting in
  [factory/challenge-0-setup](../../factory/challenge-0-setup/README.md).
- Python 3.10+, Azure CLI (`az`). Op Windows: draai `deploy.sh` in **Git Bash** of WSL.

```bash
# vanuit de repo-root
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r qradar/requirements.txt
az login
```

## Infrastructuur uitrollen

`deploy.sh` is een kopie van de factory-versie. Alleen `PROJECT_NAME` is aangepast (`qradar-project`).

```bash
cd qradar
bash challenge-0-setup/deploy.sh
```

Het script maakt de resource group, de Foundry-resource, het project, de modeldeployment, Log Analytics en
App Insights aan. Daarna schrijft het **`qradar/.env`**. Alle Q-Radar-scripts vinden dat bestand automatisch
(`env.find_repo_root()`: de dichtstbijzijnde map met een `.env`).

### Q-Radar-instellingen toevoegen

`deploy.sh` **overschrijft** `.env` en kent de Q-Radar-variabelen niet. Kopieer daarom het blok
*"Q-Radar — extra settings"* uit [.env.template](./.env.template) en plak het onderaan `qradar/.env`:

| Variabele | Standaard | Betekenis |
|---|---|---|
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | leeg | Adzuna-sleutels (optioneel). Leeg betekent mock- of cache-data. |
| `TENDERNED_API_URL` | leeg | Pas invullen na controle van de officiële documentatie en voorwaarden |
| `QRADAR_DATA_MODE` | `mock` | `mock` · `cache` · `live` (live roept API's aan met jouw sleutels) |
| `QRADAR_BACKEND` | `auto` | `auto` (Foundry als er een connection string is) · `foundry` · `offline` |
| `QRADAR_MAX_TOOL_CALLS` | `200` | Maximum aantal LLM-gestuurde tool-calls per run |
| `QRADAR_EXTRA_RESEARCH_BUDGET` | `24` | Maximum aantal extra zoekvragen per feedback-iteratie |
| `QRADAR_OFFLINE_FALLBACK` | `true` | Deterministische fallback per stap bij een Foundry-fout (komt als waarschuwing in het rapport) |
| `QRADAR_JSON_MODE` | `true` | Vraagt Foundry om JSON-objecten; valt automatisch terug als het model dat niet ondersteunt |
| `WORKFLOW_AGENT_NAME` | `qradar-linear-workflow` | Naam van de lineaire workflow die `deploy.py` (Part B) zelf aanmaakt |
| `QRADAR_WORKFLOW_POLL_S` | `240` | Maximum aantal seconden dat `deploy.py` (Part B) de workflow-run pollt |

> [!CAUTION]
> Zet nooit sleutels in code of in git. `.env` staat in `.gitignore` (in de repo-root én in `qradar/`).

### Capaciteit (TPM) verhogen

`deploy.sh` is op `PROJECT_NAME` na gelijk aan de template en rolt het model uit met `--sku-capacity 10`. Bij
GlobalStandard is dat ongeveer **10K tokens per minuut**. Dat is genoeg voor de twee kleine factory-agents,
maar niet voor Q-Radar: één run doet tientallen modelcalls (zes agents, tot drie iteraties) met payloads van
duizenden tokens.

Verhoog daarom na het uitrollen de limiet:

1. [Foundry-portal](https://ai.azure.com/nextgen) → `qradar-project` → **Models** (of *Deployments*) → `gpt-5.4`
   → **Edit**.
2. Zet **Tokens per Minute Rate Limit** zo hoog als je quota toelaat (richtlijn: minimaal 100K).
3. Is er geen ruimte, vraag dan quota aan via **Quota** in de portal.

Bij een deployment die per token wordt afgerekend is de TPM-limiet een plafond en geen vast bedrag. Controleer
dit wel voor je eigen abonnement: dat is **niet geverifieerd**.

Bij te weinig capaciteit krijg je 429-fouten. Q-Radar wacht en probeert opnieuw. Lukt het daarna nog niet, dan
valt die ene stap terug op de deterministische variant en staat er een waarschuwing in het rapport.

## Controleer de resources

1. [Azure Portal](https://portal.azure.com/): de resource group bevat Foundry, Log Analytics en App Insights.
2. [Foundry-portal](https://ai.azure.com/nextgen): open `qradar-project` → **Build** → **Models** (of
   *Deployments*) en controleer dat `gpt-5.4` er staat.
3. Test het model in de playground.
4. Controleer dat Q-Radar je project ziet:

```bash
python qradar/challenge-1-build/agents.py      # backend: foundry als .env goed is
```

## Succescriteria

- [ ] Het Foundry-project `qradar-project` is zichtbaar in de Azure Portal
- [ ] De modeldeployment `gpt-5.4` heeft status "Succeeded"
- [ ] Je krijgt een antwoord in de Model Playground
- [ ] `qradar/.env` bevat zowel de Azure-waarden als het Q-Radar-blok
- [ ] De TPM-limiet van `gpt-5.4` is verhoogd (richtlijn: minimaal 100K)
