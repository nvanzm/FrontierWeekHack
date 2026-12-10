# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Coding rules (apply to everything you write or change)

- **English only.** Code, identifiers, comments, docstrings, log/CLI/UI/report output, LLM prompts (including the
  language the agents must answer in), tests, test names and documentation are all English. The only Dutch allowed is
  real Dutch-market data that the code must recognise: proper nouns (Qualogy, TenderNed, KvK, company and city names)
  and Dutch matching keywords/regexes (job-title variants in `taxonomy.json`, Dutch PII and prompt-injection phrases).
  Put an English comment next to such Dutch terms that says why Dutch is kept.
- **Object-oriented.** Model behaviour as classes with one clear responsibility each: encapsulate state, prefer
  composition over inheritance, inject collaborators (runner, context, clock, client) instead of reaching for globals,
  and keep classes small and cohesive. New and substantially changed code follows this; do not add loose procedural
  scripts or module-level mutable state. The existing code is mixed (`QRadarRun`, `AgentRunner`, `RunContext` are
  classes; much of `qradar_core/` is function modules): when you touch such a module, move behaviour onto a class
  rather than adding more free functions, but do not refactor unrelated code.
- **Data-contract values are English:** recommendation actions `hire` / `upskill` / `monitor` / `no_advice`,
  levels `low` / `medium` / `high`, `demand_index`, `insufficient data`, `n/a`. Numbers are formatted the English way
  (`1,234.5`, `+55.5%`); the number guard must parse that format.

## Repository layout

This repo is the Microsoft Foundry "Architect" hackathon template plus one custom scenario:

- `factory/`, `claims/`, `callcenter/`, `docs/`, `mkdocs.yml`: the template's three scenarios and the docs site. Leave alone.
- `qradar/`: the custom **Q-Radar** scenario (a multi-agent market-radar for the Dutch IT labour market, for Qualogy).
  It follows the template's challenge layout: `challenge-0-setup/` … `challenge-4-deploy/`, each with a `README.md`
  (objective, success criteria, evidence, one command, deviation) and its own programs, run as plain scripts from the
  scenario root: `python challenge-4-deploy/deploy.py --offline`.
  - `qradar_core/`, `data/`, `tests/` sit **beside** the challenges, not inside one: four challenges and the suite use
    them, and 21 modules cannot be duplicated five times the way the template duplicates its two agent definitions.
    This deviation is stated at the top of `qradar/README.md`. Runtime output goes to `qradar/runs|traces|results`
    (git-ignored).
  - Imports go **one way**: a challenge folder may import `qradar_core`, never another challenge folder, and nothing
    outside a challenge folder may import from one. No file under `qradar/` touches `sys.path`.
    `qradar/tests/test_structure.py` enforces both.
  - `challenge-4-deploy/workflow/`: Q-Radar as a Microsoft Agent Framework workflow (`qradar_workflow.py`) and the
    dashboard API (`qradar_dashboard.py`, FastAPI + server-sent events). Own Python env (`.venv`), `pyproject.toml`
    and `tests/`. `challenge-4-deploy/dashboard/`: the React dashboard (Vite + TypeScript), built to `dashboard/dist`.
  - `qradar/docs/`: what belongs to no challenge — the agents guide, scenario design, research notes.

## Commands

Python env: `qradar/challenge-4-deploy/workflow/.venv` (created with `uv sync --frozen`, then
`uv pip install --python .venv/Scripts/python.exe --prerelease=allow -r requirements-qradar.txt`). On this Windows machine `uv` is run as `python -m uv`.
The shared package is installed editable into that env, so every entry point imports `qradar_core` without touching
`sys.path`: `python -m uv pip install --python <venv>/Scripts/python.exe -e qradar`. Re-run it after moving files.
Foundry runs need `az login`
and `az` on PATH (`C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin`), because `DefaultAzureCredential` shells out to it.

```bash
# Q-Radar: run everything from qradar/ (pytest config and ruff config are in qradar/pyproject.toml)
PY=challenge-4-deploy/workflow/.venv/Scripts/python.exe
$PY -m pytest -q                                   # ~299 tests, offline, ~30 s
$PY -m pytest tests/test_pipeline.py::test_name -q # a single test
python -m uv tool run ruff check .                 # lint (line length 120); plain `ruff check .` if ruff is installed

python challenge-4-deploy/deploy.py --offline --inject-error   # full run without Azure; drop --offline for Foundry
python challenge-1-build/agents.py --offline
python challenge-2-monitor/monitor.py --local
python challenge-3-evaluate/evaluate.py --offline --write-readme  # rewrites the RESULTS block in its own README.md

# Workflow and dashboard API: run from qradar/challenge-4-deploy/workflow/
.venv/Scripts/python.exe -m pytest tests -q
.venv/Scripts/python.exe qradar_dashboard.py         # custom dashboard on :8091 (serves ../dashboard/dist)
# Dashboard (Vite + React + TypeScript + React Flow), from qradar/challenge-4-deploy/dashboard/:
npm install && npm run build    # build into dashboard/dist (needed once, and after dashboard changes)
npm run dev                     # hot-reload dev server, proxies /api to :8091
npm test                        # vitest
```

`qradar/pyproject.toml` lists the test folders: `tests/` for the package, plus a `tests/` inside each challenge whose
program has its own tests. Its `pythonpath` puts `tests/` and those challenge folders on the path, so a challenge test
imports its own program by name — no `sys.path` code anywhere.

`QRADAR_BACKEND=offline|foundry` (default offline in the workflow project, `auto` in `qradar/`) chooses the backend;
`foundry` creates `qradar-*` agents in the project and spends tokens. Settings come from a git-ignored `.env`
(`FOUNDRY_PROJECT_ENDPOINT`, `AZURE_AI_MODEL_DEPLOYMENT_NAME`; the core reads `PROJECT_CONNECTION_STRING` /
`MODEL_DEPLOYMENT_NAME`, which `qradar_workflow.py` maps before importing the core). The workflow project reads its `.env`
from `qradar/challenge-4-deploy/workflow/`.

## Q-Radar architecture (needs several files to see)

**One run, three front ends.** `qradar/qradar_core/pipeline.py` holds `QRadarRun`: a run split into steps
(`begin`, `start_iteration`, `research`, `run_trend`, `run_financial`, `collect`, `validate`, `decide`, `advise`,
`report`). Three callers drive the same steps, so logic and tests are shared: `run_qradar()` /
`challenge-4-deploy/deploy.py` (CLI), `challenge-4-deploy/workflow/qradar_workflow.py` (one Agent Framework
`Executor` per step, with conditional edges for the
feedback loop), and the dashboards. Executors pass only small `Handoff` messages; the data stays in the `QRadarRun`,
registered by run id in `WorkflowSession` (`qradar_workflow.SESSION`), which also holds the runner and the last finished report for the custom dashboard.

**Flow.** Orchestrator (deterministic Python; the only LLM decision is "is more research needed, and on what?") ->
Market Research -> Trend Analysis -> Financial -> Validation -> (not reliable, max 2 loops) back to research, or
Strategy -> deterministic post-check -> advice for a human. Nothing is executed automatically.

**Four of the seven steps call a model** (Trend Analysis, Validation, the Orchestrator's loop decision, Strategy).
Market Research and Financial run as deterministic code (`agents.MarketCollector`, `IterationAnalysis.ensure_margins`):
both were measured to add tokens and latency without contributing anything to the report, because their tools produce
every record and every number anyway. Their `AgentSpec`s stay in `A.AGENTS` with unchanged prompts and `spec_hash`,
so all six are still deployed, `python challenge-1-build/agents.py` still demonstrates the Market Research Agent end
to end and `portal_workflow.py` still uses it. The workflow graph and the dashboard keep both nodes, marked as
deterministic (`Step.KIND` in `qradar_workflow.py`, `kind` in `dashboard/src/domain/WorkflowGraph.ts`; a test keeps
the two in sync),
because showing where the model is and is not used is the point. There is no parallel branch: with Financial at ~41 ms
of deterministic work there was nothing left to overlap. The change is specified in `openspec/changes/simplify-workflow-agents/`.

**Reliability design: the LLM never produces numbers.** `search_*` tools store records in a run store and return only
counts and IDs; statistics (pandas) and margins are computed by Python tools that emit *claims* with source IDs. Layer 1
validation (`validate_layer1`) recomputes every claim; layer 2 is an LLM judgement that cannot override layer 1;
`ungrounded_numbers` / the number guard reject numbers in LLM text that are not in the cited claims; `validate_advice`
post-checks every recommendation. PII stripping, prompt-injection neutralisation, evergreen/recruiter down-weighting and
de-duplication happen at ingestion in `qradar_core/hygiene.py` and `dedupe.py`.

**Backends.** `AgentRunner` in `qradar_core/agents.py` runs each agent either `offline` (deterministic stand-ins,
no cost) or `foundry` (Responses API, token usage collected per agent, optional offline fallback on errors). Data comes
from `live` -> `cache` -> `mock` (`QRADAR_DATA_MODE`); the seeded mock data in `qradar/data/` is generated by
`generate_mock_data.py` and the test suite asserts specific numbers from it, so changing generation order breaks tests.

**Reports.** `run.report()` returns one dict (claims, iterations, validation, strategy, metrics incl. per-agent tokens)
and saves it to `qradar/runs/<run_id>.json` plus `latest.json`. The text report (`qradar_core/reporting.py`,
`ReportPrinter`, plain monospace: no markdown) and the custom dashboard (`qradar_dashboard.build_view`, served
over server-sent events and rendered by the React app in `challenge-4-deploy/dashboard/src`: class-based
`DashboardApi`, `DashboardStore`,
`RunSession`, `WorkflowGraph`) are all views of that dict. Cost shown by the dashboard is an
assumption (`QRADAR_PRICE_IN_EUR_PER_M` / `QRADAR_PRICE_OUT_EUR_PER_M`).

## Gotchas

- Scripts load `.env` **before** importing the Azure SDK (tracing reads its environment at import time), so late imports
  in entry points are intentional (`E402` is ignored for them in ruff).
- The workflow code needs a newer `agent-framework-core` than `uv.lock`; installing `requirements-qradar.txt` upgrades
  it inside the venv, and the template's hosted-agent `main.py` was not re-tested against that version.
- Foundry model deployments have low default TPM quota; 429s are expected until capacity is raised
  (see `qradar/challenge-0-setup/README.md`).
- `openspec/` and the `opsx:*` / `openspec-*` skills are available for spec-driven changes.
