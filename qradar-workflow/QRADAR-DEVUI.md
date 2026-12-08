# Q-Radar in the Agent Framework DevUI

This adds the Q-Radar pipeline as a **Microsoft Agent Framework workflow**, so that you can see it **visually** in the DevUI:
the nodes, which of them call a model, the feedback loop and the final report. The slogan examples (`main.py`,
`main_visualizer.py`) were not changed.

| File | What it does |
|---|---|
| `src/agent-framework-workflows-responses/qradar_workflow.py` | Builds the workflow (`build_workflow()`): 7 nodes, edges and the final report |
| `src/agent-framework-workflows-responses/main_qradar_visualizer.py` | Starts the DevUI with that workflow (same options as your `main_visualizer.py`) |
| `src/agent-framework-workflows-responses/tests/test_qradar_workflow.py` | 16 tests: structure of the graph and end-to-end runs |
| `src/agent-framework-workflows-responses/requirements-qradar-devui.txt` | Extra packages (pandas, devui, pytest) |
| `../../qradar/challenge-4-deploy/pipeline.py` | `run_qradar()` is built from separate steps in the class `QRadarRun`; this workflow calls the same steps |

## Getting started

```bash
cd qradar-workflow/src/agent-framework-workflows-responses

uv sync --frozen
uv pip install --python .venv/Scripts/python.exe --prerelease=allow -r requirements-qradar-devui.txt

uv run --no-sync python main_qradar_visualizer.py        # opens http://127.0.0.1:8090
```

The token for the DevUI comes from `DEVUI_AUTH_TOKEN` in your `.env`, just like in `main_visualizer.py`.

Then type in the input field (**Configure & Run**):

| Input | Effect |
|---|---|
| `Start market research` | Normal run: 2 feedback iterations |
| `Start market research --inject-error` | Deliberately injects an error; you see Validation catch it and the loop run |
| `Start market research question: Where should we invest?` | Passes a question to the Strategy Agent |

What you see: the nodes turn green as they finish; the **Execution Timeline** shows `Run #3` at
`market_research`, `financial` and `validation` when the loop has run three times; the final report is at the bottom.

## The graph

```mermaid
flowchart TD
  orchestrator_start --> market_research
  market_research --> trend_analysis
  trend_analysis --> financial
  financial --> validation
  validation -. not reliable .-> orchestrator_decide
  validation -. reliable .-> strategy
  orchestrator_decide -. more research .-> market_research
  orchestrator_decide -. nothing more to do .-> strategy
```

| Node | Kind | Q-Radar step | Call in `QRadarRun` |
|---|---|---|---|
| `orchestrator_start` | code | Orchestrator: set up the run, search queries for all 16 roles | `begin()` |
| `market_research` | code | Collection and de-duplication (`MarketCollector`) | `start_iteration()`, `research()` |
| `trend_analysis` | **LLM** | Trend Analysis Agent | `run_trend()` |
| `financial` | code | Indicative margins, straight from `estimate_margin` | `run_financial()` |
| `validation` | **LLM** | Validation Agent: layer 1 (code) + layer 2 (LLM) | `collect()`, `validate()` |
| `orchestrator_decide` | **LLM** | The one LLM decision: is additional research needed, and on what? | `decide()` |
| `strategy` | **LLM** | Strategy Agent + post-check; delivers the report as workflow output | `advise()`, `report()` |

Three nodes run as deterministic Python (`Step.KIND == "code"`). Market research and margin estimation were measured
to contribute nothing a model had to decide — their tools produce every record and every number — so the model was
dropped from those steps. Both agent specifications are still deployed and still demonstrated in challenge 1; the
nodes stay in the graph, drawn with a dashed outline, so you can see where the model is actually used.

The conditional edges (dotted lines) look at the `route` field of the message (`Handoff`). The nodes only pass on
small, serialisable messages; the data itself stays in the `QRadarRun`. As a result there is no second implementation
of the loop: `run_qradar()` and this workflow call the same steps.

## Backend

**Offline** by default: the same tools and the same validation, but rules instead of LLM decisions. That costs nothing
and needs no login. For the real Foundry agents:

```bash
QRADAR_BACKEND=foundry uv run --no-sync python main_qradar_visualizer.py
```

That creates the `qradar-*` agents in your project (`FOUNDRY_PROJECT_ENDPOINT` and `AZURE_AI_MODEL_DEPLOYMENT_NAME` from
your `.env`, translated to the names that the Q-Radar core uses) and consumes tokens. Make sure you are logged in (`az login`)
and that the TPM capacity of the model has been raised (see `qradar/challenge-0-setup/README.md`).

Other settings: `QRADAR_DEVUI_PORT` (default 8090), `QRADAR_DEVUI_OPEN=false`, `QRADAR_DEVUI_AUTH=false`.

## What is verified

- **Refactor of `run_qradar`:** the same offline run before and after the refactor, in four scenarios (with demo error, without,
  with a request to invent numbers, and with an empty API response), gives identical claims, recommendations and validation results.
  All 277 Q-Radar tests pass, including new tests in which the steps are called manually in order.
- **Workflow:** 12 tests pass in the Agent Framework environment. The DevUI runs and shows the graph; a run via the UI
  ends with all nodes green and the final report.
- **Result:** the same advice as the CLI (`deploy.py --offline`).

## What is not verified, and limitations

- **The Foundry backend in this workflow has not been run** (no login available). Only the translation of the
  environment variables has been checked.
- **The LLM steps still run via `azure-ai-projects`** (the existing `AgentRunner`), not via Agent Framework `Agent` objects.
  The DevUI therefore shows the graph, the timeline and the messages per node, but not the model calls per agent. Those remain visible in
  the Foundry portal and Application Insights. The next step would be to replace the steps `research`, `run_trend`, and so on with
  `Agent` objects with the tools as function tools.
- **Cannot be deployed as a hosted agent as it is:** the workflow imports `../qradar`, which lies outside the project folder
  (and therefore outside the Docker context of `azd`). To deploy, `qradar/` has to be part of the project.
- `agent-framework-devui` upgrades `agent-framework-core` in this `.venv` (see `requirements-qradar-devui.txt`). The
  hosted-agent template (`main.py`) was not tested again afterwards. `pyproject.toml` and `uv.lock` were not changed.


## Own dashboard (ChatGPT look)

Besides the DevUI there is an own interface with the same workflow: `qradar_dashboard.py` + `dashboard/index.html`.
You ask a question, the graph lights up node by node, then it slides up and the result appears below it:
advice, demand per role, **tokens and cost per agent**, and the **safeguards** (input hygiene, layer 1, layer 2, post-check, human).

```bash
cd qradar-workflow/src/agent-framework-workflows-responses
.venv/Scripts/python.exe qradar_dashboard.py        # opens http://127.0.0.1:8091
```

Same `.env` and `QRADAR_BACKEND` as the DevUI. For foundry, `az` must be in the PATH.
Costs are an **assumption**: `QRADAR_PRICE_IN_EUR_PER_M` and `QRADAR_PRICE_OUT_EUR_PER_M` (default 2.0 and 8.0 euros per
1 million tokens; put the real price of your deployment here). You can view an earlier run with
`http://127.0.0.1:8091/?run=<run-id>` (the files in `qradar/challenge-4-deploy/runs`), and start a run with `/?q=<question>`.
