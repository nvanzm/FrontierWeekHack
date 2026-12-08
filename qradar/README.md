# 📡 Scenario: Q-Radar — market radar for IT expertise (Qualogy)

## Background

Qualogy needs in-house expertise that matches what the market demands. Tracking vacancies, contract-staff tenders
and technology developments by hand takes a lot of time, so growth opportunities are often spotted too late.

**Q-Radar** is a multi-agent system that independently researches the Dutch IT labour and consultancy market. It
advises on **hiring, training and investing in expertise**. Q-Radar looks at future staffing needs and commercial
opportunities, **not** at matching candidates to vacancies.

Q-Radar differentiates itself on **demonstrable reliability**, not on "multi-agent":

- Numbers come from Python tools or from `assumptions.json`, never from the LLM. Every claim has source IDs and is
  **recalculated** during validation.
- Two-layer validation (code and LLM judgement) with a **feedback loop** of at most 2 iterations.
- Every statement in the advice can be traced in the trace back to the **tool call** that produced the number.
- An evaluation with hard metrics and a **single-agent baseline**.

## Mission

Build an agent system that:

1. **Collects**: vacancies and contract-staff tenders (separately), with cache and offline fallback.
2. **Analyses**: demand, growth and skills according to a fixed taxonomy, with an uncertainty margin.
3. **Calculates**: indicative margins based on transparent, adjustable assumptions.
4. **Validates**: sources, numbers, sample, duplicates, injections. Not reliable? Then additional research.
5. **Advises**: hire, upskill or monitor, each recommendation with source references. A human approves.

## Architecture: 7 steps, 4 of them LLM agents

```mermaid
flowchart TD
    U[User: Start market research] --> O[Orchestrator<br/>Python main flow + LLM decision on additional research]
    O --> R[Market Research Agent<br/>search_vacancies · search_tenders · dedupe]
    R --> T[Trend Analysis Agent<br/>get_unclassified · submit_classifications · compute_demand_stats]
    R --> F[Financial Agent<br/>estimate_margin + assumptions.json]
    T --> V[Validation Agent<br/>layer 1: code · layer 2: LLM judgement]
    F --> V
    V -->|not reliable, max. 2x| O
    V -->|reliable| S[Strategy Agent<br/>advice with claim and source IDs]
    S --> P[Post-check: numbers and sources per recommendation]
    P --> D[Dashboard: human approves]
```

| Agent | Tools (deterministic, Python) | Output (JSON) |
|---|---|---|
| Orchestrator | Python for the main flow; LLM only for "is additional research needed, and on what?" | `{next_steps[], extra_research[]}` |
| Market Research Agent | `search_vacancies`, `search_tenders`, `dedupe` | `{queries_used[], sources[], coverage_notes}`; records stay in the run store |
| Trend Analysis Agent | `get_unclassified`, `submit_classifications`, `compute_demand_stats` (pandas) | `{interpretation[{text, claim_refs}], uncertainty_notes}` + claims from the tool |
| Financial Agent | `estimate_margin` + `assumptions.json` | low/base/high scenarios, label **indicative/assumption** |
| Validation Agent | layer 1 in code (`validate_layer1`), layer 2 LLM | `{pass, issues[], needs_more_research[]}` |
| Strategy Agent | no tools; then a deterministic post-check (`validate_advice`) | `{recommendations[], rationale, sources[], confidence}` |

**Why the orchestrator is deterministic:** this keeps the demo repeatable and evaluable. The adaptivity lives in
one bounded LLM decision: which additional research to do, within a budget and a list of options enforced by code.
**Market research and margin estimation run as deterministic code**, not as agents: both were measured to add
tokens and latency without contributing anything their tools had not already produced. Both agent specifications
stay in the registry and are still deployed and demonstrated in challenge 1.

**Deviation from the template, with reason:** the records do not go through the LLM. `search_*` stores them in a
run store and only returns counts and IDs. That is cheaper (fewer tokens), prevents invented records, and ensures
that personal data and injection texts never reach the model.

## Design rules and where they live in the code

| Rule | Implementation |
|---|---|
| No invented numbers, every statement has a `source_id` | `tools.build_claims`, `validate_layer1` (recalculates every claim), `ungrounded_numbers` (numbers in LLM text must come from the cited claims) |
| Calculations only in Python | `demand_stats` (pandas), `estimate_margin`; the LLM calculates nothing |
| Fixed taxonomy (16 roles, 44 skills) | `challenge-1-build/data/taxonomy.json`; `submit_classifications` rejects IDs outside the list |
| Vacancies and contract-staff tenders separate | separate datasets, stats and claims; a `dataset` outside those two fails (`mixed_datasets`) |
| Trend only with ≥ N data points (N=30, configurable) | `analysis.min_trend_n`; otherwise a claim with status "insufficient data" |
| De-duplicate before analysis (fuzzy), duplicate ratio visible | `dedupe_records`: title + company + location + date, with seniority and role guard |
| Bias: recruiters, evergreen, skill lists | weights in `assumptions.json`; skill lists > 10 do not count; bias notes in the dashboard |
| Uncertainty margin | 95% CI on share and on growth (log-ratio); label low/medium/high |
| Two-layer validation | `validate_layer1` (code) + Validation Agent (LLM, cannot override layer 1) |
| Prompt injection | `neutralize_injection` at ingestion; record excluded; prompts treat data as data |
| Privacy/GDPR | `strip_pii` (email, phone, names, profile URLs) at ingestion; manually checked on all 907 mock records (email, phone, profile URLs), plus unit tests on example sentences |
| Human-in-the-loop | approve/reject with a reason in the dashboard; nothing is executed automatically |
| No scraping | APIs only (Adzuna code ready, TenderNed still to be verified); `check_sources.py` |
| Cache and offline fallback | live → cache → mock; mock/cache clearly labelled in the UI |
| Max. tool calls and iterations; log tokens and latency | `QRADAR_MAX_TOOL_CALLS`, `max_tool_rounds`, `max_iterations=2`; metrics per agent in the report |

## Challenges (same numbering and file names as `factory/`)

| # | Challenge | What you do | Files |
|---|---|---|---|
| 0 | [Setup](./challenge-0-setup/README.md) | Deploy Foundry, model and App Insights | `deploy.sh`, `.env.template` |
| 1 | [Build Agents](./challenge-1-build/README.md) | Market Research + Trend Analysis Agent on mock data | `agents.py`, `qradar_core/`, `data/` |
| 2 | [Monitor](./challenge-2-monitor/README.md) | Trace a full Q-Radar run: statement → tool call | `monitor.py` |
| 3 | [Evaluate](./challenge-3-evaluate/README.md) | Hard metrics + LLM judge + baseline; portal evaluation | `evaluate.py`, `eval_portal.jsonl` |
| 4 | [Production Workflow](./challenge-4-deploy/README.md) | Full orchestration + linear portal workflow | `pipeline.py`, `deploy.py`, `evaluation_dataset.json` |
| — | Dashboard | Streamlit app for the demo | `app/dashboard.py` |

## Repository overview: what lives where

| Folder | What |
|---|---|
| `qradar/` | The project: the pipeline, the agents, evaluation, the dashboard and the tests |
| `qradar/challenge-1-build/qradar_core/` | The deterministic core (tools, claims, validation). No Azure, no LLM |
| `qradar/challenge-4-deploy/pipeline.py` | The Q-Radar run (`QRadarRun`, `run_qradar`): the **only** implementation of the flow |
| `qradar-workflow/` | Q-Radar as a visual workflow in the Agent Framework DevUI, plus the template's slogan example project |
| `qradar/reports/`, `qradar/research_notes/` | Research notes on data sources; no code |
| `factory/`, `claims/`, `callcenter/` | The template scenarios, unchanged |

**Multiple workflows?** There is one pipeline with three ways to view or start it. `run_qradar()` (CLI, dashboard, evaluation) and the DevUI graph call the same steps. The linear portal workflow (Part B) is a separate, simplified variant in Foundry, optional and possibly phased out.

## Quick start

```bash
# from the repo root
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r qradar/requirements.txt

# 1. Everything offline (no Azure, no cost): deterministic agents on mock data
python qradar/challenge-1-build/agents.py --offline
python qradar/challenge-4-deploy/deploy.py --offline --inject-error
python qradar/challenge-2-monitor/monitor.py --local
python qradar/challenge-3-evaluate/evaluate.py --offline
pytest qradar/tests -q
ruff check qradar                  # lint (configuration in qradar/pyproject.toml)
streamlit run qradar/app/dashboard.py

# 2. With Microsoft Foundry: challenge 0 first (creates Azure resources, costs money)
bash qradar/challenge-0-setup/deploy.sh      # writes qradar/.env
#    → then raise the TPM capacity of the model deployment (see challenge 0)
python qradar/challenge-4-deploy/deploy.py   # creates the qradar-* agents and runs everything in Foundry
```

> [!IMPORTANT]
> **Two things to know before a Foundry run:**
> 1. **Quota.** `deploy.sh` (a copy of the template) deploys `gpt-5.4` with capacity 10, which for GlobalStandard
>    comes down to roughly 10K tokens per minute. Q-Radar makes dozens of model calls per run with larger payloads.
>    Raise the capacity first (see [challenge 0](./challenge-0-setup/README.md#increase-capacity-tpm)),
>    otherwise you will get 429 errors. The SDK client retries first (`max_retries=6`); if that still fails,
>    that one step falls back to the deterministic variant, with a warning in the report. With too little
>    capacity your run is then largely offline.
> 2. **Portal workflows are phased out.** According to the docstring of `WorkflowAgentDefinition` in the
>    installed SDK, Microsoft Foundry stopped supporting workflows as of **1 December 2026** (not verified in the
>    portal). For new workflows
>    the SDK points to Microsoft Agent Framework
>    ([migration guide](https://learn.microsoft.com/azure/foundry/agents/concepts/workflow#migration-guide)).
>    Part B of challenge 4 (the linear portal workflow) may therefore fail. That has not been verified in the
>    portal. Part A, the full Python orchestration, is Q-Radar itself and is not affected.

**Backend choice:** `QRADAR_BACKEND=auto` uses Foundry as soon as `PROJECT_CONNECTION_STRING` is set in `.env`,
otherwise offline. Offline runs the same tools and the same validation, but the LLM decisions are replaced by
rules. This is meant as a fallback and test mode, not as a replacement for the agents. If a Foundry agent fails or
returns invalid JSON, only *that* step falls back to the deterministic variant and a warning appears in the report
(`QRADAR_OFFLINE_FALLBACK=true`).

## Demo script (3 minutes)

| Time | What | Where |
|---|---|---|
| 0:00–0:30 | Problem and goal: "Which expertise does the market demand? Doing this by hand takes **[measured time]**." | Dashboard header |
| 0:30–1:45 | Live run with **Demo: deliberately inject an error** on. Show the progress per agent, the 3 iterations (additional research), the demand-index × uncertainty chart, the margins with sliders and the recommendations. | Dashboard |
| 1:45–2:20 | Trust: banner "Demo error caught". Tab **Trace**: claim → `compute_demand_stats` (call ID, agent, args) → sources. Then approve a recommendation, with a reason. | Recommendations and Trace tabs |
| 2:20–2:45 | Evaluation table: Q-Radar vs. single-agent baseline (sources, numbers, attacks) | [challenge-3 README](./challenge-3-evaluate/README.md) |
| 2:45–3:00 | Route to product: live Adzuna/TenderNed, weekly run as a Container Apps Job, internal skills data | Slide |

**Fallback:** if the network or Foundry does not work, choose backend `offline` and data source `mock`. The run
then takes about 1 second. Via **Load last saved run** you also always have a previous result at hand.

## Pitch checklist

**Innovation**
- [ ] Agents check each other: Validation (code + LLM) triggers additional research via the Orchestrator (max. 2×).
- [ ] The LLM never calculates: every claim is recalculated and every recommendation passes a numbers and sources check.
- [ ] Every statement can be traced in Application Insights back to the tool call.

**Usability**
- [ ] One button, live progress per agent, uncertainty and sources per recommendation, assumptions as sliders.
- [ ] Mock/cache data and "indicative/assumption" are always visibly labelled.
- [ ] Approve or reject with a reason: the human decides.

**Impact**
- [ ] Time saved: only quote the **measured** figure (measured manually with a colleague vs. the run time).
- [ ] Quality: evaluation table with baseline, with an honest note on what has not been measured yet.
- [ ] Route to product and reuse (periodic monitoring, internal skill gap).

**Bias and Responsible AI (one sentence in the pitch)**
- [ ] "Vacancies are not market demand: we de-duplicate, weight recruiter and evergreen vacancies, show uncertainty,
  remove personal data, ignore instructions in vacancy texts and have a human approve every recommendation."

## Success metrics

| Metric | Status |
|---|---|
| Time saved | **Still to be measured.** Have a colleague do the same research by hand (same roles, same question), note the minutes and record them in the dashboard (Impact tab). Target value: [N minutes vs. M hours], to be filled in after the measurement. |
| Classification accuracy, % claims with a valid source, comparison with baseline | See [challenge-3 README](./challenge-3-evaluate/README.md). Measured offline; the baseline and the LLM judge require Foundry. |

## Team plan (5 people, about one day)

| Role | Tasks | Starting point |
|---|---|---|
| A: Data/tools | sources check (`check_sources.py --live`), Adzuna/TenderNed integration, cache, unit tests | `challenge-1-build/qradar_core/`, `check_sources.py`, `tests/` |
| B: Agents/orchestration | prompts, `create_version`, tool loop, feedback loop | `agents.py`, `agent_output.py`, `challenge-4-deploy/pipeline.py` |
| C: Evaluation | review hand labels, `evaluate.py` in Foundry, manually check judge verdicts | `challenge-3-evaluate/` |
| D: Dashboard | Streamlit, progress, sliders, approval button | `app/dashboard.py` |
| E: Pitch/risk | demo script, measure manual time, sources and ethics story | this README |

Hour 0–1: setup and sources check · 1–4: tools and the first end-to-end run in Foundry · 4–6: tracing and first
evaluation · 6–8: dashboard and improving based on the evaluation · 8–9: demo rehearsal. **Freeze features after hour 6.**

## What is verified and what is not

**Verified (locally, offline backend, mock data):** all scripts run end to end. The feedback loop catches
the built-in error in iteration 0. All tests pass (`pytest qradar/tests -q`; the count is in the pytest output), including the
Foundry function-call loop with a **fake** OpenAI client. Personal data (email, phone, profile URLs) was
checked manually on all 907 mock records; that is not part of pytest. The dashboard was run headless by hand with
Streamlit AppTest without errors (also not part of pytest). The dataviz colours
were checked with an external validator for light and dark theme, which is not in this repo.

**Not verified:**
- Every call to Microsoft Foundry: creating agents, the tool loop against the real service, support for the
  JSON mode, the workflow YAML with 4 agents and background polling.
- KQL in Application Insights.
- Adzuna: fields, NL coverage, salaries and terms.
- TenderNed: API, terms and CPV filter. The CPV codes in the mock data are illustrative.
- The rates and salaries in `assumptions.json` are **placeholders**.
- The hand labels in the evaluation set have not been reviewed by a human.
- The time saved has not been measured.

## Extensions (after the MVP)

- **Microsoft Agent Framework:** the Python orchestration (`run_qradar`) translates one-to-one into an
  Agent Framework workflow with fan-out/fan-in (Trend ∥ Financial) and a loop with a maximum. This is also the route
  the SDK mentions now that portal workflows are being phased out (see above). Deliberately not in the first round: the
  template uses `azure-ai-projects`, and the Agent Framework API has not been verified in this project.
- **Container Apps Job:** weekly run (cron) that refreshes `runs/latest.json`; the dashboard as a Container App.
- **Internal Qualogy data:** available skills and staffing, for a real skill-gap analysis (only with
  permission and data minimisation).
- **More sources** via permitted APIs: CBS/UWV as macro context, contract-staffing platforms with open data.
