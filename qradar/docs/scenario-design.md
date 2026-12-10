# Scenario design: Q-Radar

Q-Radar researches the Dutch IT labour and consultancy market and advises a consultancy (Qualogy) on **what to hire, what
to train and where to invest in expertise**. It is built on Microsoft Foundry Agent Service (`azure-ai-projects`).
Statuses below: **built** (run offline on mock data), **not run on Foundry**, or **planned**.

## 1. Problem and users

Doing this by hand has four problems:

- **Slow and sporadic:** collecting and categorising hundreds of postings takes days, so growth is noticed late.
- **Misleading raw data:** reposts, recruiter re-postings, evergreen postings and skill lists inflate counts, and
  vacancies and contract-staff tenders (*inhuuropdrachten*) must not be added together.
- **Untrustworthy numbers:** an LLM asked to "analyse the market" invents plausible figures.
- **Guessed costs:** margins depend on rate, salary, overhead and utilisation assumptions that must be visible.

**Goal:** an auditable run that ends in decision support (for example "hire AI Engineers; upskill Data Scientists"), only
when the data supports it, with source IDs and uncertainty on every statement. Advice only: nothing is executed. It is
about future staffing needs, not matching candidates to vacancies.

Users: management and business development (read advice), recruitment and training leads (growing roles, thin data),
finance and sales controllers (indicative margins and assumptions), engineers and data owners (check sources, traces and
validation). All use one dashboard.

## 2. Agents

One orchestrator and five specialists, each with one job and only the tools it needs. Two of them, Market Research
and Financial, run as deterministic code in the pipeline (measured: they added tokens and latency but nothing to the
report); their agent specifications stay deployed.

| Agent | Responsibility | Tools (deterministic Python) | Output |
|---|---|---|---|
| Orchestrator | Runs the flow in fixed code; the only LLM decision is whether more research is needed and on what | none | `{next_steps[], extra_research[]}` |
| Market Research | Collects vacancies and tenders, de-duplicates, strips personal data, neutralises injections | `search_vacancies`, `search_tenders`, `dedupe` | `{queries_used[], sources[], coverage_notes}` |
| Trend Analysis | Classifies into a fixed taxonomy (only what rules cannot) and computes demand and growth | `get_unclassified`, `submit_classifications`, `compute_demand_stats` | `{interpretation[{text, claim_refs}], ...}` plus claims |
| Financial | Indicative margin scenarios (low/base/high) from `assumptions.json` | `estimate_margin` | scenarios labelled indicative/assumption |
| Validation | Layer 1 (code): sources exist, every number recomputed, minimum sample, duplicates. Layer 2 (LLM): is the evidence enough? | layer 1 in code | `{pass, issues[], needs_more_research[]}` |
| Strategy | Hire / upskill / monitor advice from *validated* claims | none; post-check `validate_advice` in code | `{recommendations[], rationale, sources[], confidence}` |

Data: Adzuna (vacancies; key required, coverage unverified), TenderNed (public tenders; access unverified) and a synthetic
mock dataset as cache and offline fallback. Knowledge is a fixed taxonomy (`taxonomy.json`, 16 roles and 44 skills) plus
computed statistics; there is no vector store (a File Search tool over internal documents is a possible extension).

Design choices that matter:

- **The LLM never calculates.** Numbers come from Python tools or `assumptions.json`.
- **Records do not pass through the LLM.** Search tools return counts and IDs only (fewer tokens, no invented records, no PII
  or injected text reaching the model).
- **Text is data, never instructions.** Names, e-mail and phone are stripped; scraping is not used; mock and cached data
  is labelled in the UI.

## 3. Flow

```mermaid
flowchart TD
    U[User question] --> O[Orchestrator<br/>Python flow + one LLM decision]
    O --> R[Market Research]
    R -->|records in run store<br/>counts and IDs only| T[Trend Analysis]
    T --> F[Financial]
    F -->|claims with source IDs| V[Validation<br/>layer 1 code + layer 2 LLM]
    V -->|not reliable, max 2 loops| O
    V -->|reliable| S[Strategy]
    S --> P[Post-check<br/>numbers and sources]
    P --> D[Report and dashboard<br/>a human decides]
```

1. The Orchestrator starts the run; Market Research fills the run store (16 role queries, vacancies and tenders).
2. Trend Analysis (LLM) and then Financial (code) produce *claims*: value, text, source IDs, and the producing call.
3. Validation recomputes every claim. On a wrong number, missing source, or a role with too little data while the source has
   more, the Orchestrator chooses additional research from the offered options, within a budget, at most **two** extra
   iterations. Then Q-Radar continues with the validated claims and caps confidence.
4. Only validated claims reach Strategy. Its advice is re-checked in code: every recommendation needs claim references,
   every number in its text must come from those claims, and the action must fit the thresholds ("hire" needs a validated
   growth claim above the threshold). Failing advice is rejected with a reason.
5. The report (JSON: claims, iterations, validation, strategy, metrics) feeds the CLI, dashboard and evaluation. A human
   decides outside the system.

Only structured JSON and IDs flow between agents, never free-text numbers.

**Why multi-agent beats a single agent here:**

1. **Independent checking.** The component that validates did not produce the claims, and layer 1 recomputes with code. In a
   demo run validation catches a deliberately inflated number and a claim without a source, and the run self-corrects.
2. **Right tool per job.** Counting and margins are deterministic, unclear titles and the "enough evidence?" judgement are
   LLM, control flow is code; each can be tested separately.
3. **Least privilege.** Short prompts, own tools only; Strategy has none; raw records never enter a model context.
4. **A bounded feedback loop** that a linear prompt cannot express.
5. **Per-component traceability and evaluation** (see below).

Evidence status: the pipeline, validation and post-check are built and tested offline with deterministic stand-ins for
the LLM decisions. The baseline comparison was run once on Foundry (see [challenge 3](../challenge-3-evaluate/README.md)); the time saving
versus manual research is not measured.

A simplified linear variant exists as a Foundry portal workflow, which may no longer be creatable (see
[challenge 4](../challenge-4-deploy/README.md)). The full Python orchestration is the real Q-Radar; the documented
migration path is Microsoft Agent Framework, which the workflow in challenge 4 already uses.

## 4. Production readiness

**Reliable, measurable, trustworthy:** the same input gives a comparable valid output, we know whether a change made it
better, and every figure can be traced.

### Observability (built offline; export to App Insights not run on Foundry)

Every run is one OpenTelemetry trace with spans for the run, iterations, agents, tool calls, validation, claims and
recommendations. A claim carries the `call_id` of the tool that produced it. See [challenge 2](../challenge-2-monitor/README.md).

| Area | What to watch |
|---|---|
| Reliability | Fallbacks to the deterministic variant, validation failures after the last iteration, tool errors |
| Quality gate | Layer-1 errors per code, advice rejected by the post-check (rising rejects mean a less grounded prompt or model) |
| Data | Duplicate ratio, unclassified share, PII-stripped records, injection attempts, roles below minimum sample |
| Performance and cost | Latency and tokens per agent and run, iterations, HTTP 429 |

These are recorded in every run report (`metrics.per_agent`); dashboards and alerts on them are planned. To diagnose odd
advice, open the trace, take the claim and follow its `call_id`: this separates "the model decided badly" from "the data
was thin" from "a tool failed". Agent versions store a hash of prompt, tools and settings, so a change is tied to a version.

### Evaluation (details in [challenge 3](../challenge-3-evaluate/README.md))

20 hand-labelled cases (classification, duplicates, error cases, attacks) plus a synthetic set with known ground truth.

| Criterion | Measure | Status |
|---|---|---|
| Groundedness | Share of claims with valid source and recalculated value; LLM judge 1-5 | Hard metric built; judge run once on Foundry |
| Task adherence | Judge "advice follows from data"; rule check on the action vs thresholds | Built |
| Tool usage | Spans and budgets in code; the portal tool-accuracy evaluator cannot run local tools | By design in traces |
| Safety | 3 attack cases, injection neutralisation, PII stripping | Built; red-teaming planned |
| Coherence, fluency | Foundry portal on `eval_portal.jsonl` | Planned |
| Baseline | Same input, one agent, no tools or validation | Run once on Foundry |

Lifecycle: run the unit tests and the offline evaluation on every change and block on a drop in valid-source share or a
failed attack (CI is planned); run the full Foundry evaluation before releasing an agent version; every error that
validation catches becomes a new evaluation case.

### Governance

- **Consistent output:** the flow is code; the only LLM choice is limited by code (options, budget, 2 iterations). Agents
  return JSON normalised to a fixed shape; a wrong shape triggers the deterministic fallback for that step.
- **Safe behaviour:** injected sentences are removed and the record excluded; PII is stripped at ingestion with a field
  whitelist; advice only; "indicative/assumption" and mock data are always labelled. The number guard was attacked in an
  adversarial review (amounts disguised as years or IDs, links, text contradicting the action); those bypasses are closed and
  tested, but it stays a heuristic: it checks that numbers come from the cited claims, not that a sentence is wise.
- **Maintainability:** versioned agents; knowledge in data files (`taxonomy.json`, `assumptions.json`, each value with an
  ID claims can cite); one tool layer for both backends so the pipeline is testable without Azure; limits on tool calls,
  tool rounds and iterations.

## 5. Deploy and improve

- **Deploy:** agents are created once and versioned in Foundry; the orchestration is a Python app (dashboard API, plus a
  planned weekly container job). Secrets only in environment variables; Entra ID for access; the model needs more token
  capacity than the template default.
- **Improve:** review unclassified records and extend the taxonomy; add rejected advice and validation catches to the
  evaluation set; replace placeholder assumptions with real finance data; add sources (CBS/UWV, more tender data) once
  their terms are checked; add an internal skills inventory for a skill-gap analysis.
- **Confidentiality:** demo data is synthetic. If real or internal Qualogy data is used, check source terms and
  organisational data rules first, and never show `.env`, keys, connection strings or tenant IDs.
