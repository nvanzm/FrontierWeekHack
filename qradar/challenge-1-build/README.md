# Challenge 1: Build Agents

Six agents, the tools that give them their numbers, and the data they work on.

## Objective

A multi-agent system for the Dutch IT labour market in which **the model never produces a number**. Tools collect the
records and compute the statistics; the agents interpret them and must cite the claim IDs the tools emitted.

## Success criteria

| # | Criterion | Evidence |
|---|---|---|
| 1 | Six agents exist with a prompt, tools and an offline stand-in | [`qradar_core/agents.py`](../qradar_core/agents.py) (`AGENTS`), described per agent in [agents.md](../docs/agents.md) |
| 2 | Every statistic comes from a tool and carries source IDs | `compute_demand_stats` in [`qradar_core/toolbox.py`](../qradar_core/toolbox.py) and [`stats.py`](../qradar_core/stats.py); [`tests/test_tools.py`](../tests/test_tools.py) |
| 3 | Records are cleaned at ingestion: PII, prompt injections, recruiter and evergreen bias | [`qradar_core/hygiene.py`](../qradar_core/hygiene.py), [`dedupe.py`](../qradar_core/dedupe.py); [`tests/test_tools_robustness.py`](../tests/test_tools_robustness.py) |
| 4 | The agents run end to end without Azure | `python challenge-1-build/agents.py --offline` prints `Done:`; asserted by [`tests/test_entrypoints.py`](../tests/test_entrypoints.py) |
| 5 | A model cannot invent a taxonomy ID or a number | `submit_classifications` rejects unknown IDs; the number guard rejects uncited numbers ([`numguard.py`](../qradar_core/numguard.py), [`tests/test_number_guard.py`](../tests/test_number_guard.py)) |

## What we built

- **[agents.py](./agents.py)** — the demonstration: deploys the agents (Foundry) or uses the stand-ins (offline) and
  runs Market Research plus Trend Analysis end to end over both datasets.
- **[check_sources.py](./check_sources.py)** — a dry check of keys and offline datasets; `--live` calls Adzuna.
- **[generate_mock_data.py](./generate_mock_data.py)** — the seeded generator (seed 42) behind `data/mock_*.json`.

The agent definitions themselves live in the shared package, [`qradar_core/agents.py`](../qradar_core/agents.py),
because challenges 2, 3 and 4 run the same agents.

## Run it

```bash
cd qradar
python challenge-1-build/agents.py --offline
```

## Deviation

Two of the six agents — Market Research and Financial — **run as deterministic code** in the pipeline rather than as
model calls. Their tools produce every record and every number anyway, so the model call was measured to add tokens
and latency without changing the report. Both keep their `AgentSpec`, their prompt and their `spec_hash`, so all six
are still deployed to Foundry and visible in the portal, and `python challenge-1-build/agents.py` still exercises the
Market Research Agent as an agent, end to end.

---

## Reference

Purpose, input, output and edge cases per agent are in [agents.md](../docs/agents.md); this section covers the tools,
data and code layout behind them. The full orchestration is in [challenge 4](../challenge-4-deploy/README.md).

## Code layout

`qradar_core/` at the scenario root is the shared package. Its deterministic core needs no Azure and no LLM.

| Area | Modules |
|---|---|
| Agents | `agents.py` (prompts, `AgentSpec`, `AgentRunner`: Foundry tool loop or offline stand-ins), `agent_output.py` (enforces each agent's JSON shape) |
| Run state and tools | `context.py` (`RunContext`: records, tool-call log, budgets), `toolbox.py` (tools, registry, JSON schemas) |
| Data in | `providers.py` (live, cache, mock), `hygiene.py` (PII, injections, bias flags), `dedupe.py`, `taxonomy.py`, `classification.py` |
| Numbers | `stats.py` (pandas statistics and claims), `financial.py` (indicative margins), `numguard.py`, `validation.py` |
| Run | `pipeline.py` (`QRadarRun`), `telemetry.py` (OpenTelemetry spans), `env.py`, `config.py` |

Each challenge folder holds its own programs: `check_sources.py` and `generate_mock_data.py` (seed 42) here,
`monitor.py` in challenge 2, `evaluate.py` in challenge 3, `deploy.py` in challenge 4. Data in `data/`:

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
cd qradar
python challenge-1-build/check_sources.py       # dry: keys and offline dataset, no network (--live calls Adzuna)
python challenge-1-build/agents.py --offline    # without Azure
python challenge-1-build/agents.py              # Foundry: creates the qradar-* agents (new version on a new hash)
```

The output is a table per dataset (demand index, growth, uncertainty) plus the interpretations with claim IDs. Each
Foundry agent version stores a hash of prompt, tools and JSON-mode flag in `metadata.qradar_sha`; a new version is created
only when the hash changes or with `--redeploy`. This step fetches one page of 50 records per role, so the largest roles
are truncated; the feedback loop in the full run fetches more.

A failing source never blocks a run: Q-Radar falls back to cache, then mock. Adzuna and TenderNed are untested (no keys or
URL); CBS/UWV and staffing platforms are outside the MVP.
