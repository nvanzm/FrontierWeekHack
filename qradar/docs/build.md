# Challenge 1: Build Agents

Time: ~30 minutes

## Goal

By the end of this challenge you have:

- ✅ A **Market Research Agent** that collects and de-duplicates vacancies and contract-staff tenders
- ✅ A **Trend Analysis Agent** that classifies according to a fixed taxonomy and has demand and growth calculated per role
- ✅ Both agents run end to end on mock data, with visible tool calls

This is the Q-Radar version of *Anomaly Detection + Fault Diagnosis* from the factory template. The other three
specialists and the orchestrator are already defined in `agents.py`; you roll them out and orchestrate them in
challenge 4.

## Files

| File | Contents |
|---|---|
| [agents.py](../backend/qradar_core/agents.py) | Prompts, `AgentSpec` for all 6 agents, `AgentRunner` (Foundry tool loop + offline mode) |
| [agent_output.py](../backend/qradar_core/agent_output.py) | The output contract per agent: `normalize_output()` enforces the shape of what an LLM returns |
| [env.py](../backend/qradar_core/env.py) | Finds the repo root and loads `.env` (once, instead of a copy per script) |
| [qradar_core/](../backend/qradar_core/) | **The deterministic core**: tools, run context, claims, validation (see below) |
| [check_sources.py](../backend/cli/check_sources.py) | **Step 1: feasibility check of the data sources** (no network without `--live`) |
| [generate_mock_data.py](../backend/cli/generate_mock_data.py) | Creates the synthetic dataset (seed 42) |
| `data/taxonomy.json` | 16 roles, 44 skills, synonyms and adjacent roles |
| `data/assumptions.json` | Rates, salaries, overhead, staffing, thresholds: **placeholders**, each with an ID `A-…` |
| `data/mock_vacancies.json`, `data/mock_tenders.json` | 672 vacancies and 235 contract-staff tenders, **synthetic** |
| `data/mock_truth.json` | Ground truth from the generator (role, duplicate-of), used in challenge 3 |
| `data/cache/` | Cache of live API results (filled automatically in data mode `live`) |

### The deterministic core (`qradar_core/`)

No Azure and no LLM. A module only imports from modules that are higher up in this table.

| Module | Contents |
|---|---|
| `config`, `shapes`, `formatting`, `telemetry` | Paths and constants; coercion of LLM values; number formatting; OpenTelemetry spans |
| `taxonomy`, `hygiene`, `dedupe`, `classification` | Fixed taxonomy; PII stripping, injection neutralisation and bias flags at ingestion; fuzzy de-duplication; rule-based classification |
| `context` | `RunContext`: all state of one run (records, tool-call log, budgets, assumptions) |
| `providers`, `stats`, `financial` | Fetching data (live → cache → mock); pandas statistics and claims; indicative margins |
| `numguard`, `validation` | Number check on LLM text; validation layer 1 and the post-check of the advice |
| `toolbox` | The tools the agents call, their registry and JSON schemas |

`import qradar_core as T` gives the names that scripts and tests use; import everything else from its own module.

The mock data deliberately contains the problems of real vacancy data: 55 reposts, 8 reposts by
recruiters, 19 evergreen vacancies, personal data in 89 texts, skill lists, creative titles,
3 prompt injections, contradictory duplicates and an unrealistic salary.

## Agents and tools

| Agent | Tool | What the tool does |
|---|---|---|
| Market Research | `search_vacancies(query, region, n, page)` | Live → cache → mock. Records go into the run store (PII stripped, injections neutralised); only counts and IDs come back |
| | `search_tenders(keyword_or_cpv, n, page)` | Same, for contract-staff tenders (search term or CPV code) |
| | `dedupe(dataset)` | Fuzzy on title + company + location + date, with seniority and role guard; returns the duplicate ratio and conflicts |
| Trend Analysis | `get_unclassified(dataset)` | Records that the rules cannot classify (title + snippet, marked as DATA) |
| | `submit_classifications(dataset, items)` | Labels from the LLM; **only taxonomy IDs** are accepted, the rest is rejected with a reason |
| | `compute_demand_stats(dataset)` | Pandas: weighted count, share ± 95% CI, demand index, growth (only with n ≥ N) and claims with source IDs |

**Classification in two steps:** first rules (keywords in the title, otherwise overlap with a role's
core skills), then the LLM for whatever remains. Offline, the rest stays "not classified" and
is reported as such.

**Claims:** `compute_demand_stats` creates claims per role such as
`C-VAC-ai_engineer-growth`: value, text, source IDs (`S-VAC-role.ai_engineer` + example records `V-…`) and
`derived_by` (tool + call ID). The LLM only writes interpretations that refer to claim IDs.

## Step 1: sources check

```bash
cd qradar/backend
python -m cli.check_sources            # dry: checks keys and the offline dataset, no network
python check_sources.py --live     # calls Adzuna with YOUR keys (uses quota)
```

Last dry run: mock **OK**; Adzuna and TenderNed **NOT TESTED** (no keys/URL); CBS/UWV and
contract-staffing platforms **outside the MVP**. If a source does not work, nothing is blocked: Q-Radar falls back to cache and
then to mock.

## Run

```bash
cd qradar/backend
python -m qradar_core.agents --offline     # without Azure
python agents.py               # with Foundry (after challenge 0): creates qradar-market-research-agent and
                               # qradar-trend-analysis-agent, or a new version if the prompt changed
```

You see a table per dataset with demand index, growth and uncertainty, plus the Trend Analysis Agent's
interpretations with claim IDs. In Foundry the agents appear under **Build → Agents** (click Refresh).
Each version has a hash of prompt, tools and the JSON-mode flag in `metadata.qradar_sha`, and in
`metadata.qradar_json_mode` whether the version was really deployed with JSON mode. A new version is only
created if the hash changes, or with `--redeploy`.

> In challenge 1 we fetch one page of 50 records per role. As a result the largest roles are truncated
> (the output says "more available for"). Challenge 4 solves that adaptively via the feedback loop.

## Success criteria

- [ ] `check_sources.py` gives a status per source and `data/source_check.json` has been written
- [ ] The Market Research Agent has fetched and de-duplicated vacancies and contract-staff tenders for all 16 roles
- [ ] The Trend Analysis Agent gives **separate** tables for vacancies and contract-staff tenders; roles below N show "insufficient data"
- [ ] Every interpretation refers to claim IDs
- [ ] (Foundry) Both agents are visible in the portal, with the tool calls in the run
