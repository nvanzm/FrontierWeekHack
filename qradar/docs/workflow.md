# Workflow and dashboard

`qradar/workflow/` runs the Q-Radar pipeline as a **Microsoft Agent Framework workflow** (7 nodes, a parallel branch, a
feedback loop) and serves the React **dashboard** from `qradar/frontend/` that shows it live.

| File | What it does |
|---|---|
| `workflow/qradar_workflow.py` | `build_workflow()`: nodes, edges, final report; `WorkflowSession` holds the shared state |
| `workflow/qradar_dashboard.py` | Dashboard API (FastAPI, server-sent events) and static file server |
| `workflow/tests/` | Graph structure and end-to-end runs |
| `frontend/` | React app (Vite, TypeScript, React Flow) |

## Start

```bash
cd qradar/workflow
uv sync --frozen        # on this Windows machine: python -m uv ...
uv pip install --python .venv/Scripts/python.exe --prerelease=allow -r requirements-qradar.txt

cd ../frontend && npm install && npm run build      # once, and after frontend changes
cd ../workflow && .venv/Scripts/python.exe qradar_dashboard.py     # http://127.0.0.1:8091
```

Ask a question; the graph lights up node by node, then the result appears: advice, demand per role, tokens and cost per
agent, and the safeguards (input hygiene, layer 1, layer 2, post-check). Examples: `Start market research`,
`Start market research --inject-error` (watch validation catch the error and the loop run), `Start market research
question: Where should we invest?`.

- Frontend development: `npm run dev` in `frontend/` (hot reload on :5173, proxies `/api` to :8091); `npm test` runs vitest.
- An earlier run opens with `/?run=<run-id>` (files in `backend/runs`); a run starts with `/?q=<question>`.
- Cost is an **assumption**: `QRADAR_PRICE_IN_EUR_PER_M` and `QRADAR_PRICE_OUT_EUR_PER_M` (default 2.0 and 8.0 euro per
  million tokens). Port and browser: `QRADAR_DASH_PORT`, `QRADAR_DASH_OPEN`.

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

| Node | Calls in `QRadarRun` |
|---|---|
| `orchestrator_start` | `begin()` |
| `market_research` | `start_iteration()`, `research()` |
| `trend_analysis` (parallel with `financial`) | `run_trend()` |
| `financial` | `run_financial()` |
| `validation` (fan-in, layer 1 + layer 2) | `collect()`, `validate()` |
| `orchestrator_decide` (the one LLM decision) | `decide()` |
| `strategy` (advice, post-check, report as output) | `advise()`, `report()` |

Conditional edges read the `route` field of a small `Handoff` message. Nodes pass only such messages; the data stays in the
`QRadarRun`, so the loop has no second implementation.

## Backend

Offline by default (same tools and validation, rules instead of LLM decisions; free, no login). For real Foundry agents:

```bash
QRADAR_BACKEND=foundry .venv/Scripts/python.exe qradar_dashboard.py
```

This creates the `qradar-*` agents and spends tokens. It needs `az login` (with `az` on PATH), `FOUNDRY_PROJECT_ENDPOINT`
and `AZURE_AI_MODEL_DEPLOYMENT_NAME` in `qradar/workflow/.env` (mapped to the names the core reads), and raised TPM capacity
([setup.md](./setup.md)).

## Limitations

- The Foundry backend of this workflow has not been run with real credentials from this repo; only the environment-variable
  mapping was checked.
- LLM steps use `azure-ai-projects` (`AgentRunner`), not Agent Framework `Agent` objects, so per-agent model calls show up
  in the Foundry portal and App Insights, not in this dashboard.
- The workflow needs a newer `agent-framework-core` than `uv.lock`; `requirements-qradar.txt` upgrades it inside the venv.
