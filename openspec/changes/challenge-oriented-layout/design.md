## Context

Q-Radar started as the template's challenge layout and left it in two steps (`421e377`, `eff0ce8`). The reason was
concrete: `qradar_core/` lived inside `challenge-1-build/`, and challenges 2, 3, 4, the dashboard and the test suite
all needed it, so each reached sideways with `sys.path.insert` — 10 such lines in total. The restructure put the
package in `backend/` and cut that to 3.

The template gets away with code in challenge folders because its challenges are self-contained: `factory/` is 942
lines across three files with **zero** cross-folder imports. It achieves that by duplicating — `challenge-4-deploy/
deploy.py` redefines `_find_repo_root()`, `check_thresholds()`, the `FunctionTool` and both `PromptAgentDefinition`s
that `challenge-1-build/agents.py` already defines. At ~100 lines that is free. Q-Radar is 10,436 lines of Python with
4,757 in a 21-module shared package; duplication is not available.

So the constraint is not "no code in challenge folders". It is: **a shared package cannot live in a chronology
folder.** The distinction that matters is which way the import arrow points — sideways into a sibling challenge
(the disease) or down into a designated package (an ordinary import).

## Goals / Non-Goals

**Goals:**

- Each challenge is discoverable, documented and runnable from its own folder, matching the template's shape closely
  enough that someone who knows `factory/` can navigate `qradar/`.
- An assessor can go from "challenge N" to the code, the command and the evidence without reading a mapping table.
- Zero `sys.path` manipulation afterwards — fewer than today, not more.
- No runtime behaviour change. The same question produces the same report, claim for claim.

**Non-Goals:**

- Matching the template exactly. `qradar_core/`, `data/` and `tests/` will sit beside the challenges, not inside one.
- Changing the pipeline, the agents, validation, the workflow graph or the report contract.
- Resolving whether the Foundry portal workflow is retired. That question is documented in `challenge-4-deploy/`,
  not answered by this change.
- Splitting the repository or touching `factory/`, `claims/`, `callcenter/` or the docs site.

## Decisions

### D1 — Make the package installable instead of manipulating `sys.path`

`qradar/pyproject.toml` gets a `[project]` table and a build backend; development uses `pip install -e qradar/`.
Every entry point then does a plain `from qradar_core import ...` regardless of where it sits.

*Alternatives considered.* **Keep `sys.path.insert`**: rejected — spreading entry points over five folders turns
today's 3 hacks into 8, which is the state the restructure removed. **Duplicate per challenge, like the template**:
rejected — 21 modules, and five copies of `validation.py` would make the reliability claim unverifiable.

This decision is load-bearing. Without it the rest of the change is a regression.

### D2 — Shared code sits at the scenario root, beside the challenges

```
qradar/
├── README.md  cleanup.sh  wrapup.md  pyproject.toml  images/
├── challenge-0-setup/      README.md  deploy.sh  .env.template
├── challenge-1-build/      README.md  agents.py  check_sources.py  generate_mock_data.py
├── challenge-2-monitor/    README.md  monitor.py
├── challenge-3-evaluate/   README.md  evaluate.py
├── challenge-4-deploy/     README.md  deploy.py  portal_workflow.py  workflow/  dashboard/  images/
├── qradar_core/            21 modules, 4,757 lines      ← shared, documented deviation
├── data/                   taxonomy, mock data, assumptions, evaluation sets
├── tests/                  14 files, 2,679 lines
└── docs/                   scenario-design.md, research/   ← what belongs to no challenge
```

`qradar/README.md` opens with the challenge table so the deviation is the first thing an assessor reads, not a
surprise they discover.

### D3 — Challenge folders hold entry points only, never business logic

The rule that keeps this layout from eroding back into `eff0ce8`: **a file in a challenge folder may import from
`qradar_core`, but nothing may import from a challenge folder.** Entry points stay thin — argument parsing, calling
into the package, printing. The moment logic lands in a challenge folder, a second challenge will want it and the
sideways import returns.

This is enforceable rather than aspirational, so a test asserts it (see D6).

### D4 — `workflow/` and `frontend/` move into `challenge-4-deploy/` (resolved)

Challenge 4 is "Production Workflow". The Agent Framework workflow and the React dashboard *are* its deliverable,
and they are what substitutes for the Foundry portal. Leaving them at the scenario root would make
`challenge-4-deploy/` an almost empty folder pointing elsewhere — exactly the navigability problem this change exists
to fix. `frontend/` is renamed `dashboard/` there, matching what it is called in the challenge README.

*Alternative considered.* Keep both at the scenario root as shared infrastructure, on the grounds that the dashboard
visualises the whole pipeline and carries its own npm toolchain. Two measurements rejected it.

**No other challenge depends on them.** Counting references to the dashboard or `workflow/` across the five challenge
documents: `build.md` 0, `evaluate.md` 0, `monitor.md` 1, `setup.md` 1, and both of those are false positives.
`monitor.md:64` reads "Alerts and dashboards on top of them are not built" — the word, in a sentence stating they do
not exist; challenge 2's deliverable is Application Insights with GenAI tracing, not this dashboard. `setup.md:47`
says where the workflow's `.env` lives, which is challenge 0's own subject. The only substantive references are in
`deploy.md` (3) and `workflow.md` (10), both of which become `challenge-4-deploy/README.md`.

**Path depth is not a constraint.** The longest absolute path under `frontend/node_modules/` is 152 characters today
and 173 after the move, against a Windows `MAX_PATH` of 260 — 87 characters of headroom.

*Accepted cost.* The daily commands grow by 21 characters, and two toolchains (npm, and the workflow's own venv) end
up nested inside a challenge folder. To keep the product from disappearing into the workshop structure,
`qradar/README.md` keeps the dashboard start command in its quick start, even though the code now lives under
challenge 4.

### D5 — The package move happens before the folder move

Adding `[project]`, installing editable and deleting the three existing `sys.path.insert` lines is a self-contained
first step that passes the full test suite on its own. Only then does anything move. Doing it the other way round
means carrying five temporary hacks through the middle of the change and removing them afterwards, with no green
checkpoint in between.

### D6 — A test guards the invariant

A new test asserts that no `sys.path.insert` exists under `qradar/` and that no module outside a challenge folder
imports from one. Both are a few lines over the file tree, and they turn D1 and D3 from a convention into something
CI enforces.

## Risks / Trade-offs

- **Nine hardcoded path assumptions break** (listed in `proposal.md`), including `env.py:26`'s `parents[3]` and the
  llm/code sync test reading `parents[2]/frontend/src/domain/WorkflowGraph.ts` → fix them in the step that moves the
  file they point at; `tests/test_entrypoints.py` already exercises every entry point and is the guard.
- **One large rename commit is hard to review** → keep it a single commit with no behaviour change mixed in, so
  `git show -M` renders it as renames; `eff0ce8` is the precedent that this stays followable.
- **The layout could erode back** to logic-inside-challenges → D3's rule plus D6's test.
- **`cli/evaluate.py --write-readme` rewrites a RESULTS block** in a file that is moving to
  `challenge-3-evaluate/README.md` → move the markers with it and run `--write-readme` once as acceptance.
- **The deviation looks like a mistake to an assessor** who expects the template → `qradar/README.md` states it in
  the first paragraph, with the 942-vs-10,436 line reason.
- **Trade-off accepted**: the repository no longer matches `factory/` exactly, and never can. The alternative was
  duplicating a 21-module package five times.

## Migration Plan

1. Add `[project]` to `qradar/pyproject.toml`; `pip install -e qradar/`; delete the three `sys.path.insert` lines.
   **Checkpoint: 299 backend + 16 workflow tests green, nothing moved yet.**
2. Move the five `docs/*.md` challenge documents back to `challenge-N-*/README.md`.
3. Move the five `cli/*.py` entry points to their challenges; thin them to argument parsing plus a package call.
4. Move `qradar_core/`, `data/` and `tests/` to the scenario root; fix the nine path assumptions.
5. Move `workflow/` and `frontend/` into `challenge-4-deploy/`; `frontend/` becomes `dashboard/`.
6. Write `challenge-4-deploy/README.md` including the portal substitution and the real portal error.
7. Update `CLAUDE.md`, `qradar/README.md`, both `.gitignore` files, and drop the four dead `qradar/challenge-*` rules
   from the root `.gitignore`.
8. Acceptance: full test suite, `--write-readme` once, one offline run end to end, and the dashboard served from its
   new path.

**Rollback**: a pure rename with no behaviour change, kept in one commit, so `git revert` restores the current layout
exactly.

## Open Questions

- ~~**D4**: do `workflow/` and `dashboard/` belong inside `challenge-4-deploy/`?~~ **Resolved**: inside. No other
  challenge depends on them, and path depth leaves 87 characters of headroom. See D4.
- Should challenge entry points keep working as `python -m` module invocations, or become plain
  `python challenge-2-monitor/monitor.py` scripts the way the template runs them? The second is more template-faithful;
  the first survives the package install more cleanly.
- Does the assessment actually happen per challenge? The whole change is justified by that assumption, and nobody has
  confirmed it.
