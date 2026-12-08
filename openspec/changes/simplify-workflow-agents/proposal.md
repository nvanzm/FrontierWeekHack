# Simplify the Q-Radar workflow: replace two redundant agents with code

## Why

A measured Foundry run (`qradar/challenge-2-monitor/traces/20261204-110123-51888d.json`) shows that two of the six
Q-Radar agents cost tokens and latency without contributing anything to the report:

| agent | tokens | % of run | latency | what it contributes to the report |
|---|---:|---:|---:|---|
| Market Research | 32,143 | 31.1% | 42.6 s | nothing — the report calls `A.coverage_notes(ctx)` directly |
| Financial | 1,893 | 1.8% | 30.2 s | nothing — `self.results["financial"]` is written and never read |

Both already have deterministic substitutes that run on **every** iteration regardless of what the agent did:
`A.run_research_guard()` executes any search the agent skipped, and `ensure_financial()` calls `estimate_margin`
for every role. In the measured run the guard reported `guard_executed: 0` in all three iterations — the Market
Research Agent never once deviated from the query list `default_queries()` already computes.

The cost is disproportionate. The entire deterministic tool layer of that run — 85 tool calls covering every
search, dedupe, statistic and margin — executes in **983 ms**. All 42 `estimate_margin` calls together take
**41 ms**; the Financial Agent spends 30.2 seconds wrapping them.

Now is the right moment: the new custom dashboard (`qradar-workflow/.../qradar_dashboard.py` +
`dashboard/index.html`) renders the workflow graph, per-agent tokens and estimated euro cost on screen. Every node
removed here is a node the audience no longer has to be told to ignore, and the per-agent cost panel becomes the
argument for the design rather than an embarrassment.

Removing an agent that earns nothing is also the thesis of Q-Radar stated in its own architecture notes — *the LLM
never produces numbers* — applied to the orchestration layer itself.

### Measured after the change

One Foundry run on the same synthetic data, with the same three iterations
(`qradar/challenge-4-deploy/runs/20261208-173900-e756fe.json`, 2026-12-08), against that baseline:

| | before (`20261204-110123-51888d`) | after (`20261208-173900-e756fe`) | change |
|---|---:|---:|---:|
| agent calls | 16 | 10 | −37.5% |
| tokens | 103,451 | 70,345 | **−32.0%** |
| summed agent latency | 171.1 s | 77.0 s | −55.0% |
| wall clock | 141.7 s | 78.4 s | −44.7% |
| cost at € 2 / € 8 per 1M | € 0.2757 | € 0.1759 | −36.2% |

Tokens per agent: Market Research 32,143 → 0, Financial 1,893 → 0, Trend 38,521 → 42,405, Strategy 19,320 →
17,884, Validation 7,217 → 6,281, Orchestrator 4,357 → 3,775. Neither run used a fallback.

Two caveats, so the number is not read as more precise than it is:

- **The agents that remain vary from run to run.** A second Foundry run that same afternoon
  (`20261208-173054-e1a9f1.json`) landed at 73,620 tokens, −28.8%. What this change removes is fixed: the 34,036
  tokens the two agents spent, 32.9% of the baseline. The Trend Agent's classification loop then moves the total
  by a few points either way, so the reduction sits *on* the 30% target in the spec rather than safely above it.
- **The baseline predates the English translation** (commit `e5402e5`, 2026-12-08) and therefore ran with the
  Dutch prompts, so a small part of the token difference is wording rather than orchestration.

Offline the two versions are identical value for value — the same records, search log, claims, statistics and
recommendations — and only `metrics.per_agent` loses its `research` and `financial` entries.

## What Changes

- **Market Research Agent is removed from the production pipeline.** `QRadarRun.research()` keeps
  `run_research_guard()` and `A.coverage_notes()` and drops the LLM call. With an empty search log the guard
  executes every query plus both dedupes, which is exactly what `offline_research` does today.
- **Financial Agent is removed from the production pipeline.** `QRadarRun.run_financial()` is deleted;
  `ensure_financial()` inside `collect()` already produces every margin and every `C-FIN` claim.
- **`analyse_parallel()` is removed.** The `ThreadPoolExecutor` and `contextvars` propagation exist only to overlap
  Trend with Financial. With Financial at 41 ms of deterministic work there is nothing to overlap; the driver calls
  `run_trend()` directly.
- **The Agent Framework graph loses two LLM nodes.** `MarketResearch` becomes a deterministic executor, the
  `Financial` executor is deleted, and the fan-out/fan-in pair becomes a single edge.
- **The dashboard graph is re-laid-out.** `NODES` and `EDGES` in `dashboard/index.html` are hand-positioned; the
  `financial` node goes and `trend_analysis` moves onto the centre line. Deterministic nodes are rendered
  distinctly from LLM nodes so the graph shows where the model is actually used.
- **The agent specs stay in `A.AGENTS`.** Both agents remain defined, deployable and version-hashed, so
  `challenge-1-build/agents.py` still demonstrates a real Market Research Agent end-to-end and
  `portal_workflow.py` still builds its four-step linear demo. **No prompt is deleted.**
- **NOT BREAKING for the report contract.** `report()` keeps every key, including `metrics.per_agent`; the removed
  agents simply stop appearing in it.

## Capabilities

### New Capabilities
- `workflow-orchestration`: which Q-Radar steps run as LLM agents and which run as deterministic code, the shape of
  the resulting graph, and the guarantee that removing an agent does not change the report contract.

### Modified Capabilities
<!-- None. openspec/specs/ is empty; this is the first capability in the repo. -->

## Impact

**Changed**
- `qradar/challenge-4-deploy/pipeline.py` — `research()`, `run_financial()`, `analyse_parallel()`, and the
  `run_qradar()` driver loop.
- `qradar-workflow/src/agent-framework-workflows-responses/qradar_workflow.py` — `MarketResearch` and `Financial`
  executors, `build_workflow()` edges, the workflow description string.
- `qradar-workflow/src/agent-framework-workflows-responses/dashboard/index.html` — `NODES`, `EDGES`, the
  special-cased loop edge, and node styling for deterministic steps.
- `qradar-workflow/src/agent-framework-workflows-responses/qradar_dashboard.py` — `AGENT_LABELS`.
- `qradar/challenge-4-deploy/README.md`, `qradar-workflow/QRADAR-DEVUI.md`, root `CLAUDE.md` architecture section,
  `qradar/wrapup.md` — all describe "1 orchestrator + 5 specialists" and the parallel branch.

**Tests**
- `qradar/tests/test_pipeline.py`, `test_qradar_run_steps.py`, `test_entrypoints.py`, `test_agents_robustness.py`
  (asserts on the financial agent), and
  `qradar-workflow/src/agent-framework-workflows-responses/tests/test_qradar_workflow.py`.

**Unchanged**
- Every prompt, every `AgentSpec`, `spec_hash`, and Foundry deployment via `ensure_agents(list(A.AGENTS.values()))`.
- The claim/source/validation chain: `validate_layer1`, the number guard, `validate_advice`, and the
  `qradar.claim` → `call_id` trace spans Challenge 2 is built on.
- Challenge 1's deliverable and Challenge 3's evaluation harness, including the baseline comparison.

**Out of scope** (separate changes, each with its own measurement)
- Capping the feedback loop at one iteration (the largest single saving, ~65%).
- Merging Validation layer 2 with the Orchestrator decision into one `review` agent.
- Gating the Trend Agent's classification loop on `n_remaining` (it classified 3 of 907 records).
