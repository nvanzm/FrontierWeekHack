# Tasks

Commands are from the root `CLAUDE.md`. `PY` is
`qradar-workflow/src/agent-framework-workflows-responses/.venv/Scripts/python.exe`; core tests run from `qradar/`,
workflow tests from `qradar-workflow/src/agent-framework-workflows-responses/`.

## 1. Lock current behaviour before changing it

- [x] 1.1 Record a baseline offline run: `python qradar/challenge-4-deploy/deploy.py --offline` and copy
      `runs/latest.json` to a scratch file outside the repo.
- [x] 1.2 Add a characterisation test in `qradar/tests/test_pipeline.py` asserting, for an offline run, the
      per-dataset record counts, the length and contents of `ctx.search_log`, and the sorted claim ids.
- [x] 1.3 Add a test asserting that a repeat iteration whose queries are all already in `ctx.search_log` still
      de-duplicates both datasets (covers design D6; expected to fail until 2.2).
- [x] 1.4 Run `$PY -m pytest -q` from `qradar/` and confirm 1.2 passes and 1.3 fails for the stated reason.

## 2. Collection becomes deterministic

- [x] 2.1 Add a `MarketCollector` class in `qradar/challenge-1-build/agents.py` holding the `RunContext`, with
      `queries(page)`, `collect(queries)` and `coverage_notes()`, built from the bodies of `default_queries()`,
      `run_research_guard()` and `coverage_notes()` (design D4).
- [x] 2.2 Make `MarketCollector.collect()` de-duplicate both datasets unconditionally after collecting, and
      return the list of queries it executed (design D6).
- [x] 2.3 Keep `default_queries()`, `run_research_guard()` and `coverage_notes()` as thin wrappers that delegate
      to `MarketCollector`, so `agents.py` `main()` and the tests keep working.
- [x] 2.4 Rewrite `QRadarRun.research()` in `qradar/challenge-4-deploy/pipeline.py` to use `MarketCollector` and
      drop the `A.AGENTS["research"]` call, keeping the same return shape (design D1).
- [x] 2.5 Run `$PY -m pytest -q` from `qradar/`; 1.3 now passes and 1.2 still passes.

## 3. Margin estimation becomes deterministic

- [x] 3.1 Move `ensure_financial()` onto `QRadarRun` as a private method and update both call sites
      (design D5).
- [x] 3.2 Rewrite `QRadarRun.run_financial()` to call that method instead of `A.AGENTS["financial"]`, keeping
      its return shape.
- [x] 3.3 Remove `QRadarRun.analyse_parallel()` and its `concurrent.futures` / `contextvars` imports; call
      `run_trend()` then `run_financial()` directly in the `run_qradar()` driver loop (design D3).
- [x] 3.4 Retarget `qradar/tests/test_agents_robustness.py::test_financial_*` at the agent specification and its
      offline twin rather than the pipeline step, since the spec stays in the registry (design D2).
- [x] 3.5 Add a comment on the `research` and `financial` entries of `A.AGENTS` stating they are deployed and
      demonstrated in Challenge 1 but not routed through by the production pipeline.
- [x] 3.6 Run `$PY -m pytest -q` from `qradar/` and `ruff check qradar`; both clean.

## 4. Verify offline parity

- [x] 4.1 Run `python qradar/challenge-4-deploy/deploy.py --offline` and diff the new `runs/latest.json` against
      the 1.1 baseline, ignoring `run_id`, timestamps, `metrics` and `trace_id`.
- [x] 4.2 Confirm `metrics.per_agent` no longer contains `research` or `financial`, and that every other key of
      the report is present and unchanged in shape.
- [x] 4.3 Run `python qradar/challenge-4-deploy/deploy.py --offline --inject-error` and confirm the injected
      error is still caught by layer 1.

## 5. Agent Framework workflow graph

- [x] 5.1 Change `MarketResearch` in `qradar_workflow.py` so its handler calls the deterministic research step,
      and update its docstring to say it runs deterministically.
- [x] 5.2 Change `Financial` the same way, and mark both executors with an attribute the dashboard can read to
      tell deterministic nodes from LLM nodes.
- [x] 5.3 Replace `add_fan_out_edges` / `add_fan_in_edges` in `build_workflow()` with the linear chain
      `market_research -> trend_analysis -> financial -> validation` (design D3).
- [x] 5.4 Update the workflow `description` string: no parallel branch, and the new count of LLM agents.
- [x] 5.5 Update `tests/test_qradar_workflow.py` for the new edges, and add a test that every executor is
      reachable from the start executor and every edge connects two existing executors.
- [x] 5.6 Run `.venv/Scripts/python.exe -m pytest tests -q` from the workflow project; clean.

## 6. Dashboard

- [x] 6.1 Re-lay-out `NODES` in `dashboard/index.html`: drop the fan-out positions, put every node on the centre
      line, and keep `orchestrator_decide` on its loop row.
- [x] 6.2 Update `EDGES` to the linear chain and re-point the special-cased loop path from `orchestrator_decide`
      to `market_research`.
- [x] 6.3 Add a `kind` field (`llm` or `code`) per node and style deterministic nodes distinctly; add a legend
      entry explaining the distinction.
- [x] 6.4 Add a test (or an assertion in the workflow tests) that the dashboard node id set equals the workflow
      executor id set.
- [x] 6.5 Start `.venv/Scripts/python.exe qradar_dashboard.py`, run one offline question end to end, and confirm
      the graph lights up node by node, the loop edge highlights, and no node overlaps another.
- [x] 6.6 Open a saved run with `?run=<id>` from before the change and confirm the view still renders.

## 7. Measure and document

- [x] 7.1 Run one Foundry run (`QRADAR_BACKEND=foundry`) and record total tokens, per-agent tokens, latency and
      the dashboard's euro cost.
- [x] 7.2 Confirm the measured reduction against the 103,451-token / 141.7-second baseline meets the 30% target
      in the spec; record the real figures.
- [x] 7.3 Update the architecture section of the root `CLAUDE.md`: new flow, new LLM-agent count, no parallel
      branch, and the note that two specifications stay deployable but unused by the pipeline.
- [x] 7.4 Update `qradar-workflow/QRADAR-DEVUI.md` with the new graph.
- [x] 7.5 Update `qradar/wrapup.md` and the challenge-4 README where they say "1 orchestrator + 5 specialists"
      and describe the parallel branch.
- [x] 7.6 Add a note to `qradar/challenge-3-evaluate/results/judge_manual_review.md` (or the README RESULTS
      block) that the committed Foundry figures predate this change, and re-run offline metrics if cheap.
- [x] 7.7 Record the before/after numbers in `proposal.md` under Why, replacing the estimates with measurements.
