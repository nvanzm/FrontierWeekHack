# Challenge 4: Production Workflow

Time: ~20 minutes

You deploy the agents as a single process: first the **full orchestration in Python** (the real Q-Radar), then
a **simplified, linear workflow** in the Foundry portal.

## Learning goals

- Deploy persistent agents (create once, new version only when the prompt or tools change)
- Orchestrate a feedback loop with a maximum in Python, and measure what each agent contributes
- Understand the difference between what the portal workflow can do and what Q-Radar needs
- Produce one consolidation report (JSON) that the dashboard and the evaluation use

## Part A: full orchestration (`pipeline.py`, started via `deploy.py`)

| File | Contents |
|---|---|
| `pipeline.py` | The run itself: the class `QRadarRun` (one method per step) and `run_qradar()` (the loop around it) |
| `portal_workflow.py` | Part B: the linear portal workflow (optional, possibly phased out) |
| `deploy.py` | The CLI: deploy agents, call `run_qradar()`, show the report |

`QRadarRun` consists of separate steps so that another orchestrator can call them: the Agent Framework workflow in
`qradar-workflow/` does that. So there is one implementation of the logic.

```
ensure_agents_deployed()                      ← all 6 agents (qradar-*), create_version on a new hash
        │
run_qradar()
  ├─ iteration 0: Market Research (all 16 roles, page 1, vacancies + contract-staff tenders)
  │     └─ Trend Analysis ∥ Financial         ← ThreadPoolExecutor, trace context copied
  │     └─ Validation: layer 1 (code) + layer 2 (LLM)
  │           not reliable? → Orchestrator (LLM) picks additional research from the options
  ├─ iterations 1 and 2: only the chosen additional research + recalculate   (max. 2)
  ├─ Strategy (validated claims only) → post-check per recommendation → 1 retry with feedback
  └─ report JSON → runs/<run_id>.json and runs/latest.json
```

**Feedback loop:** layer 1 returns `needs_more_research`. These are roles with too little data (n < N) or with a
source that has not been exhausted yet. In addition, layer 1 reports errors (wrong number, unknown or missing source).
The Orchestrator agent chooses from those. Code enforces that it only picks existing options, within the budget
(`QRADAR_EXTRA_RESEARCH_BUDGET`). After at most 2 iterations, Q-Radar continues with the claims that *are* validated.
Confidence is then capped, and that is visible in the report.

```bash
cd qradar/challenge-4-deploy
python deploy.py --offline --inject-error       # without Azure
python deploy.py --inject-error                 # Foundry: Part A + Part B
python deploy.py --question "Where should we invest?" --skip-workflow
```

A Foundry run needs more TPM (capacity) on the model deployment than the 10 from the template; see
[Increase capacity (TPM)](../challenge-0-setup/README.md#increase-capacity-tpm).

Expected output (offline, mock data, with `--inject-error`):

```
Iteration 0 : layer 1 not passed (2 errors, 16 roles need additional research)
Iteration 1 : layer 1 not passed (0 errors, 5 roles need additional research)
Iteration 2 : layer 1 passed
Demo error  : value CAUGHT, missing source CAUGHT
R1 [hire] Hire AI Engineers: the share in vacancies rose 55.5% (95% CI -3.3% to 150.3%) …
R3 [upskill] Upskill Data Scientists towards AI Engineer …
```

With synthetic data, this outcome says nothing about the real market. The wide confidence interval rightly
leads to "confidence: low".

## Part B: linear portal workflow

> [!WARNING]
> **Portal workflows are phased out.** The docstring of `WorkflowAgentDefinition` in the installed SDK
> (`azure-ai-projects` 2.11.0) says that Microsoft Foundry stopped supporting workflows as of **1 December 2026** and
> points to **Microsoft Agent Framework** for new workflows
> ([migration guide](https://learn.microsoft.com/azure/foundry/agents/concepts/workflow#migration-guide)). This comes
> from the SDK docstring and has **not been verified in the portal**. Part B may therefore no longer be possible to create
> or run. `deploy.py` catches an error in Part B, reports it and carries on: Part A is
> the full Q-Radar.

`create_workflow_agent()` uses the SDK to create a `WorkflowAgentDefinition` (YAML in the same format as the
template): **Research → Trend → Validation → Strategy → End**. `run_portal_workflow()` calls it with
`background=True` and polls the status, with **all data inline** in the prompt (the statistics and a compact selection
of the validated claims of the last run: count, index and growth of vacancies, growth of contract-staff tenders
and the base margin; no skill claims) and the instruction not to call any tools. Polling takes at most
`QRADAR_WORKFLOW_POLL_S` seconds (default 240); the conversation is only deleted once the run has finished.

### Build it yourself in the portal (optional)

1. **Build** → **Agents** → **Workflows** → **Create** → **Blank workflow**
2. Add four agent nodes in this order: `qradar-market-research-agent` → `qradar-trend-analysis-agent` →
   `qradar-validation-agent` → `qradar-strategy-agent` → **End**
3. **Save** as `qradar-linear-workflow-portal`
4. **Preview**: paste the text that `build_inline_query()` produces. Get it with
   `python -c "import json,deploy; print(deploy.build_inline_query(json.load(open('runs/latest.json', encoding='utf-8'))))"`.
   Do not type a generic prompt: the first agent will then try to call a tool and the workflow hangs.
5. **Traces**: look at the duration and output per step.

### Full orchestration vs. portal workflow

| | Python orchestration (`run_qradar`) | Portal workflow |
|---|---|---|
| Order | Research → Trend → Financial → Validation → loop → Strategy | Linear: Research → Trend → Validation → Strategy |
| Tools | Yes: manual function-call loop, all tools | No: workflow steps cannot handle a function-call loop, so data inline |
| Feedback loop | Yes, max. 2 iterations, budget enforced in code | No |
| Financial step | Deterministic: `estimate_margin` per role, no model | No (margins are inline as claims) |
| Validation | Layer 1 in code + layer 2 LLM + post-check per recommendation | Only the LLM verdict of the Validation Agent |
| Repeatable and evaluable | Yes (deterministic main flow, report JSON) | Limited |
| Use | The real Q-Radar, the dashboard, the evaluation | Demo of Foundry workflows and the portal trace overview |

## Production options (stretch, outside the MVP)

- **Prompt agents with versions** (what you already have): every `create_version` is a fixed version you call by name.
- **Azure Container Apps Job:** run `python deploy.py --skip-workflow` weekly (cron) with
  `QRADAR_DATA_MODE=live`. The report goes to blob storage and the dashboard reads `latest`.
- **Dashboard as a Container App:** `streamlit run qradar/app/dashboard.py` with managed identity
  (`DefaultAzureCredential`).
- **CI quality gate:** `pytest qradar/tests` and `evaluate.py --offline` on every PR. Block the merge if
  "% claims with a valid source" drops below 100% or if an attack case fails.
- **Microsoft Agent Framework:** the same flow as a workflow with fan-out/fan-in and a loop with a maximum.

## Success criteria

- [ ] `deploy.py` runs end to end: iterations → validation → advice with post-check → report JSON
- [ ] With `--inject-error` the validation catches both errors in iteration 0, and the last iteration has passed
- [ ] All six `qradar-*` agents are visible in the Foundry portal as persistent agents
- [ ] (Optional) The linear workflow has been created (SDK or portal) and tested with data inline. This may fail
  because portal workflows are phased out; Part A is the real Q-Radar
- [ ] You can explain why the full orchestration lives in Python
