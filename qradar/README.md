# Q-Radar: market radar for IT expertise (Qualogy)

Q-Radar is a multi-agent system that researches the Dutch IT labour and consultancy market (vacancies and contract-staff
tenders) and advises a consultancy on what to **hire, upskill or monitor**. It looks at future staffing needs and
commercial opportunities, not at matching candidates to vacancies. It only advises: nothing is executed automatically.

Its selling point is **demonstrable reliability**, not "multi-agent": the LLM never produces numbers, every claim carries
source IDs and is recalculated by code, and every statement in the advice can be traced to the tool call behind it.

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
- **One run, three front ends:** `QRadarRun` (`backend/qradar_core/pipeline.py`) is the single implementation of the
  flow. The CLI, the Agent Framework workflow and the dashboard all call its steps.

Details: [scenario-design.md](./docs/scenario-design.md).

> **Not IBM QRadar.** Despite the name, this project has no connection to IBM QRadar (SIEM). It reads job vacancies and
> tenders, not offenses, events or AQL queries, and needs no QRadar access or token.

## Prerequisites

| Need | For | Notes |
|---|---|---|
| Python 3.10+ | `backend/` (CLI, tests) | `pyproject.toml` targets py310 |
| Python 3.13+ and [uv](https://docs.astral.sh/uv/) | `workflow/` (Agent Framework workflow, dashboard API) | `requires-python = ">=3.13"`; run uv as `python -m uv` if it is not on PATH |
| Node.js and npm | `frontend/` (dashboard) | Required version not pinned in the repo |
| Azure subscription, `az login`, Azure CLI on PATH | Foundry backend only | Roles **Contributor** and **Foundry User**; see [setup.md](./docs/setup.md) |

Everything runs offline without Azure or API keys. Settings come from a git-ignored `.env`
(template: [infra/.env.template](./infra/.env.template)). `backend/` finds the nearest parent folder with a `.env`
(normally `qradar/.env`, written by `infra/deploy.sh`); `workflow/` reads `qradar/workflow/.env`.

| Variable | Used for |
|---|---|
| `PROJECT_CONNECTION_STRING`, `MODEL_DEPLOYMENT_NAME` | Foundry project endpoint and model (backend). The workflow maps `FOUNDRY_PROJECT_ENDPOINT` and `AZURE_AI_MODEL_DEPLOYMENT_NAME` to these |
| `APPLICATIONINSIGHTS_CONNECTION_STRING`, `AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING` | Tracing to Application Insights ([monitor.md](./docs/monitor.md)) |
| `QRADAR_BACKEND`, `QRADAR_DATA_MODE`, `QRADAR_*` budgets | Backend, data source and limits ([setup.md](./docs/setup.md#deploy)) |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `TENDERNED_API_URL` | Optional live data (empty means mock or cache) |

## Install and run (Windows PowerShell)

Backend, offline (no Azure, no cost; deterministic stand-ins for the LLM decisions, seeded mock data). Run from the
repository root:

```powershell
cd qradar\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install ruff                                  # only needed for the lint command below
python -m cli.deploy --offline --inject-error     # full run; the deliberate error must be caught by validation
python -m qradar_core.agents --offline            # Market Research + Trend Analysis only
python -m cli.monitor --local                     # claim -> tool-call trace, spans in backend\traces\
python -m cli.evaluate --offline                  # hard metrics
```

**Check that it works:** `python -m pytest -q` ends with all tests passed (about 300, offline, about a minute or two)
and the `deploy` run prints `Demo error  : value CAUGHT, missing source CAUGHT` (expected output in
[deploy.md](./docs/deploy.md)). `ruff check .` should be clean.

Workflow and dashboard (live workflow graph, advice, tokens and cost, guardrails; see [workflow.md](./docs/workflow.md)):

```powershell
cd qradar\workflow
python -m uv sync --frozen
python -m uv pip install --python .venv\Scripts\python.exe --prerelease=allow -r requirements-qradar.txt
cd ..\frontend
npm install
npm run build
cd ..\workflow
.venv\Scripts\python.exe qradar_dashboard.py      # http://127.0.0.1:8091
```

**Check:** the page opens, a question lights up the graph node by node and ends with advice. `.venv\Scripts\python.exe
-m pytest tests -q` should pass (16 tests); `npm test` in `frontend/` runs the vitest suite.

With Microsoft Foundry (creates Azure resources and spends tokens): follow [setup.md](./docs/setup.md), then
`python -m cli.deploy` from `qradar\backend`. Raise the model's TPM capacity first, otherwise you get 429 errors.

## Guides

All in [docs/](./docs/): [agents](./docs/agents.md) (purpose, input, output and edge cases per agent),
[setup](./docs/setup.md) (Foundry, `.env`, TPM), [build](./docs/build.md) (tools, data),
[monitor](./docs/monitor.md) (tracing), [evaluate](./docs/evaluate.md) (metrics, judge, baseline),
[deploy](./docs/deploy.md) (orchestration, feedback loop), [workflow](./docs/workflow.md) (Agent Framework and dashboard),
[wrapup](./docs/wrapup.md) (next steps, cleanup), [scenario-design](./docs/scenario-design.md) (design).

## Repository map

| Folder | What |
|---|---|
| `backend/qradar_core/` | The Python package: tools, claims, validation, `agents.py`, `pipeline.py` (`QRadarRun`) |
| `backend/cli/` | Programs: `deploy`, `monitor`, `evaluate`, `check_sources`, `generate_mock_data` |
| `backend/data/` | Taxonomy (16 roles, 44 skills), assumptions, mock data, evaluation sets |
| `backend/tests/` | Offline tests (no Azure needed) |
| `workflow/` | Agent Framework workflow and the FastAPI dashboard API (own `.venv`) |
| `frontend/` | React + TypeScript + React Flow dashboard, built to `frontend/dist` |
| `infra/` | `deploy.sh`, `cleanup.sh`, `.env.template` |
| `docs/` | Guides, scenario design, `research/` notes on data sources |

Runtime output (`backend/runs`, `traces`, `results`) is git-ignored apart from the evaluation notes.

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
  fake client. Only the evaluation was run once against Foundry. The Foundry-backed `cli.deploy` run, the workflow and
  dashboard on Foundry, and the KQL query in App Insights were not verified end to end.
- Adzuna (fields, coverage, terms) and TenderNed (API, terms, CPV filter) are untested. Rates and salaries in
  `assumptions.json` are placeholders.
- The evaluation hand labels were drafted by an AI assistant and not reviewed by a human; the synthetic set shares
  keywords with the classifier, so its accuracy is only a smoke test. "Better than the baseline" rests on a single Foundry
  run ([evaluate.md](./docs/evaluate.md)).
- Time saved versus manual research has not been measured.
- Foundry portal workflows are retired from 1 December 2026 (per the SDK docstring, not verified in the portal), so the
  optional linear workflow in [deploy.md](./docs/deploy.md) may fail. The real Q-Radar is not affected.
- The default model capacity from the template (about 10K tokens per minute) is too low; a throttled step falls back to
  the deterministic variant, with a warning in the report.
