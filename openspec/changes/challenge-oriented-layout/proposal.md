## Why

The hackathon may be assessed per challenge, but Q-Radar is the only scenario in this repository that no longer
shows its challenges. `factory/`, `claims/` and `callcenter/` each keep `challenge-0-setup/` through
`challenge-4-deploy/`; since commit `eff0ce8` Q-Radar is organised by architecture layer instead. The challenge
progression survives only as doc filenames (`docs/setup.md` … `docs/deploy.md`), and nothing maps "challenge N" to
the code that answers it, the command that runs it and the evidence that it passed.

Reverting naively would undo what that restructure bought. The old layout kept the shared package inside
`challenge-1-build/`, so every other challenge reached sideways into it through **10 `sys.path.insert` lines**. The
template avoids that problem by duplicating its ~100 lines of shared code into each challenge; Q-Radar cannot, because
`qradar_core/` is 4,757 lines across 21 modules used by four challenges and the test suite. This change therefore
restores the challenge layout *and* makes the shared package installable, so the hacks do not come back.

## What Changes

- **`qradar/` adopts the template's scenario shape**: `README.md`, `cleanup.sh`, `wrapup.md`, `images/`, and
  `challenge-0-setup/` through `challenge-4-deploy/`.
- **Each challenge folder holds its own runnable entry point**, as in the template: the five `cli/*.py` programs move
  to the challenge they belong to, and each `docs/<name>.md` returns to `challenge-N-*/README.md`, where it came from.
- **`qradar_core/`, `data/` and `tests/` stay shared at the scenario root.** This is a deliberate, documented
  deviation from the template: four challenges and the test suite depend on them, and 21 modules cannot be duplicated
  five times the way the template duplicates its two agent definitions.
- **`qradar/pyproject.toml` gains a `[project]` table** so `qradar_core` and the challenge entry points are installed
  (`pip install -e qradar/`) rather than found by path manipulation. This must land *before* anything moves.
- **All nine hardcoded path assumptions are replaced** by package-relative or installed-package lookups, removing the
  three `sys.path.insert` lines that remain today instead of adding five new ones.
- **`challenge-4-deploy/README.md` documents the portal substitution**: the Agent Framework workflow and the React
  dashboard stand in for the Foundry portal designer, playground, run history and traces. `portal_workflow.py` stays,
  including the attempt and its real error.
- **BREAKING**: every documented path and command changes (`python -m cli.deploy` → the challenge entry points).
  `CLAUDE.md`, `qradar/README.md`, both `.gitignore` files and all cross-document links must be updated in the same
  change.

## Capabilities

### New Capabilities

- `challenge-navigation`: each of the five challenges is independently discoverable, documented and runnable from its
  own folder, with stated success criteria and the evidence that they are met, without the layout forcing shared code
  into a challenge folder or reintroducing path manipulation.

### Modified Capabilities

<!-- None. `openspec/specs/` is empty, and this change alters repository layout and entry points, not the behaviour
     of the pipeline, the agents or the validation. A run produces the same report before and after. -->

## Impact

**Hardcoded paths that break (9).** Each assumes the current depth or sibling layout:

| File | Assumption |
|---|---|
| `qradar_core/env.py:26` | `parents[3]` is the repository root |
| `qradar_core/config.py:10` | `parents[1]` is the backend folder |
| `cli/generate_mock_data.py:30` | `parents[1]/data` |
| `cli/monitor.py:24` | `parents[1]/traces` |
| `cli/evaluate.py:33,816` | `parents[1]`; rewrites the RESULTS block in `docs/evaluate.md` |
| `tests/conftest.py:7`, `tests/test_entrypoints.py:14` | `parents[1]` on `sys.path` |
| `workflow/qradar_dashboard.py:35` | `parents[1]/frontend` for the built dashboard |
| `workflow/qradar_workflow.py:43` | `QRADAR_DIR/"backend"` on `sys.path` |
| `workflow/tests/test_qradar_workflow.py:98` | `parents[2]/frontend/src/domain/WorkflowGraph.ts` (the llm/code sync test) |

**Also affected**: `CLAUDE.md` (every command), `qradar/README.md`, `qradar/backend/.gitignore` and
`qradar/frontend/.gitignore`, the four dead `qradar/challenge-*` rules still in the root `.gitignore`, the
`--write-readme` target in `cli/evaluate.py`, and the frontend build output that `qradar_dashboard.py` serves.

**Not affected**: the pipeline, the agents, validation, the workflow graph and the report contract. No runtime
behaviour changes; `pytest` (299 backend + 16 workflow tests) must pass unchanged apart from path fixtures.

**Risk**: this is a large rename in one commit. Git rename detection (`-M`) keeps the history followable, as it did
for `eff0ce8`, but reviewers should read the diff with `--find-renames`.
