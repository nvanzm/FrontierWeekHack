# Deploy: full orchestration

The agents run as one process. **Part A** is the real Q-Radar (full orchestration in Python); **Part B** is an optional,
simplified linear workflow in the Foundry portal.

## Part A: full orchestration

| File (in `backend/`) | Contents |
|---|---|
| `qradar_core/pipeline.py` | `QRadarRun` (one method per step) and `run_qradar()` (the loop around it) |
| `cli/deploy.py` | CLI: deploy agents, call `run_qradar()`, show the report |

`QRadarRun` is split into steps so other drivers can call them; the Agent Framework workflow in `workflow/` does
([workflow.md](./workflow.md)). There is one implementation of the logic.

```
ensure_agents_deployed()                    all 6 agents (qradar-*), new version only on a new hash
run_qradar()
  iteration 0: Market Research (16 roles, page 1, vacancies + tenders)
     Trend Analysis || Financial            threads, trace context copied
     Validation: layer 1 (code) + layer 2 (LLM)
        not reliable? -> Orchestrator (LLM) picks additional research from the offered options
  iterations 1 and 2: only the chosen research + recalculation        (max 2)
  Strategy (validated claims only) -> post-check per recommendation -> 1 retry with feedback
  report JSON -> backend/runs/<run_id>.json and latest.json
```

**Feedback loop:** layer 1 returns `needs_more_research` (roles with n < 30 or a source not yet exhausted) and errors
(wrong number, unknown or missing source). The Orchestrator agent chooses among those options; code ensures it only picks
existing ones, within `QRADAR_EXTRA_RESEARCH_BUDGET`. After at most 2 iterations Q-Radar continues with the claims that
*are* validated and caps the confidence, visibly in the report.

```bash
cd qradar/backend
python -m cli.deploy --offline --inject-error       # no Azure
python -m cli.deploy --inject-error                 # Foundry: Part A and Part B
python -m cli.deploy --question "Where should we invest?" --skip-workflow
```

Foundry needs more TPM than the template's default (see [setup.md](./setup.md#increase-capacity-tpm)). Expected offline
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

## Part B: linear portal workflow (optional, may fail)

> [!WARNING]
> According to the docstring of `WorkflowAgentDefinition` in the installed SDK (`azure-ai-projects` 2.11.0), Foundry stops
> supporting workflows from **1 December 2026**; new workflows should use Microsoft Agent Framework. Not verified in the
> portal. `deploy.py` catches a Part B error and carries on (`--skip-workflow` skips it).

`qradar_core/portal_workflow.py` creates a workflow agent (Research -> Trend -> Validation -> Strategy) and runs it in the
background with all data inline in the prompt (selected validated claims of the last run) and the instruction not to
call tools. Settings: `WORKFLOW_AGENT_NAME` (default `qradar-linear-workflow`) and `QRADAR_WORKFLOW_POLL_S` (default
240) in `.env`.

| | Python orchestration | Portal workflow |
|---|---|---|
| Order | Research -> (Trend \|\| Financial) -> Validation -> loop -> Strategy | Linear |
| Tools | Yes, full function-call loop | No, data inline |
| Feedback loop, Financial Agent | Yes | No |
| Validation | Layer 1, layer 2 and post-check | LLM verdict only |
| Use | The real Q-Radar, dashboard, evaluation | Demo of Foundry workflows |

## Production options (not built)

- Weekly Azure Container Apps Job running `python -m cli.deploy --skip-workflow` with `QRADAR_DATA_MODE=live`, with the
  dashboard API as a Container App using managed identity.
- CI gate: `pytest` and `python -m cli.evaluate --offline` on every PR; block the merge if "% claims with a valid
  source" drops below 100% or an attack case fails.

## Done when

- [ ] `deploy` runs end to end: iterations, validation, advice with post-check, report JSON
- [ ] With `--inject-error`, validation catches both errors in iteration 0 and the last iteration passes
- [ ] (Foundry) the six `qradar-*` agents are visible in the portal
