# Challenge 4: Production Workflow

The full orchestration, the Agent Framework workflow that stands in for the Foundry portal designer, and the
dashboard that makes a run watchable.

## Objective

Run the six agents as one production pipeline — feedback loop, validation, post-checked advice, a report — and show
that pipeline as a workflow a reviewer can watch, step by step, with its token and cost figures.

## Success criteria

| # | Criterion | Evidence |
|---|---|---|
| 1 | The pipeline runs end to end: iterations, validation, post-checked advice, report JSON | `python challenge-4-deploy/deploy.py --offline --inject-error`; the report lands in `runs/<run_id>.json` |
| 2 | With `--inject-error` validation catches both planted errors | the `Demo error : value CAUGHT, missing source CAUGHT` line, offline and on Foundry; [`tests/test_pipeline.py`](../tests/test_pipeline.py) |
| 3 | One implementation of the logic drives both the CLI and the workflow | both call the steps of `QRadarRun` ([`qradar_core/pipeline.py`](../qradar_core/pipeline.py)); [`workflow/tests/`](./workflow/tests/) |
| 4 | The workflow graph and the dashboard graph never drift apart | a test reads `WorkflowGraph.ts` and compares node kinds ([`workflow/tests/test_qradar_workflow.py`](./workflow/tests/test_qradar_workflow.py)) |
| 5 | A reviewer can watch a run and read its tokens and cost per agent | the dashboard at `http://127.0.0.1:8091`: [the graph](./images/workflow-graph.jpg), [the usage panel](./images/usage-panel.jpg) |
| 6 | (Foundry) the six `qradar-*` agents are deployed and the run completes against them | the run of 2026-12-10 found all six unchanged and finished in 146.92 s on 75,706 tokens with 0 fallbacks; Foundry portal -> `qradar-project` -> **Agents** |

## What we built

- **[deploy.py](./deploy.py)** — deploys the agents, runs the pipeline, prints the report. Part A below.
- **[workflow/](./workflow/)** — Q-Radar as a Microsoft Agent Framework workflow, one executor per pipeline step,
  with the conditional edges that make the feedback loop visible, plus the dashboard API (FastAPI, server-sent
  events).
- **[dashboard/](./dashboard/)** — the React app (Vite, TypeScript, React Flow) that draws the graph live.
- **[portal_workflow.py](./portal_workflow.py)** — the attempt at a linear workflow agent in the Foundry portal.
  Part B below, kept together with the error it produces.

## Run it

```bash
cd qradar
python challenge-4-deploy/deploy.py --offline --inject-error
```

![The workflow graph, with the feedback loop from Validation back through the Orchestrator](./images/workflow-graph.jpg)

The seven nodes of one run, offline. Validation sent iteration 0 back for more research (`not reliable`), the
Orchestrator chose what to research, and the third pass reached Strategy. Tokens, cost and tool calls per agent are
in [the usage panel](./images/usage-panel.jpg) lower down the same page.

Or watch the same pipeline run as a workflow:

```bash
cd qradar/challenge-4-deploy/workflow
.venv/Scripts/python.exe qradar_dashboard.py        # http://127.0.0.1:8091
```

## Deviation

The challenge asks for a **workflow built in the Foundry portal**. That is not possible any more: asked to create one,
the service answers `workflow_retired` and points at Microsoft Agent Framework. So the designer, the playground, the
run history and the traces are each covered by something else here. The substitution table, the part of the challenge
each piece covers, and the verbatim error are in
[Part B: the portal substitution](#part-b-the-portal-substitution) below. The attempting code is still here and still
runnable.

---

## Reference

The agents run as one process. **Part A** is the real Q-Radar (full orchestration in Python); **Part B** is the
attempt at a simplified linear workflow in the Foundry portal.

## Part A: full orchestration

| File | Contents |
|---|---|
| [`qradar_core/pipeline.py`](../qradar_core/pipeline.py) | `QRadarRun` (one method per step) and `run_qradar()` (the loop around it) |
| [`deploy.py`](./deploy.py) | CLI: deploy agents, call `run_qradar()`, show the report |

`QRadarRun` is split into steps so other drivers can call them; the Agent Framework workflow in
[`workflow/`](./workflow/) does. There is one implementation of the logic.

```
ensure_agents_deployed()                    all 6 agents (qradar-*), new version only on a new hash
run_qradar()
  iteration 0: Market Research (code: 16 roles, page 1, vacancies + tenders)
     Trend Analysis (LLM) -> Financial (code: estimate_margin per role)
     Validation: layer 1 (code) + layer 2 (LLM)
        not reliable? -> Orchestrator (LLM) picks additional research from the offered options
  iterations 1 and 2: only the chosen research + recalculation        (max 2)
  Strategy (validated claims only) -> post-check per recommendation -> 1 retry with feedback
  report JSON -> qradar/runs/<run_id>.json and latest.json
```

**Feedback loop:** layer 1 returns `needs_more_research` (roles with n < 30 or a source not yet exhausted) and errors
(wrong number, unknown or missing source). The Orchestrator agent chooses among those options; code ensures it only picks
existing ones, within `QRADAR_EXTRA_RESEARCH_BUDGET`. After at most 2 iterations Q-Radar continues with the claims that
*are* validated and caps the confidence, visibly in the report.

```bash
cd qradar
python challenge-4-deploy/deploy.py --offline --inject-error   # no Azure
python challenge-4-deploy/deploy.py --inject-error             # Foundry: Part A and Part B
python challenge-4-deploy/deploy.py --question "Where should we invest?" --skip-workflow
```

Foundry needs more TPM than the template's default
(see [challenge 0](../challenge-0-setup/README.md#increase-capacity-tpm)). Expected offline
output with `--inject-error`:

```
Iteration 0 : layer 1 not passed (2 errors, 16 roles need additional research)
Iteration 1 : layer 1 not passed (0 errors, 5 roles need additional research)
Iteration 2 : layer 1 passed
Demo error  : value CAUGHT, missing source CAUGHT
R1 [hire] Hire AI Engineers: the share in vacancies rose 55.5% (95% CI -3.3% to 150.3%) ...
```

The data is synthetic, so the outcome says nothing about the real market; the wide interval correctly yields
"confidence: low".

**On Foundry the loop behaves differently, by design.** In the run of 2026-12-10 layer 1 did not pass in any of the
three iterations (6, then 2, then 3 errors), so after the maximum of two feedback iterations Q-Radar continued with
the claims that *were* validated and capped confidence at `low` — visible in the report, not hidden. Both planted
errors were still caught, the post-check accepted all 10 recommendations, and no step fell back to its offline
variant. A model writes less predictable claims than the offline stand-in; the point is that the unvalidated ones
never reach the advice.

## Part B: the portal substitution

Challenge 4 as written is a workflow built in the **Foundry portal**: a designer to draw it, a playground to try it,
run history to look back at it, and traces to see inside a step. Foundry has retired portal workflows — the error
below is what it returns now — so each of those four deliverables is covered here by something that still exists.

### What stands in for the portal

| Portal deliverable | What it is for | Counterpart here | Where |
|---|---|---|---|
| Workflow designer | see the graph, change the order, see the branches | `build_workflow()` builds the same graph as Agent Framework executors and conditional edges; the dashboard draws it from the same node ids | [`workflow/qradar_workflow.py`](./workflow/qradar_workflow.py), [`dashboard/src/domain/WorkflowGraph.ts`](./dashboard/src/domain/WorkflowGraph.ts) |
| Playground | ask it something and watch it answer | the dashboard composer: type a question, the nodes light up one by one, the report appears | `http://127.0.0.1:8091` |
| Run history | open a past run | every run is saved as `runs/<run_id>.json`; `/?run=<run-id>` reopens it in the dashboard | [`qradar_core/pipeline.py`](../qradar_core/pipeline.py) |
| Traces | see a step's input, output and tokens | one OpenTelemetry trace per run, down to the tool call behind each number, plus tokens and cost per agent in the dashboard's usage panel | [challenge 2](../challenge-2-monitor/README.md), [`workflow/qradar_dashboard.py`](./workflow/qradar_dashboard.py) |

The one thing the substitution does not give back: a portal workflow is a Foundry resource that runs **inside**
Foundry. Everything here runs in our own process and calls Foundry per agent, so the Foundry portal shows the six
agents and their model calls, but not the orchestration between them.

### Agents against agents, steps against steps

Three different counts get confused with each other. They are not alternative measurements of the same thing:

| Unit | Count | What it counts |
|---|---|---|
| Agents | **6** | `AgentSpec` entries in `AGENTS`, all six deployed to Foundry as `qradar-*` |
| Workflow nodes | **7** | pipeline steps drawn in the graph — the Orchestrator is two of them, `orchestrator_start` and `orchestrator_decide` |
| Model calls per iteration | **4** | Trend Analysis, Validation layer 2, the Orchestrator's loop decision, Strategy; Market Research and Financial run as code |
| Steps in the Part B portal workflow | **4** | Research -> Trend -> Validation -> Strategy, linear, no tools |

So the honest comparison with Part B is 7 nodes against 4 steps, or 4 model calls against 4 — not "7 nodes against 6
agents", and not "6 agents against 4 steps".

### The attempt, and what Foundry answered

[`portal_workflow.py`](./portal_workflow.py) builds the workflow YAML (Research -> Trend -> Validation -> Strategy)
and asks Foundry to create it. Run against the real project on **2026-12-10**, this is what came back, verbatim:

```text
⚠️  Part B (portal workflow) failed: HttpResponseError: (workflow_retired) Workflow authoring and execution have
been retired for this subscription. Build new workflows with [Microsoft Agent Framework](https://learn.microsoft.com/
agent-framework/overview), or migrate existing ones following the [Migration guide](https://learn.microsoft.com/azure/
foundry/agents/concepts/workflow#migration-guide) now. [Request ID: 922fd9d6a4e5d222afbb8256205fd5d9]
Code: workflow_retired
Message: Workflow authoring and execution have been retired for this subscription.
```

So this is no longer a prediction from an SDK docstring: the service refuses with `workflow_retired`, and it names
Microsoft Agent Framework as the migration path — the framework [`workflow/`](./workflow/) already uses. The same run
completed Part A end to end against Foundry (146.92 s, 75,706 tokens, 0 fallbacks), so the failure is the portal
feature, not the project, the credentials or the agents.

The attempting code stays in the repository and stays runnable: `deploy.py` catches the error, prints it and carries
on with the Part A report (`--skip-workflow` skips the attempt altogether).

There is no screenshot of this one, unlike the two above: the refusal comes back from the API before any portal
screen exists to photograph, so the text of the response *is* the evidence.

### What the workflow would have been

[`portal_workflow.py`](./portal_workflow.py) creates a workflow agent (Research -> Trend -> Validation -> Strategy) and runs it in the
background with all data inline in the prompt (selected validated claims of the last run) and the instruction not to
call tools. Settings: `WORKFLOW_AGENT_NAME` (default `qradar-linear-workflow`) and `QRADAR_WORKFLOW_POLL_S` (default
240) in `.env`.

| | Python orchestration | Portal workflow |
|---|---|---|
| Order | Research -> Trend -> Financial -> Validation -> loop -> Strategy | Linear |
| Tools | Yes, full function-call loop | No, data inline |
| Feedback loop, Financial step | Yes | No |
| Validation | Layer 1, layer 2 and post-check | LLM verdict only |
| Use | The real Q-Radar, dashboard, evaluation | Demo of Foundry workflows |

## The Agent Framework workflow and the dashboard

[`workflow/`](./workflow/) runs the Q-Radar pipeline as a **Microsoft Agent Framework workflow** (7 nodes in one
chain, a feedback loop) and serves the React **dashboard** from [`dashboard/`](./dashboard/) that shows it live.

| File | What it does |
|---|---|
| `workflow/qradar_workflow.py` | `build_workflow()`: nodes, edges, final report; `WorkflowSession` holds the shared state |
| `workflow/qradar_dashboard.py` | Dashboard API (FastAPI, server-sent events) and static file server |
| `workflow/tests/` | Graph structure and end-to-end runs |
| `dashboard/` | React app (Vite, TypeScript, React Flow) |

### Start

```bash
cd qradar/challenge-4-deploy/workflow
uv sync --frozen        # needs Python 3.13+; if uv is not on PATH use: python -m uv sync --frozen
uv pip install --python .venv/Scripts/python.exe --prerelease=allow -r requirements-qradar.txt
uv pip install --python .venv/Scripts/python.exe -e ../..      # the shared qradar_core package

cd ../dashboard && npm install && npm run build     # once, and after dashboard changes
cd ../workflow && .venv/Scripts/python.exe qradar_dashboard.py     # http://127.0.0.1:8091
```

Ask a question; the graph lights up node by node, then the result appears: advice, demand per role, tokens and cost per
agent, and the safeguards (input hygiene, layer 1, layer 2, post-check). Examples: `Start market research`,
`Start market research --inject-error` (watch validation catch the error and the loop run), `Start market research
question: Where should we invest?`.

- Dashboard development: `npm run dev` in `dashboard/` (hot reload on :5173, proxies `/api` to :8091); `npm test` runs vitest.
- An earlier run opens with `/?run=<run-id>` (files in `qradar/runs`); a run starts with `/?q=<question>`.
- Cost is an **assumption**: `QRADAR_PRICE_IN_EUR_PER_M` and `QRADAR_PRICE_OUT_EUR_PER_M` (default 2.0 and 8.0 euro per
  million tokens). Port and browser: `QRADAR_DASH_PORT`, `QRADAR_DASH_OPEN`.

### The graph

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

| Node | Kind | Calls in `QRadarRun` |
|---|---|---|
| `orchestrator_start` | code | `begin()` |
| `market_research` | code | `start_iteration()`, `research()` |
| `trend_analysis` | LLM | `run_trend()` |
| `financial` | code | `run_financial()` |
| `validation` (layer 1 + layer 2) | LLM | `collect()`, `validate()` |
| `orchestrator_decide` (the one LLM decision) | LLM | `decide()` |
| `strategy` (advice, post-check, report as output) | LLM | `advise()`, `report()` |

Conditional edges read the `route` field of a small `Handoff` message. Nodes pass only such messages; the data stays in the
`QRadarRun`, so the loop has no second implementation.

### Backend

Offline by default (same tools and validation, rules instead of LLM decisions; free, no login). For real Foundry agents:

```bash
QRADAR_BACKEND=foundry .venv/Scripts/python.exe qradar_dashboard.py
```

This creates the `qradar-*` agents and spends tokens. It needs `az login` (with `az` on PATH), `FOUNDRY_PROJECT_ENDPOINT`
and `AZURE_AI_MODEL_DEPLOYMENT_NAME` in `challenge-4-deploy/workflow/.env` (mapped to the names the core reads), and
raised TPM capacity ([challenge 0](../challenge-0-setup/README.md)).

### Limitations

- The Foundry backend of this workflow has not been run with real credentials from this repo; only the environment-variable
  mapping was checked.
- LLM steps use `azure-ai-projects` (`AgentRunner`), not Agent Framework `Agent` objects, so per-agent model calls show up
  in the Foundry portal and App Insights, not in this dashboard.
- The workflow needs a newer `agent-framework-core` than `uv.lock`; `requirements-qradar.txt` upgrades it inside the venv.

## Production options (not built)

- Weekly Azure Container Apps Job running `python challenge-4-deploy/deploy.py --skip-workflow` with
  `QRADAR_DATA_MODE=live`, with the dashboard API as a Container App using managed identity.
- CI gate: `pytest` and `python challenge-3-evaluate/evaluate.py --offline` on every PR; block the merge if
  "% claims with a valid source" drops below 100% or an attack case fails.
