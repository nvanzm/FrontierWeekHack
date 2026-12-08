# Q-Radar workflow and dashboard

The Q-Radar pipeline as a **Microsoft Agent Framework workflow** (7 nodes, a parallel branch, a feedback loop) plus the
custom **dashboard** (React) that shows it live.

| File | What it does |
|---|---|
| `src/agent-framework-workflows-responses/qradar_workflow.py` | Builds the workflow (`build_workflow()`): 7 nodes, edges and the final report; `WorkflowSession` holds the shared state |
| `src/agent-framework-workflows-responses/qradar_dashboard.py` | The dashboard API (FastAPI, server-sent events) and the static file server |
| `src/agent-framework-workflows-responses/tests/test_qradar_workflow.py` | Tests: structure of the graph and end-to-end runs |
| `src/agent-framework-workflows-responses/requirements-qradar.txt` | Extra packages (Agent Framework core, FastAPI, pandas, pytest) |
| `frontend/` | The React app (Vite + TypeScript + React Flow) |
| `../qradar/backend/qradar_core/pipeline.py` | `QRadarRun`: the steps this workflow calls (the same ones the CLI uses) |

## Getting started

```bash
cd qradar-workflow/src/agent-framework-workflows-responses
uv sync --frozen
uv pip install --python .venv/Scripts/python.exe --prerelease=allow -r requirements-qradar.txt

cd ../../frontend && npm install && npm run build      # once, and after frontend changes
cd ../src/agent-framework-workflows-responses
.venv/Scripts/python.exe qradar_dashboard.py            # opens http://127.0.0.1:8091
```

You ask a question, the graph lights up node by node, then it slides up and the result appears below it: advice,
demand per role, **tokens and cost per agent**, and the **safeguards** (input hygiene, layer 1, layer 2, post-check,
human). Examples: `Start market research`, `Start market research --inject-error` (a deliberate error: watch
Validation catch it and the loop run), `Start market research question: Where should we invest?`.

For frontend development run `npm run dev` in `frontend/` (hot reload on :5173, proxies `/api` to :8091). Costs are an
**assumption**: `QRADAR_PRICE_IN_EUR_PER_M` and `QRADAR_PRICE_OUT_EUR_PER_M` (default 2.0 and 8.0 euros per 1 million
tokens). An earlier run opens with `http://127.0.0.1:8091/?run=<run-id>` (the files in `qradar/backend/runs`), and a run
starts with `/?q=<question>`.

## The graph

```mermaid
flowchart TD
  orchestrator_start --> market_research
  market_research --> trend_analysis
  market_research --> financial
  trend_analysis --> join((fan-in))
  financial --> join
  join --> validation
  validation -. not reliable .-> orchestrator_decide
  validation -. reliable .-> strategy
  orchestrator_decide -. more research .-> market_research
  orchestrator_decide -. nothing more to do .-> strategy
```

| Node | Q-Radar step | Call in `QRadarRun` |
|---|---|---|
| `orchestrator_start` | Orchestrator: set up the run, search queries for all 16 roles | `begin()` |
| `market_research` | Market Research Agent (+ completeness guard) | `start_iteration()`, `research()` |
| `trend_analysis` | Trend Analysis Agent, **in parallel with** `financial` | `run_trend()` |
| `financial` | Financial Agent | `run_financial()` |
| `validation` | Validation Agent: layer 1 (code) + layer 2 (LLM); waits for both branches (fan-in) | `collect()`, `validate()` |
| `orchestrator_decide` | The one LLM decision: is additional research needed, and on what? | `decide()` |
| `strategy` | Strategy Agent + post-check; delivers the report as workflow output | `advise()`, `report()` |

The conditional edges look at the `route` field of the message (`Handoff`). The nodes only pass on small, serialisable
messages; the data itself stays in the `QRadarRun`, so there is no second implementation of the loop.

## Backend

**Offline** by default: the same tools and the same validation, but rules instead of LLM decisions. That costs nothing and
needs no login. For the real Foundry agents:

```bash
QRADAR_BACKEND=foundry .venv/Scripts/python.exe qradar_dashboard.py
```

That creates the `qradar-*` agents in your project (`FOUNDRY_PROJECT_ENDPOINT` and `AZURE_AI_MODEL_DEPLOYMENT_NAME` from
your `.env`, translated to the names that the Q-Radar core uses) and consumes tokens. Make sure you are logged in
(`az login`, with `az` on the PATH) and that the TPM capacity of the model has been raised (see `qradar/docs/setup.md`).

## Limitations

- **The Foundry backend in this workflow has not been run** with real credentials from this repo; only the translation of
  the environment variables has been checked.
- **The LLM steps run via `azure-ai-projects`** (the existing `AgentRunner`), not via Agent Framework `Agent` objects.
  The model calls per agent are visible in the Foundry portal and Application Insights, not in this dashboard.
- **Cannot be deployed as a hosted agent as it is:** the workflow imports `../qradar`, which lies outside the project
  folder (and therefore outside the Docker context of `azd`).
- The workflow code needs a newer `agent-framework-core` than `uv.lock` (see `requirements-qradar.txt`). `pyproject.toml`
  and `uv.lock` were not changed.
