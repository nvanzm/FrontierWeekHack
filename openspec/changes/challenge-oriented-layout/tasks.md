## 1. Make the shared package installable (no files move yet)

- [x] 1.1 Add a `[project]` table and a build backend to `qradar/backend/pyproject.toml`, declaring `qradar_core` and
      `cli` as packages; keep the existing `[tool.ruff]` and `[tool.pytest.ini_options]` sections
- [x] 1.2 Install it editable (`pip install -e qradar/backend` with the workflow venv) and record the command in
      `CLAUDE.md`
- [x] 1.3 Delete the `sys.path.insert` in `qradar/backend/tests/conftest.py:9` and confirm the backend suite still
      collects
- [x] 1.4 Delete the `sys.path.insert` in `qradar/workflow/qradar_workflow.py:43` and in
      `qradar/workflow/tests/test_qradar_workflow.py:19`
- [x] 1.5 **Checkpoint**: 299 backend tests and 16 workflow tests green with nothing moved

## 2. Scenario root scaffolding

- [x] 2.1 Create the five empty challenge folders `qradar/challenge-0-setup` … `qradar/challenge-4-deploy`
- [x] 2.2 Move `qradar/infra/cleanup.sh` to `qradar/cleanup.sh` and `qradar/docs/wrapup.md` to `qradar/wrapup.md`
- [x] 2.3 Create `qradar/images/` for the evidence screenshots
- [x] 2.4 Move `qradar/backend/pyproject.toml` to `qradar/pyproject.toml`, adjusting the package paths it declares

## 3. Documentation back to the challenges

- [x] 3.1 Move `docs/setup.md` to `challenge-0-setup/README.md`
- [x] 3.2 Move `docs/build.md` to `challenge-1-build/README.md`
- [x] 3.3 Move `docs/monitor.md` to `challenge-2-monitor/README.md`
- [x] 3.4 Move `docs/evaluate.md` to `challenge-3-evaluate/README.md`, keeping the `RESULTS:START` / `RESULTS:END`
      markers intact
- [x] 3.5 Merge `docs/deploy.md` and `docs/workflow.md` into `challenge-4-deploy/README.md`
- [x] 3.6 Leave `docs/scenario-design.md` and `docs/research/` in `qradar/docs/`; fix every cross-document link that
      the moves broke
- [x] 3.7 Give each challenge README the agreed sections: objective, success criteria with evidence links, what we
      built, one command, deviation

## 4. Entry points into their challenges

- [x] 4.1 Move `infra/deploy.sh` and `infra/.env.template` to `challenge-0-setup/`; remove the now-empty `infra/`
- [x] 4.2 Move `cli/check_sources.py` and `cli/generate_mock_data.py` to `challenge-1-build/`
- [x] 4.3 Extract the `__main__` demo from `qradar_core/agents.py` into `challenge-1-build/agents.py`, leaving the
      agent definitions in the package
- [x] 4.4 Move `cli/monitor.py` to `challenge-2-monitor/monitor.py`
- [x] 4.5 Move `cli/evaluate.py` to `challenge-3-evaluate/evaluate.py`
- [x] 4.6 Move `cli/deploy.py` to `challenge-4-deploy/deploy.py`
- [x] 4.7 Thin each entry point to argument handling, a call into `qradar_core`, and output; move anything else into
      the package
- [x] 4.8 Remove the now-empty `cli/` package

## 5. Shared code to the scenario root, and the nine path fixes

- [x] 5.1 Move `backend/qradar_core/` to `qradar/qradar_core/`
- [x] 5.2 Move `backend/data/` to `qradar/data/` and `backend/tests/` to `qradar/tests/`; remove the now-empty
      `backend/`
- [x] 5.3 Fix `qradar_core/env.py:26` — `parents[3]` no longer reaches the repository root
- [x] 5.4 Fix `qradar_core/config.py:10` — `BACKEND_DIR` becomes the scenario root
- [x] 5.5 Fix the data and traces paths in `generate_mock_data.py:30` and `monitor.py:24`
- [x] 5.6 Fix `evaluate.py:33` and the `--write-readme` target at `evaluate.py:816`, which now writes
      `challenge-3-evaluate/README.md`
- [x] 5.7 Fix `tests/conftest.py:7` and `tests/test_entrypoints.py:14`, and point `test_entrypoints.py` at the new
      entry point locations
- [x] 5.8 Move `backend/.gitignore` rules (`runs/`, `traces/`, `results/latest.json`) to the scenario root

## 6. Workflow and dashboard into challenge 4

- [x] 6.1 Move `qradar/workflow/` to `challenge-4-deploy/workflow/`
- [x] 6.2 Move `qradar/frontend/` to `challenge-4-deploy/dashboard/`, keeping its `.gitignore`
- [x] 6.3 Fix `qradar_dashboard.py:35` — the built app is now `../dashboard/dist`
- [x] 6.4 Fix `workflow/tests/test_qradar_workflow.py:98`, which reads `WorkflowGraph.ts` to keep the llm/code node
      kinds in sync
- [x] 6.5 Move `qradar_core/portal_workflow.py` to `challenge-4-deploy/portal_workflow.py` and update
      `tests/test_portal_workflow.py`
- [x] 6.6 Rebuild the frontend from its new location and confirm the dashboard serves at :8091

## 7. Challenge 4 write-up

- [x] 7.1 Run the Foundry deploy once without `--skip-workflow` and capture the real portal error verbatim
- [x] 7.2 Write the deviation section: which part of the challenge the Agent Framework workflow satisfies, and the
      captured error
- [x] 7.3 Write the substitution table mapping designer, playground, run history and traces to their counterparts
- [x] 7.4 Capture the evidence screenshots into `challenge-4-deploy/images/`: the running graph, the usage panel, the
      portal error
- [x] 7.5 State the comparison in matching units — agents against agents, steps against steps — not nodes against
      agents

## 8. Repository-wide references

- [x] 8.1 Rewrite `qradar/README.md`: challenge table first, then the stated deviation with its reason, then
      architecture
- [x] 8.1b Keep the dashboard start command in the `qradar/README.md` quick start, so the demo entry point stays one
      line from the top even though the code now sits under challenge 4 (D4)
- [x] 8.2 Update every command and path in `CLAUDE.md`
- [x] 8.3 Remove the four dead `qradar/challenge-*` rules from the root `.gitignore` and add whatever the new layout
      needs
- [x] 8.4 Grep the repository for remaining `backend/`, `cli.`, `docs/setup.md` style references and fix them

## 9. Guard the invariants

- [x] 9.1 Add a test asserting no `sys.path` modification exists under `qradar/`
- [x] 9.2 Add a test asserting no module outside a challenge folder imports from a challenge folder, and that no
      challenge imports from another
- [x] 9.3 Confirm both tests fail when the invariant is deliberately broken

## 10. Acceptance

- [x] 10.1 Full test suite green: backend and workflow, no test deleted or skipped
- [x] 10.2 `ruff check .` clean from the new root
- [x] 10.3 One offline run with the demo error produces the same iterations, validation outcome and recommendations
      as a run recorded before the change
- [x] 10.4 `--write-readme` rewrites the RESULTS block in its new location
- [x] 10.5 Each of the five challenges runs from its own folder with the command its README gives
- [ ] 10.6 Review the diff with `git show -M` and confirm it renders as renames, in a single commit with no behaviour
      change mixed in
