# Build: agents, tools and data

Six agents (an orchestrator and five specialists) are defined in
[agents.py](../backend/qradar_core/agents.py). The first two do the data work:

- **Market Research Agent:** collects and de-duplicates vacancies and contract-staff tenders. The production pipeline
  runs this step as code (`MarketCollector`); the agent is still deployed and runs end to end with
  `python -m qradar_core.agents`.
- **Trend Analysis Agent:** classifies postings into a fixed taxonomy and has demand and growth computed per role.

The others (Financial, Validation, Strategy, Orchestrator) are orchestrated in [deploy.md](./deploy.md); the Financial
step also runs as code in the pipeline.

## Code layout

`backend/qradar_core/` is the package. Its deterministic core needs no Azure and no LLM.

| Area | Modules |
|---|---|
| Agents | `agents.py` (prompts, `AgentSpec`, `AgentRunner`: Foundry tool loop or offline stand-ins), `agent_output.py` (enforces each agent's JSON shape) |
| Run state and tools | `context.py` (`RunContext`: records, tool-call log, budgets), `toolbox.py` (tools, registry, JSON schemas) |
| Data in | `providers.py` (live, cache, mock), `hygiene.py` (PII, injections, bias flags), `dedupe.py`, `taxonomy.py`, `classification.py` |
| Numbers | `stats.py` (pandas statistics and claims), `financial.py` (indicative margins), `numguard.py`, `validation.py` |
| Run | `pipeline.py` (`QRadarRun`), `telemetry.py` (OpenTelemetry spans), `env.py`, `config.py` |

Programs live in `backend/cli/`: `check_sources`, `generate_mock_data` (seed 42), `deploy`, `monitor`, `evaluate`.
Data in `backend/data/`:

| File | Contents |
|---|---|
| `taxonomy.json` | 16 roles, 44 skills, synonyms, adjacent roles (the Dutch title variants are real market keywords) |
| `assumptions.json` | Rates, salaries, overhead, thresholds. **Placeholders**, each with an ID `A-...` |
| `mock_vacancies.json`, `mock_tenders.json` | 672 vacancies and 235 tenders, synthetic |
| `mock_truth.json` | Generator ground truth (role, duplicate-of), used by the evaluation |
| `cache/` | Live API results, filled in data mode `live` |

The mock data deliberately contains real data-quality problems: reposts, recruiter reposts, evergreen vacancies,
personal data, skill lists, creative titles, prompt injections, contradictory duplicates and an unrealistic salary.
Tests assert specific numbers from it, so do not change the generation order.

## Tools

| Agent | Tool | What it does |
|---|---|---|
| Market Research | `search_vacancies`, `search_tenders` | Live, else cache, else mock. Records go into the run store (PII stripped, injections neutralised); only counts and IDs come back |
| | `dedupe(dataset)` | Fuzzy on title, company, location and date with a seniority and role guard; returns the duplicate ratio |
| Trend Analysis | `get_unclassified`, `submit_classifications` | Records the rules cannot classify; the LLM may only answer with taxonomy IDs, the rest is rejected |
| | `compute_demand_stats` | Weighted count, share with 95% CI, demand index, growth (only with n >= 30), and **claims** with source IDs |

Classification is rules first (title keywords, then skill overlap), then the LLM for the remainder; offline the remainder
stays "not classified".

A claim such as `C-VAC-ai_engineer-growth` holds a value, text, source IDs (`S-VAC-role.ai_engineer` plus example records
`V-...`) and `derived_by` (tool and call ID). The LLM only writes interpretations that cite claim IDs.

## Run

```bash
cd qradar/backend
python -m cli.check_sources            # dry: keys and offline dataset, no network (--live calls Adzuna, uses quota)
python -m qradar_core.agents --offline # without Azure
python -m qradar_core.agents           # Foundry: creates the qradar-* agents (or a new version if the prompt changed)
```

The output is a table per dataset (demand index, growth, uncertainty) plus the interpretations with claim IDs. Each
Foundry agent version stores a hash of prompt, tools and JSON-mode flag in `metadata.qradar_sha`; a new version is created
only when the hash changes or with `--redeploy`. This step fetches one page of 50 records per role, so the largest roles
are truncated; the feedback loop in the full run fetches more.

A failing source never blocks a run: Q-Radar falls back to cache, then mock. Adzuna and TenderNed are untested (no keys or
URL); CBS/UWV and staffing platforms are outside the MVP.
