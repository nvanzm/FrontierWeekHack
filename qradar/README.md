# Q-Radar: market radar for IT expertise (Qualogy)

Q-Radar is a multi-agent system that researches the Dutch IT labour and consultancy market (vacancies and contract-staff
tenders) and advises a consultancy on what to **hire, upskill or monitor**. It looks at future staffing needs and
commercial opportunities, not at matching candidates to vacancies. It only advises: nothing is executed automatically.

Its selling point is **demonstrable reliability**, not "multi-agent": the LLM never produces numbers, every claim carries
source IDs and is recalculated by code, and every statement in the advice can be traced to the tool call behind it.

## Challenges

| # | Challenge | What it holds | Run it (from `qradar/`) |
|---|---|---|---|
| 0 | [Setup](./challenge-0-setup/README.md) | `deploy.sh`, `.env.template`: the Foundry project, model and Application Insights | `bash challenge-0-setup/deploy.sh` |
| 1 | [Build Agents](./challenge-1-build/README.md) | the six agents, their tools, the data and the mock-set generator | `python challenge-1-build/agents.py --offline` |
| 2 | [Monitor](./challenge-2-monitor/README.md) | one OpenTelemetry trace per run, from advice down to the tool call | `python challenge-2-monitor/monitor.py --local` |
| 3 | [Evaluate](./challenge-3-evaluate/README.md) | hard metrics, an LLM judge and a single-agent baseline | `python challenge-3-evaluate/evaluate.py --offline` |
| 4 | [Production Workflow](./challenge-4-deploy/README.md) | the full orchestration, the Agent Framework workflow and the dashboard | `python challenge-4-deploy/deploy.py --offline --inject-error` |

### How this scenario deviates from the template

`factory/`, `claims/` and `callcenter/` keep everything a challenge needs inside its own folder, and duplicate the
little they share. Q-Radar cannot: `factory/` is 942 lines of Python in three files, Q-Radar is about 10,400, with
**4,700 of them in a 21-module shared package** that four challenges and the test suite all use. Five copies of
`validation.py` would make the reliability claim unverifiable.

So three folders sit **beside** the challenges instead of inside one, and are imported by name from an installed
package rather than found by counting parent directories:

| Folder | Why it is shared |
|---|---|
| `qradar_core/` | the pipeline, agents, tools, claims and validation; used by challenges 1, 2, 3 and 4 |
| `data/` | taxonomy, assumptions, mock data and evaluation sets; read by the same four |
| `tests/` | the offline suite over that package (each challenge keeps its own tests for its own program) |

The rule that keeps this from eroding: **a challenge folder may import from `qradar_core`, never from another
challenge folder, and nothing outside a challenge folder may import from one.** A test in
[`tests/test_structure.py`](./tests/test_structure.py) enforces it, together with the absence of any `sys.path`
manipulation under `qradar/`.

Watch a run instead of reading about it — the dashboard is challenge 4's, but it shows the whole pipeline:

```powershell
cd qradar\challenge-4-deploy\workflow
.venv\Scripts\python.exe qradar_dashboard.py      # http://127.0.0.1:8091
```

## Architecture

```mermaid
flowchart TD
    U[User question] --> O[Orchestrator<br/>Python flow + one LLM decision]
    O --> R[Market Research<br/>search, de-duplicate, sanitise]
    R --> T[Trend Analysis<br/>classify, demand, growth]
    T --> F[Financial<br/>indicative margins]
    F --> V[Validation<br/>layer 1 code, layer 2 LLM]
    V -->|not reliable, max 2 loops| O
    V -->|reliable| S[Strategy<br/>advice from validated claims]
    S --> P[Post-check<br/>numbers and sources]
    P --> D[Report and dashboard<br/>advice for a human]
```

- **Orchestrator:** deterministic Python, so runs are repeatable. The only LLM decision is "is more research needed, and
  on what?", limited to options and a budget enforced by code.
- **Records never pass through the LLM.** Search tools store records in a run store and return counts and IDs only.
  That saves tokens and keeps invented records, personal data and injected instructions away from the model.
- **Only four steps call a model:** Trend Analysis, Validation, the Orchestrator's loop decision and Strategy. Market
  Research and Financial run as code: measured, they added tokens and time but nothing to the report. Both emit
  *claims* (value, text, source IDs, producing tool call).
- **Validation:** layer 1 recomputes every claim; layer 2 (LLM) judges whether the evidence is enough and cannot
  override layer 1. After the loop, a deterministic post-check verifies every recommendation.
- **One run, three front ends:** `QRadarRun` (`qradar_core/pipeline.py`) is the single implementation of the
  flow. The CLI, the Agent Framework workflow and the dashboard all call its steps.

Details: [scenario-design.md](./docs/scenario-design.md).

> **Not IBM QRadar.** Despite the name, this project has no connection to IBM QRadar (SIEM). It reads job vacancies and
> tenders, not offenses, events or AQL queries, and needs no QRadar access or token.

## Prerequisites

| Need | For | Notes |
|---|---|---|
| Python 3.10+ | `qradar_core/` and the challenge programs | `pyproject.toml` targets py310 |
| Python 3.13+ and [uv](https://docs.astral.sh/uv/) | `challenge-4-deploy/workflow/` (Agent Framework workflow, dashboard API) | `requires-python = ">=3.13"`; run uv as `python -m uv` if it is not on PATH |
| Node.js and npm | `challenge-4-deploy/dashboard/` | Required version not pinned in the repo |
| Azure subscription, `az login`, Azure CLI on PATH | Foundry backend only | Roles **Contributor** and **Foundry User**; see [challenge 0](./challenge-0-setup/README.md) |

Everything runs offline without Azure or API keys. Settings come from a git-ignored `.env`
(template: [challenge-0-setup/.env.template](./challenge-0-setup/.env.template)). The programs find the nearest parent
folder with a `.env` (normally `qradar/.env`, written by `challenge-0-setup/deploy.sh`); the workflow reads its own
`challenge-4-deploy/workflow/.env`.

| Variable | Used for |
|---|---|
| `PROJECT_CONNECTION_STRING`, `MODEL_DEPLOYMENT_NAME` | Foundry project endpoint and model (backend). The workflow maps `FOUNDRY_PROJECT_ENDPOINT` and `AZURE_AI_MODEL_DEPLOYMENT_NAME` to these |
| `APPLICATIONINSIGHTS_CONNECTION_STRING`, `AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING` | Tracing to Application Insights ([challenge 2](./challenge-2-monitor/README.md)) |
| `QRADAR_BACKEND`, `QRADAR_DATA_MODE`, `QRADAR_*` budgets | Backend, data source and limits ([challenge 0](./challenge-0-setup/README.md#deploy)) |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `TENDERNED_API_URL` | Optional live data (empty means mock or cache) |

## Install and run (Windows PowerShell)

Backend, offline (no Azure, no cost; deterministic stand-ins for the LLM decisions, seeded mock data). Run from the
repository root:

```powershell
cd qradar
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .                                               # the shared package, so every program can import it
pip install ruff                                               # only needed for the lint command below
python challenge-4-deploy\deploy.py --offline --inject-error   # full run; validation must catch the planted error
python challenge-1-build\agents.py --offline                   # Market Research + Trend Analysis only
python challenge-2-monitor\monitor.py --local                  # claim -> tool-call trace, spans in qradar\traces\
python challenge-3-evaluate\evaluate.py --offline              # hard metrics
```

**Check that it works:** `python -m pytest -q` ends with all tests passed (about 300, offline, about half a minute)
and the `deploy` run prints `Demo error  : value CAUGHT, missing source CAUGHT` (expected output in
[challenge 4](./challenge-4-deploy/README.md)). `ruff check .` should be clean.

Workflow and dashboard (live workflow graph, advice, tokens and cost, guardrails; see
[challenge 4](./challenge-4-deploy/README.md)):

```powershell
cd qradar\challenge-4-deploy\workflow
python -m uv sync --frozen
python -m uv pip install --python .venv\Scripts\python.exe --prerelease=allow -r requirements-qradar.txt
python -m uv pip install --python .venv\Scripts\python.exe -e ..\..
cd ..\dashboard
npm install
npm run build
cd ..\workflow
.venv\Scripts\python.exe qradar_dashboard.py      # http://127.0.0.1:8091
```

**Check:** the page opens, a question lights up the graph node by node and ends with advice. `.venv\Scripts\python.exe
-m pytest tests -q` should pass (16 tests); `npm test` in `dashboard/` runs the vitest suite.

With Microsoft Foundry (creates Azure resources and spends tokens): follow
[challenge 0](./challenge-0-setup/README.md), then `python challenge-4-deploy\deploy.py` from `qradar`. Raise the
model's TPM capacity first, otherwise you get 429 errors.

## Guides

Each challenge documents itself (objective, success criteria, evidence, one command, deviation); the five READMEs are
linked in the table at the top. What belongs to no single challenge is in [docs/](./docs/):
[agents](./docs/agents.md) (purpose, input, output and edge cases per agent),
[scenario-design](./docs/scenario-design.md) (why the system is built this way), and `research/` (notes on Dutch IT
market data sources). [wrapup.md](./wrapup.md) covers next steps and cleaning up the Azure resources.

## Repository map

| Folder | What |
|---|---|
| `challenge-0-setup/` … `challenge-4-deploy/` | One folder per challenge: its README and its own programs |
| `qradar_core/` | The shared package: tools, claims, validation, `agents.py`, `pipeline.py` (`QRadarRun`) |
| `data/` | Taxonomy (16 roles, 44 skills), assumptions, mock data, evaluation sets |
| `tests/` | Offline tests over the package (no Azure needed) |
| `challenge-4-deploy/workflow/` | Agent Framework workflow and the FastAPI dashboard API (own `.venv`) |
| `challenge-4-deploy/dashboard/` | React + TypeScript + React Flow dashboard, built to `dashboard/dist` |
| `docs/` | Agents guide, scenario design, `research/` notes on data sources |

Runtime output (`runs/`, `traces/`, `results/`) is git-ignored apart from the evaluation notes.

## Key design decisions

| Rule | Where |
|---|---|
| No invented numbers; every claim has source IDs and is recalculated | `stats`, `validation` (`validate_layer1`), `numguard` |
| Calculations only in Python (pandas, `estimate_margin`) | `stats`, `financial` |
| Fixed taxonomy; the LLM may only pick IDs from it | `data/taxonomy.json`, `submit_classifications` |
| Vacancies and tenders never mixed | separate datasets, stats and claims |
| Trend only with at least N=30 data points, with 95% intervals | `analysis.min_trend_n`; otherwise "insufficient data" |
| De-duplication, recruiter and evergreen down-weighting | `dedupe`, `hygiene`, weights in `assumptions.json` |
| PII stripping and prompt-injection neutralisation at ingestion | `hygiene` |
| Data from `live`, else `cache`, else `mock`; mock is labelled | `providers`, `QRADAR_DATA_MODE` |
| Budgets: tool calls, tool rounds, 2 feedback iterations; tokens and latency logged | `QRADAR_MAX_TOOL_CALLS`, `metrics.per_agent` |

## Limitations (what is not verified)

- Most verification is offline on synthetic mock data (907 records); the pytest suite covers the Foundry tool loop with a
  fake client. Against real Foundry, two things have been run: the evaluation (once, 2026-12-04) and the full
  `deploy.py` pipeline (2026-12-10: 146.92 s, 75,706 tokens, 0 fallbacks, both planted errors caught). The Agent
  Framework workflow and the dashboard on Foundry, and the KQL query in App Insights, are still unverified.
- Adzuna (fields, coverage, terms) and TenderNed (API, terms, CPV filter) are untested. Rates and salaries in
  `assumptions.json` are placeholders.
- The evaluation hand labels were drafted by an AI assistant and not reviewed by a human; the synthetic set shares
  keywords with the classifier, so its accuracy is only a smoke test. "Better than the baseline" rests on a single Foundry
  run ([challenge 3](./challenge-3-evaluate/README.md)).
- Time saved versus manual research has not been measured.
- Foundry portal workflows are gone, confirmed against the live service: creating one returns `workflow_retired`
  (the verbatim error is in [challenge 4](./challenge-4-deploy/README.md)). The optional Part B therefore always
  fails; the real Q-Radar is not affected, and challenge 4 documents what stands in for the portal.
- The default model capacity from the template (about 10K tokens per minute) is too low; a throttled step falls back to
  the deterministic variant, with a warning in the report.
