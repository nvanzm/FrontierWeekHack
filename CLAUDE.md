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
  It is **not a package**: the `challenge-*` folders keep the template's layout and put each other on `sys.path`.
- `qradar-workflow/`: a Foundry hosted-agent project (`AGENTS.md` describes the `azd` lifecycle) that wraps Q-Radar as a
  Microsoft Agent Framework workflow and adds a custom web dashboard.

## Commands

Python env: `qradar-workflow/src/agent-framework-workflows-responses/.venv` (created with `uv sync --frozen`, then
`uv pip install --python .venv/Scripts/python.exe --prerelease=allow -r requirements-qradar-devui.txt`; plus `streamlit`
for the Streamlit dashboard test). On this Windows machine `uv` is run as `python -m uv`. Foundry runs need `az login`
and `az` on PATH (`C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin`), because `DefaultAzureCredential` shells out to it.

```bash
# Q-Radar core: run from qradar/ (pytest sys.path is set in qradar/tests/conftest.py)
PY=../qradar-workflow/src/agent-framework-workflows-responses/.venv/Scripts/python.exe
$PY -m pytest -q                                   # ~295 tests, offline, ~30 s
$PY -m pytest tests/test_pipeline.py::test_name -q # a single test
ruff check qradar                                  # lint (config in qradar/pyproject.toml, line length 120)

python qradar/challenge-4-deploy/deploy.py --offline --inject-error   # full run without Azure; drop --offline for Foundry
python qradar/challenge-1-build/agents.py --offline
python qradar/challenge-2-monitor/monitor.py --local
python qradar/challenge-3-evaluate/evaluate.py --offline --write-readme   # rewrites the RESULTS block in its README
streamlit run qradar/app/dashboard.py

# Workflow project: run from qradar-workflow/src/agent-framework-workflows-responses/
.venv/Scripts/python.exe -m pytest tests -q
.venv/Scripts/python.exe main_qradar_visualizer.py   # Agent Framework DevUI on :8090
.venv/Scripts/python.exe qradar_dashboard.py         # custom dashboard on :8091
```

`QRADAR_BACKEND=offline|foundry` (default offline in the workflow project, `auto` in `qradar/`) chooses the backend;
`foundry` creates `qradar-*` agents in the project and spends tokens. Settings come from a git-ignored `.env`
(`FOUNDRY_PROJECT_ENDPOINT`, `AZURE_AI_MODEL_DEPLOYMENT_NAME`; the core reads `PROJECT_CONNECTION_STRING` /
`MODEL_DEPLOYMENT_NAME`, which `qradar_workflow.py` maps before importing the core). The workflow project reads its `.env`
from `qradar-workflow/src/agent-framework-workflows-responses/`, not from `src/`.

## Q-Radar architecture (needs several files to see)

**One run, three front ends.** `qradar/challenge-4-deploy/pipeline.py` holds `QRadarRun`: a run split into steps
(`begin`, `start_iteration`, `research`, `run_trend`, `run_financial`, `collect`, `validate`, `decide`, `advise`,
`report`). Three callers drive the same steps, so logic and tests are shared: `run_qradar()` / `deploy.py` (CLI),
`qradar-workflow/.../qradar_workflow.py` (one Agent Framework `Executor` per step, with conditional edges for the
feedback loop), and the dashboards. Executors pass only small `Handoff` messages; the data stays in the `QRadarRun`,
registered in the module-level `RUNS` dict by run id. `LAST_REPORT` holds the last finished report for the custom dashboard.

**Flow.** Orchestrator (deterministic Python; the only LLM decision is "is more research needed, and on what?") ->
Market Research -> Trend Analysis -> Financial -> Validation -> (not reliable, max 2 loops) back to research, or
Strategy -> deterministic post-check -> human approves. Nothing is executed automatically.

**Four of the seven steps call a model.** Market Research and Financial run as deterministic code
(`agents.MarketCollector`, `QRadarRun._ensure_margins`): both were measured to add tokens and latency without
contributing anything to the report, because their tools produce every record and every number anyway. Their
`AgentSpec`s stay in `A.AGENTS` with unchanged prompts and `spec_hash`, so all six are still deployed, challenge 1
still demonstrates the Market Research Agent end to end and `portal_workflow.py` still uses it. The workflow graph
and the dashboard keep both nodes, marked as deterministic (`Step.KIND`, `kind` in the dashboard's `NODES`), because
showing where the model is and is not used is the point. There is no parallel branch: with Financial at ~41 ms of
deterministic work there was nothing left to overlap.

**Reliability design: the LLM never produces numbers.** `search_*` tools store records in a run store and return only
counts and IDs; statistics (pandas) and margins are computed by Python tools that emit *claims* with source IDs. Layer 1
validation (`validate_layer1`) recomputes every claim; layer 2 is an LLM judgement that cannot override layer 1;
`ungrounded_numbers` / the number guard reject numbers in LLM text that are not in the cited claims; `validate_advice`
post-checks every recommendation. PII stripping, prompt-injection neutralisation, evergreen/recruiter down-weighting and
de-duplication happen at ingestion in `qradar_core/hygiene.py` and `dedupe.py`.

**Backends.** `AgentRunner` in `challenge-1-build/agents.py` runs each agent either `offline` (deterministic stand-ins,
no cost) or `foundry` (Responses API, token usage collected per agent, optional offline fallback on errors). Data comes
from `live` -> `cache` -> `mock` (`QRADAR_DATA_MODE`); the seeded mock data in `challenge-1-build/data/` is generated by
`generate_mock_data.py` and the test suite asserts specific numbers from it, so changing generation order breaks tests.

**Reports.** `run.report()` returns one dict (claims, iterations, validation, strategy, metrics incl. per-agent tokens)
and saves it to `qradar/challenge-4-deploy/runs/<run_id>.json` plus `latest.json`. The text report, the DevUI final
output (`format_report`, plain monospace: no markdown) and the custom dashboard (`qradar_dashboard.build_view`, served
with `dashboard/index.html` over server-sent events) are all views of that dict. Cost shown by the dashboard is an
assumption (`QRADAR_PRICE_IN_EUR_PER_M` / `QRADAR_PRICE_OUT_EUR_PER_M`).

## Gotchas

- Scripts load `.env` **before** importing the Azure SDK (tracing reads its environment at import time), so late imports
  in entry points are intentional (`E402` is ignored for them in ruff).
- The DevUI needs a newer `agent-framework-core` than `uv.lock`; installing `requirements-qradar-devui.txt` upgrades
  it inside the venv, and the template's hosted-agent `main.py` was not re-tested against that version.
- Foundry model deployments have low default TPM quota; 429s are expected until capacity is raised
  (see `qradar/challenge-0-setup/README.md`).
- `openspec/` and the `opsx:*` / `openspec-*` skills are available for spec-driven changes.
