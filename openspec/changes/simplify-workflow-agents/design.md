# Design: replace the Market Research and Financial agents with code

## Context

`QRadarRun` in `qradar/challenge-4-deploy/pipeline.py` is one run split into named steps (`begin`,
`start_iteration`, `research`, `run_trend`, `run_financial`, `collect`, `validate`, `decide`, `advise`,
`report`). Three front ends drive those same steps, which is why logic and tests are shared:

1. `run_qradar()` / `deploy.py` — the CLI,
2. `qradar_workflow.py` — one Agent Framework `Executor` per step, with conditional edges for the feedback loop,
3. `qradar_dashboard.py` + `dashboard/index.html` — the custom web dashboard, and the Streamlit app.

Any change to the step list touches all three. The design therefore aims to change step *bodies*, not the step
*API*.

The deterministic substitutes already exist and already run:

```
research()        line 241  res = runner.run(A.AGENTS["research"], ...)      <- LLM
                  line 244  A.run_research_guard(ctx, self.queries)          <- runs regardless
                  line 246  ... or A.coverage_notes(ctx)                     <- fallback
report()          line 431  "research": {"coverage_notes": A.coverage_notes(ctx), ...}
                                                          the report never reads the agent's notes

run_financial()   line 264  res = runner.run(A.AGENTS["financial"], ...)     <- LLM
                  line 266  self.results["financial"].append(res)            <- only consumer, never read
collect()         line 285  ensure_financial(ctx, self.roles, ...)           <- every margin + C-FIN claim
report()          line 436  "financial": {r: ctx.financial[r] ...}           <- reads the context store
```

Constraints from the root `CLAUDE.md`: everything written is **English only**, and new or substantially changed
code is **object-oriented** — move behaviour onto a class rather than adding free functions, but do not refactor
unrelated code.

## Goals / Non-Goals

**Goals:**

- Remove the two LLM calls that contribute nothing to the report, with identical offline run output.
- Keep the step API of `QRadarRun` intact so all three front ends keep working.
- Keep both steps visible in the workflow graph, marked as deterministic, so the dashboard shows *where the model
  is actually used* rather than hiding the work.
- Keep both agent specifications deployable, so Challenge 1 and the portal demo are unaffected.

**Non-Goals:**

- Changing the feedback-loop iteration cap (separate change, larger saving, needs its own measurement).
- Merging Validation layer 2 with the Orchestrator decision.
- Gating the Trend Agent's classification loop.
- Touching the claim/source/validation chain, the hygiene layer, or any prompt text.

## Decisions

### D1. Swap step bodies; do not remove steps

`research()` and `run_financial()` keep their names, signatures and return shapes. Only the LLM call is removed.

*Why:* the step names appear in all three front ends, in the root `CLAUDE.md` architecture section, and in the
tests. Removing a step would ripple through the workflow executors, the dashboard node ids and the step tests at
once. Swapping a body is a local change with a one-commit revert.

*Alternative considered:* delete `run_financial()` and let `collect()` do the work. Rejected — it makes the
Financial node in the graph impossible to keep (D3) and breaks the step list documented in `CLAUDE.md`.

### D2. Keep both agent specifications in the registry

`A.AGENTS` keeps all six entries. No prompt is deleted, `spec_hash` is unchanged, and
`ensure_agents(list(A.AGENTS.values()))` still deploys all six.

*Why:* Challenge 1's stated deliverable is a working Market Research Agent; `portal_workflow.py` hard-codes
`A.AGENTS["research"].name` in its four-step linear demo; and Challenge 3's evaluation can still exercise either
agent through `call_agent`. The production pipeline simply stops routing through them. This also keeps the
offline twins (`offline_research`, `offline_financial`) meaningful, since they are the `offline=` callables on
those specs.

*Trade-off:* a reader of `agents.py` sees six specs but only four run in production. Mitigated by a comment on
each spec and a line in the architecture docs.

### D3. Keep both nodes in the graph, marked deterministic; make the chain linear

```
BEFORE                                     AFTER

orchestrator_start   [code]                orchestrator_start   [code]
        |                                          |
market_research      [LLM]                 market_research      [code]
        |---- fan out ----|                        |
 trend_analysis [LLM]  financial [LLM]     trend_analysis       [LLM]
        |---- fan in -----|                        |
   validation        [LLM]                 financial            [code]
        |--- loop ---|                             |
orchestrator_decide  [LLM]                 validation           [LLM]
        |            |                             |--- loop ---|
   strategy          [LLM]                 orchestrator_decide  [LLM]
                                                   |            |
                                              strategy          [LLM]
```

The fan-out/fan-in pair becomes a single chain. Node count is unchanged at seven; LLM nodes drop from six to
four.

*Why keep the nodes:* a graph in which some nodes are LLM and some are deterministic *is* the point being
demonstrated. A graph that silently drops two boxes looks like deleted features rather than a deliberate design.
The work still happens and should still be on screen.

*Why drop the fan-out:* all 42 `estimate_margin` calls in the measured run take 41 ms in total. There is nothing
left to overlap, and the `ThreadPoolExecutor` plus `contextvars.copy_context()` propagation in
`analyse_parallel()` exists only for that overlap.

*Alternative considered:* delete both nodes (five-node graph). Rejected for the reason above.
*Alternative considered:* keep the fan-out with one deterministic branch. Rejected — it keeps concurrency
machinery and a harder layout for no measurable gain.

### D4. Move collection behaviour onto a `MarketCollector` class

`run_research_guard()`, `coverage_notes()` and `default_queries()` are free functions in `agents.py` that
together form one responsibility: turning a query list into de-duplicated records plus coverage notes. They
become a `MarketCollector` holding the `RunContext`, with `queries(page)`, `collect(queries)` and
`coverage_notes()`.

*Why:* `CLAUDE.md` requires behaviour to move onto a class when the module is touched, and the name
"research guard" becomes wrong once it is the only path rather than a backstop.

*Scope limit:* only those three functions move. `agents.py` is not otherwise reorganised.

### D5. Margin estimation becomes a method on `QRadarRun`

`ensure_financial()` is a five-line module function that mutates `QRadarRun` state. It becomes a private method.
A separate class for five lines would not earn its keep; moving it onto the class that owns the state satisfies
the object-oriented rule without inventing a type.

`run_financial()` calls it, and `collect()` keeps calling it too — the method is idempotent (it skips a role
whose margin already exists for the current iteration), so the second call is free.

### D6. De-duplicate unconditionally after collection

`run_research_guard()` only runs `dedupe` when at least one query was missing from the search log. As the sole
collection path that is a latent bug: a re-run iteration whose queries are all already in the log would skip
de-duplication, where the agent would have called it. `MarketCollector.collect()` therefore always
de-duplicates both datasets after collecting.

### D7. No change to metrics or the dashboard cost panel

`agent_metrics()` already skips agents with no calls (`if not items: continue`), and the dashboard iterates
`report["metrics"]["per_agent"].items()`. The two removed agents simply stop appearing. `AGENT_LABELS` keeps its
entries so that a replayed older run still renders correctly.

## Risks / Trade-offs

- **Collection diverges from the old agent path** -> the first task is a characterisation test: capture the
  current offline run's search log, record counts and claim set, then assert they are unchanged afterwards.
- **Skipped de-duplication on a repeat iteration** (D6) -> de-duplicate unconditionally, and cover it with a test
  that runs an iteration whose queries are all already in the search log.
- **Hand-tuned dashboard layout breaks** -> `NODES` carries explicit x/y coordinates and `EDGES` has a
  special-cased loop path from `orchestrator_decide` to `market_research`. Re-layout must be checked in the
  browser, not only in tests.
- **Node ids drift from executor ids** -> the dashboard lights nodes from `executor_id` in the progress stream.
  A test asserts that the dashboard's node id set equals the workflow's executor id set.
- **Committed evaluation results go stale** -> `challenge-3-evaluate/results/latest.json` and the RESULTS block
  in its README quote 130,226 tokens for Q-Radar. Re-run offline where possible and note that the Foundry figures
  predate this change.
- **Docs claim "1 orchestrator + 5 specialists" and a parallel branch** -> `CLAUDE.md`, `QRADAR-DEVUI.md`,
  `wrapup.md` and the challenge READMEs all need the new count and shape.
- **Reviewers may read this as deleting features** -> the proposal, the graph legend and the architecture note
  all state that the agents remain defined, deployable and demonstrated in Challenge 1.

## Migration Plan

This is a prototype with no deployed consumers, so there is no data or API migration.

1. Land the characterisation test first, on the current code, so it fails loudly if behaviour moves.
2. Change `pipeline.py`, then the workflow executors, then the dashboard — each independently runnable.
3. Verify offline parity, then one Foundry run to record the new token and cost figures.
4. Update the docs last, with the measured numbers rather than estimates.

**Rollback:** both agent specifications, prompts and offline twins stay in the tree, so reverting is a single
`git revert` of the pipeline and workflow commits; no redeployment is required because `spec_hash` never changed.

## Open Questions

- Should the dashboard label a deterministic node with its measured duration (for example "41 ms") to make the
  contrast explicit, or is a legend enough?
- Should `challenge-3-evaluate` gain a third comparison column (Q-Radar before / Q-Radar after / baseline), or is
  a re-run of the existing two columns sufficient for the presentation?
- Does the presentation still need the "parallel branch" talking point, or is "we measured our agents and removed
  the ones that earned nothing" the stronger story?
