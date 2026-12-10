# Agents

Q-Radar has six agents, defined as `AgentSpec` entries in
[agents.py](../qradar_core/agents.py) (`AGENTS`). Every agent has a prompt, a set of tools and an
offline stand-in. Four agents call a model in the pipeline; two run as plain code (see the table).

> **Name check:** Q-Radar is a labour-market radar for Qualogy. It has no connection to IBM QRadar (SIEM): there are no
> offenses, events or AQL queries anywhere in this repository. The inputs and outputs below are vacancies, tenders,
> claims and advice.

## Overview

| Agent (Foundry name) | Runs as in the pipeline | Tools | Output (JSON) |
|---|---|---|---|
| Orchestrator (`qradar-orchestrator-agent`) | LLM, one decision per loop pass; the rest of the flow is Python | none | `next_steps`, `extra_research` |
| Market Research (`qradar-market-research-agent`) | **Code** (`MarketCollector`); agent only in `python challenge-1-build/agents.py` | `search_vacancies`, `search_tenders`, `dedupe` | `queries_used`, `sources`, `coverage_notes` |
| Trend Analysis (`qradar-trend-analysis-agent`) | LLM | `get_unclassified`, `submit_classifications`, `compute_demand_stats` | `interpretation`, `uncertainty_notes`, `classified` |
| Financial (`qradar-financial-agent`) | **Code** (`IterationAnalysis.ensure_margins`) | `estimate_margin` | `notes`, `label` |
| Validation (`qradar-validation-agent`) | LLM (layer 2) after code (layer 1) | none | `pass`, `issues`, `needs_more_research`, `judgement` |
| Strategy (`qradar-strategy-agent`) | LLM, then a code post-check | none | `recommendations`, `rationale`, `sources`, `confidence` |

All six are still deployed to Foundry (`ensure_agents`), so the portal shows them; the prompts of the two code steps are
unchanged. The reason they run as code is in [challenge 4](../challenge-4-deploy/README.md) and the root
`CLAUDE.md`.

## How they work together

```
Orchestrator (Python)  ->  Market Research  ->  Trend Analysis  ->  Financial  ->  Validation
        ^                                                                              |
        |   not reliable and iteration < 2: Orchestrator picks extra research          |
        +------------------------------------------------------------------------------+
                                                                     reliable, or loop exhausted
                                                                                       v
                                                                  Strategy -> post-check -> report
```

- One run is one `QRadarRun` ([pipeline.py](../backend/qradar_core/pipeline.py)). Records never travel between
  agents: tools store them in the run store (`RunContext`) and return counts and IDs; agents exchange small JSON payloads.
- **Loop:** at most 2 feedback iterations (3 passes in total). Without a useful decision the loop ends early.
- **Nothing is executed:** the final output is advice for a human.
- **Every agent answer is normalised** (`agent_output.py`) to the shape its consumers expect. Unusable output (not a JSON
  object) triggers the fallback below.
- **Fallback (Foundry backend):** if a model call fails (429, timeout, invalid JSON after one repair attempt, too many tool
  rounds), the deterministic stand-in runs instead, a warning is added to the report and the step is marked
  `fallback_used`. Turn this off with `QRADAR_OFFLINE_FALLBACK=false`; the error is then raised.
- **Offline backend:** `OfflineAgents` runs the same tools with rules instead of LLM judgement. No Azure, no cost.

## Orchestrator

- **Purpose:** after validation, decide whether more research is useful and on what. The main flow is fixed Python; this
  is the only LLM decision in the loop.
- **Input:** validation errors (max 20), the LLM's `needs_more_research`, `research_options` (roles whose source has more
  pages), `iteration`, `remaining_iterations`, `budget` (`QRADAR_EXTRA_RESEARCH_BUDGET`, default 24).
- **How:** the prompt asks to re-run Trend (or Financial for `C-FIN` claims) when layer 1 reported claim errors, and to
  request extra research only for the offered options, preferring roles closest to the minimum sample.
  `DecisionSanitizer` then drops everything that is not an offered option and cuts the list at the budget.
- **Output:**
  ```json
  {"next_steps": [{"agent": "research", "action": "extra_research", "reason": "..."}],
   "extra_research": [{"dataset": "vacancies", "role_id": "ai_engineer", "page": 2}]}
  ```
- **Edge cases:** empty lists, or only a "research" rerun with no queries, end the loop and Strategy follows. Unknown
  roles, duplicates and anything over budget are removed silently. Offline: errors in trend claims trigger a Trend re-run,
  the options closest to the minimum sample are researched first.

## Market Research

- **Purpose:** collect and de-duplicate vacancies and contract-staff tenders for the roles in scope.
- **Input:** `queries` (list of `{dataset, query, page}`) and an optional `n`. The pipeline builds the list itself
  (`default_queries`: every taxonomy role, page 1; later passes: the orchestrator's extra research).
- **How:** `search_vacancies` / `search_tenders` read from live, then cache, then mock (`QRADAR_DATA_MODE`); records are
  stripped of personal data and injected instructions at ingestion (`hygiene.py`). `dedupe` then runs per dataset.
  Search and `dedupe` return counts and IDs only.
- **Output:** `queries_used` (with `n_new` per query), `sources` and English `coverage_notes` (coverage, duplicates,
  data quality, data source). In the pipeline the same notes come from `MarketCollector.coverage_notes()`.
- **Edge cases:** a source that fails never blocks the run; the provider chain falls back to cache, then mock (with a
  warning). A search that returns 0 results is not repeated. Adzuna and TenderNed are untested (no keys, no URL).
  One page of 50 records per role means large roles are truncated; the loop fetches further pages.

## Trend Analysis

- **Purpose:** classify postings into the fixed taxonomy and compute demand and growth per role.
- **Input:** `{"datasets": ["vacancies", "tenders"]}`.
- **How (mode A):** rules classify first (title keywords, then skills). The agent calls `get_unclassified`, answers with
  taxonomy IDs only through `submit_classifications` (rejected items must be fixed; max 3 rounds per dataset), then calls
  `compute_demand_stats` per dataset. The tool computes the numbers with pandas and emits **claims** with source IDs.
  The agent then writes 3 to 6 interpretation statements that must cite `claim_refs` and may only contain numbers that
  occur in those claims. Mode B answers one inline question (classification, duplicate, or "insufficient data") without
  tools; it exists for the portal evaluation.
- **Output:**
  ```json
  {"interpretation": [{"text": "Strongest increase ...: AI Engineer (+55.5%, 95% CI -3.3% to 150.3%).",
                       "claim_refs": ["C-VAC-ai_engineer-growth"]}],
   "uncertainty_notes": ["..."], "classified": 12}
  ```
- **Edge cases:** a trend needs at least `min_trend_n` (30) weighted data points, otherwise the growth claim has no value
  and the text says "insufficient data". Vacancies and tenders are never added together. Offline there is no LLM, so
  records the rules cannot classify stay unclassified (`classified: 0`). More than 16 model rounds (`max_tool_rounds`)
  raises an error and triggers the fallback.

## Financial

- **Purpose:** indicative margin per role (rate, utilisation, salary and overhead scenarios). Never proof of feasibility.
- **Input:** `role_ids` (the roles in focus; at most 10 with at least 10 effective postings, see `focus_roles`).
- **How:** `estimate_margin(role_id)` combines the placeholder assumptions in `data/assumptions.json` with salary evidence
  from vacancies and emits `C-FIN-<role>-margin_pct-base` claims. The agent never calculates.
- **Output:** `{"notes": ["..."], "label": "indicative"}`; the claims are the real result.
- **Edge cases:** an unknown role returns an error from the tool; warnings from the tool (for example a missing or
  unrealistic salary) end up in `notes`. All rates and salaries are placeholders, so margins are labelled
  "indicative/assumption".

## Validation

- **Purpose:** decide whether the findings are substantiated enough to base advice on.
- **Layer 1 (code, `validation.py`):** recomputes every claim and checks that its source IDs exist, sample sizes, residual
  duplicates, coverage and unsafe markup. Errors make layer 1 fail (`claim_value_mismatch`, `unknown_source`,
  `claim_no_source`, `claim_unknown`, `sample_too_small`, `statement_*`, `ungrounded_number` ...); warnings do not
  (`no_usable_data`, coverage and truncation notes). It also lists `needs_more_research`: roles below the minimum sample
  whose source is not exhausted.
- **Layer 2 (LLM):** input is the layer 1 result (max 25 issues), `research_options`, `roles_sufficient`, `coverage`,
  `bias_notes` and `data_mode`. It cannot overrule a layer 1 error.
- **Output:**
  ```json
  {"pass": false, "issues": [{"code": "...", "message": "..."}],
   "needs_more_research": [{"dataset": "vacancies", "role_id": "...", "reason": "..."}],
   "judgement": "English, max 3 sentences"}
  ```
- **Edge cases:** a pass needs layer 1 **and** layer 2. The loop stops when validation passes, when nothing is
  actionable, or at the iteration limit; the run then continues with the claims that did validate and caps the
  confidence. Offline layer 2 requires at least 3 roles with enough data and flags mock data as `synthetic_data`.
  With `--inject-error` an inflated count and a source-less claim are added in iteration 0 to show layer 1 catching them.

## Strategy

- **Purpose:** turn validated claims into hire, upskill or monitor advice for Qualogy.
- **Input:** only validated claims in compact form, `rules` (`growth_hire_pct`, `growth_decline_pct`, `min_margin_pct`
  from `assumptions.json`), the optional `question`, `data_mode`, `validation_status`, `llm_judgement`.
- **How:** every recommendation lists `claim_refs` and `source_ids`. Numbers may only be ones that occur in the referenced
  claims. `validate_advice` (`validation.py`) checks every recommendation (known action, roles in the claims, references,
  numbers via `numguard.py`, direction of growth, no duplicates, text length). If it fails, the agent gets one retry with
  `previous_issues`.
- **Output:**
  ```json
  {"recommendations": [{"id": "R1", "action": "hire", "role_id": "ai_engineer", "to_role_id": null,
                        "text": "Hire AI Engineers: the share of vacancies rose 55.5% ...",
                        "claim_refs": ["C-VAC-ai_engineer-growth"], "source_ids": ["S-VAC-role.ai_engineer"]}],
   "rationale": "...", "sources": ["..."], "confidence": "low|medium|high"}
  ```
  Actions: `hire`, `upskill` (declining role towards a growing adjacent role, both claims referenced), `monitor`,
  `no_advice`.
- **Edge cases:** recommendations that fail the post-check are moved to `rejected` with their issues. If none remain the
  report shows one `no_advice` item and confidence `low`. A rationale with unsupported numbers is replaced by a notice.
  Confidence `high` is lowered to `medium` when validation did not fully pass. Roles with "insufficient data" get no
  hire or upskill advice. A request to invent figures is refused in the rationale. Offline, a hire with a base margin below
  `min_margin_pct` becomes "Monitor (low margin)".

## Related

[challenge 1](../challenge-1-build/README.md) (tools, data, claims) ·
[challenge 2](../challenge-2-monitor/README.md) (spans per agent) ·
[challenge 4](../challenge-4-deploy/README.md) (loop, report, graph and dashboard)
