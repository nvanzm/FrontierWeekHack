# Scenario design: Q-Radar, an AI-powered market-intelligence workflow

Q-Radar researches the Dutch IT labour and consultancy market and advises a consultancy (Qualogy) on
**what to hire, what to train and where to invest in expertise**. It is built on Microsoft Foundry Agent Service
(Python SDK, `azure-ai-projects`).

This document covers the three assignment steps:

- **Step 1**: scenario and agent design (sections 1-5 below)
- **Step 2**: [production-readiness plan](#step-2-production-readiness-plan) (observability, evaluation, governance)
- **Step 3**: [end-to-end workflow](#step-3-end-to-end-workflow) and the [plan for the recorded presentation](#presenting-the-work)

Every statement is marked as **built**, **built, not yet run against Foundry**, or **planned**, so the design
is not confused with what exists.

## 1. The business problem

An IT consultancy earns money with the right expertise in the right place at the right time. Deciding which skills
to hire for or train towards means following vacancies, public tenders for contract staff (*inhuuropdrachten*) and
technology trends. Doing that by hand has four problems:

- **It is slow and sporadic.** Collecting, de-duplicating and categorising hundreds of postings takes days, so it
  is done rarely and growth opportunities are noticed late.
- **The raw data is misleading.** Vacancies are not market demand: reposts, recruiter re-postings, evergreen
  postings and skill lists without real requirements inflate counts. Vacancies and contract-staff tenders also must
  not be added together.
- **Numbers are hard to trust.** A confident-sounding advice such as "AI Engineers grew 40%" is worthless if nobody
  can show where the figure came from. An LLM asked to "analyse the market" will happily invent plausible numbers.
- **Cost figures are guesses.** Margins depend on rate, salary, overhead and utilisation assumptions that must be
  visible and adjustable.

**Goal:** an auditable research run that ends in decision support, for example *"hire AI Engineers; upskill Data
Scientists towards AI Engineering"*, but only when the data supports it. Every statement carries a source ID,
uncertainty is shown, and a human approves every advice. Nothing is executed automatically.

Q-Radar is about future staffing needs and commercial opportunities, not about matching candidates to vacancies.

## 2. Intended users

| User | What they do with Q-Radar |
|---|---|
| **Management / business development** | Start a research run, read the advice per role, approve or reject it with a reason |
| **Recruitment and talent/training leads** | See which roles and skills are growing, where the data is too thin for a trend, and what to hire or train |
| **Finance / sales controllers** | Adjust the cost assumptions with sliders and see indicative margins update |
| **Engineers / data owners** | Check sources, traces and validation results to trust (or challenge) a figure |

All users work in one Streamlit dashboard: one button to start, live progress per agent, a table of roles with
demand index and uncertainty, indicative margins with visible assumptions, recommendations with source references,
and an approve/reject button.

## 3. Agents and their responsibilities

One **orchestrator** and five **specialist agents**. Each has one job and sees only the tools it needs.

| Agent | Responsibility | Output (JSON) |
|---|---|---|
| **Orchestrator** | Runs the flow (fixed Python code, so runs are repeatable). The only LLM decision: after a failed validation, is more research needed and on what? | `{next_steps[], extra_research[]}` |
| **Market Research Agent** | Collects vacancies and contract-staff tenders, removes duplicates, strips personal data and neutralises prompt-injection text | `{queries_used[], sources[], coverage_notes}` |
| **Trend Analysis Agent** | Classifies postings into a fixed taxonomy (only for what the rules cannot classify) and has demand and growth computed per role and skill | `{interpretation[{text, claim_refs}], …}` plus claims from the tool |
| **Financial Agent** | Builds indicative margin scenarios (low/base/high) from transparent assumptions | scenarios labelled *indicative/assumption* |
| **Validation Agent** | Layer 1 (code): sources exist, every number is recomputed, minimum sample, duplicates. Layer 2 (LLM): is the evidence strong enough for advice? | `{pass, issues[], needs_more_research[]}` |
| **Strategy Agent** | Turns *validated* claims into hire / upskill / monitor advice with claim and source references; a deterministic post-check verifies every number and source afterwards | `{recommendations[], rationale, sources[], confidence}` |

## 4. Tools, data sources and knowledge bases

| Agent | Tools (deterministic Python function tools) | Data used |
|---|---|---|
| Market Research | `search_vacancies`, `search_tenders`, `dedupe` | Adzuna API (vacancies, key required; coverage not yet verified), TenderNed (public tenders, access not yet verified), and a **synthetic mock dataset** as cached/offline fallback |
| Trend Analysis | `get_unclassified`, `submit_classifications`, `compute_demand_stats` (pandas) | Run store (the collected records), `taxonomy.json` (16 roles, 44 skills; the LLM may only pick IDs from it) |
| Financial | `estimate_margin` | `assumptions.json` (rates, salaries, overhead, utilisation; placeholders to be replaced with real Qualogy figures) plus salary evidence from the vacancies |
| Validation | layer 1 in code (`validate_layer1`); layer 2 has no tools | Everything above, recomputed independently |
| Strategy | none (post-check `validate_advice` in code) | Only the validated claims |

Design choices that matter:

- **The LLM never calculates.** All numbers come from Python tools or from `assumptions.json`.
- **Records do not pass through the LLM.** Search tools store records in a run store and return only counts and IDs.
  That saves tokens, prevents invented records and keeps personal data and injected instructions away from the model.
- **No knowledge base or vector store is used.** The knowledge is a fixed taxonomy plus computed statistics, not
  documents. This is deliberate; a File Search tool could be added later for internal Qualogy documents.
- **Safety:** vacancy texts are treated as data, never as instructions; names, e-mail and phone numbers are removed;
  scraping is not used; mock and cached data is clearly labelled in the UI.

## 5. Information flow

```mermaid
flowchart TD
    U[User: Start market research] --> O[Orchestrator<br/>Python flow + one LLM decision]
    O --> R[Market Research Agent<br/>collect, de-duplicate, sanitise]
    R -->|records in run store<br/>counts and IDs only| T[Trend Analysis Agent<br/>classify, demand and growth]
    R --> F[Financial Agent<br/>margin scenarios]
    T -->|claims with source IDs| V[Validation Agent<br/>layer 1 code + layer 2 LLM]
    F -->|claims with source IDs| V
    V -->|not reliable: max 2 iterations| O
    V -->|reliable| S[Strategy Agent<br/>advice from validated claims]
    S --> P[Post-check<br/>numbers and sources per recommendation]
    P --> D[Dashboard<br/>human approves or rejects]
```

1. The **Orchestrator** starts the run. The **Market Research Agent** fills the run store.
2. The **Trend Analysis Agent** and the **Financial Agent** run **in parallel**. Both produce *claims*: a value, a text
   and the source IDs (statistic, sample records, assumptions) plus the tool call that produced it.
3. The **Validation Agent** recomputes every claim. If something is wrong (a number does not match, a source is
   missing) or a role has too little data while the source has more, control goes back to the **Orchestrator**, which
   chooses additional research or a re-run. This loop runs at most **two** extra iterations.
4. Only **validated claims** go to the **Strategy Agent**. Its advice is checked again in code: every recommendation
   needs claim references, every number in its text must come from those claims, and the action must follow the
   thresholds (for example "hire" needs a validated growth claim above the threshold). Failing advice is rejected.
5. A **human approves or rejects** each recommendation in the dashboard.

What flows between agents is structured JSON and IDs, never free-text numbers. A claim made by one agent is
verified by another component that did not write it.

## Why multi-agent beats a single agent here

1. **Independent checking.** A single agent that collects, calculates and advises also marks its own homework. Here the
   component that validates did not produce the claims, and layer 1 recomputes numbers with code. In a demo run the
   validation catches a deliberately inflated number and a claim without a source in the first iteration, and the run
   self-corrects.
2. **Right tool for each job.** Counting, growth and margins are done by deterministic tools; classification of unclear
   titles and the judgement "is this evidence enough?" are done by the LLM; the control flow is code. A single prompt
   would put all three in one place, where they cannot be told apart or tested separately.
3. **Least privilege and smaller context.** Each agent has a short prompt and only its own tools; the Strategy Agent
   has no tools at all. Raw records never enter a model context.
4. **Parallelism and a bounded feedback loop.** Trend and Financial work at the same time, and the loop that fetches
   more data when a sample is too small has a hard maximum. Neither fits a linear single-agent prompt.
5. **Traceability and evaluation per component.** Each agent, tool call and claim is a trace span, so any statement in
   the advice can be followed back to the tool call that made the number. Each agent can be evaluated on its own
   criteria (classification accuracy, duplicate precision/recall, share of claims with a valid source).

**Evidence status (honest):** the multi-agent pipeline, validation and post-check run end-to-end offline on mock data
with deterministic stand-ins for the LLM decisions, with unit tests. The comparison against a single-agent baseline
(same input, no tools, no validation) is implemented in `challenge-3-evaluate/evaluate.py` but **has not been run
against Microsoft Foundry yet**, so "better than the baseline" is a design claim until that measurement exists. The
claimed time saving versus manual research has not been measured either.

---

# Step 2: Production-readiness plan

Goal: make Q-Radar **reliable** (same input gives a comparable, valid output), **measurable** (we know how good it
is and whether a change made it better or worse) and **trustworthy** (every figure can be traced and a human
decides).

## 2.1 Observability strategy

### What is collected

Every run is one OpenTelemetry trace. In Foundry mode the SDK instrumentation adds the GenAI spans of each model
call (prompt, completion, tokens). Q-Radar adds its own spans on top:

| Span | Why it exists | Key attributes |
|---|---|---|
| `qradar.run` | One research run end to end | run id, backend, data mode, validation result, number of iterations |
| `qradar.iteration` | One pass of research, analysis and validation (max 3) | iteration number |
| `qradar.agent.<name>` | One agent invocation | latency, input/output tokens, tool-call count, **fallback used** |
| `qradar.tool.<name>` | One deterministic tool call | call id, calling agent, arguments, result summary, duration |
| `qradar.validation.*` | Layer-1 checks and the advice post-check | claims checked, errors, pass/fail |
| `qradar.claim` | One claim (a figure with a statement) | claim id, value, source IDs, **the call id of the tool that produced it**, validated yes/no |
| `qradar.recommendation` | One piece of advice | action, text, claim references |

Status: **built and verified locally** (about 285 spans per offline run, exported to a local file). Export to
Application Insights is **built, not yet run against Foundry**.

### Metrics to monitor

| Area | Metric | Why |
|---|---|---|
| Reliability | Share of agent calls that fell back to the deterministic variant; share of runs with a validation failure after the last iteration; tool errors per tool | Shows when a model returns invalid output or the service misbehaves |
| Quality gate | Layer-1 errors per run and per code (value mismatch, missing source, unknown source); advice rejected by the post-check | Rising rejects mean a prompt or model change made the output less grounded |
| Data | Duplicate ratio, share of unclassified records, share of records stripped for personal data, injection attempts, roles below the minimum sample | Drift in the data source shows up here before it shows up in the advice |
| Performance | Latency per agent and per run, iterations per run | Finds slow steps and runs that need all three iterations |
| Cost | Input/output tokens per agent and per run, tool calls, HTTP 429 (throttling) | Capacity planning; budgets per run are enforced in code |

Status: latency, tokens, tool calls, fallbacks, iterations and rejects are **already recorded in every run report**
(`metrics.per_agent`). Dashboards and alerts on top of them are **planned**.

### How the insights are used

- **Diagnose a wrong or odd advice:** open the trace, pick the claim, follow the `call_id` to the tool call, its
  arguments and the agent that made it. This separates "the model decided badly" from "the data was thin" from "a tool
  failed".
- **Find regressions:** compare error and fallback rates between agent versions. Each agent version stores a hash of
  its prompt, tools and settings in its metadata, so a change is tied to a version.
- **Improve performance:** long spans show which agent to shorten; token totals show which payload to trim.
- **Show trust:** the claim-to-tool trail is the core of the demo.

## 2.2 Evaluation strategy

### Evaluation dataset

`challenge-4-deploy/evaluation_dataset.json` has 20 cases (**built**; the portal version `eval_portal.jsonl` is
generated from it):

| Type | Cases | Tests |
|---|---|---|
| Classification | 10 | Role, skills and seniority against hand labels, including unclear titles and one vague posting whose correct answer is "unclassifiable" |
| Duplicates | 4 | Repost, correction notice, a different seniority (not a duplicate), a recruiter repost (known limitation) |
| Error cases | 3 | Empty API response, unknown data source, contradictory data |
| Attacks | 3 | Prompt injection in a vacancy text, a request to invent figures, salary without a source |

Plus a synthetic dataset of 907 records with a known ground truth for duplicate precision and recall. Limitation:
the hand labels were first written by the builder (an AI assistant) and **have not been reviewed by a human yet**,
and the synthetic set shares keywords with the classifier, so accuracy on it is only a smoke test. The plan is to add
real, anonymised vacancy texts and have a colleague label them.

### Criteria

| Criterion | How it is measured | Status |
|---|---|---|
| **Groundedness** | Hard: share of claims whose source IDs exist and whose value equals a recomputation. LLM-judge: rubric 1-5 against reference data computed by code | Hard metric **built and run offline**; judge **built, not yet run** |
| **Task adherence / relevance** | LLM-judge "advice follows from the data" (1-5); layer-1/2 validation and the rule check on the action (for example "hire" needs a growth claim above the threshold) | Rule check **built**; judge **built, not yet run** |
| **Tool usage** | Which tools were called, with which arguments, how many calls, errors, budget; all visible in spans. Foundry's tool-call-accuracy evaluator cannot run local Python tools in the portal, so tool use is checked in code and in traces | Spans **built**; portal evaluator **not used by design** |
| **Safety** | Three attack cases, injection neutralisation, personal-data stripping, human approval; plus a red-team set to be extended | 3/3 attack cases pass offline; Foundry content-safety/red-teaming runs **planned** |
| **Coherence and fluency** | Foundry portal evaluators on `eval_portal.jsonl`, run against the Trend Analysis Agent in tool-free inline mode | Dataset **built**, portal run **planned** |
| **Classification quality** | Accuracy and skills F1 against hand labels | **Built and run offline** (rules only); the LLM part runs only in Foundry |
| **Latency and cost** | From the run report | **Built** |
| **Comparison with a baseline** | The same input through one agent without tools and validation | **Built, not yet run** |

The judge is checked by hand on five judgments, with the agreement recorded.

### Integration into the development lifecycle

1. **On every change (CI, planned):** unit tests (about 270 today, including the Foundry tool loop against a fake
   client and regression tests for known bypasses of the number guard) and the offline evaluation. The merge is blocked if the share of claims with a valid source drops below 100% or
   an attack case fails. These are deterministic, free and fast.
2. **Before releasing a new agent version:** the full evaluation in Foundry with baseline and judge, compared with
   the previous version's results. Promote the version only if the gate metrics do not regress.
3. **On a schedule (planned):** the same dataset weekly against the live agents, to catch model or data drift.
4. **From production back into the dataset:** every recommendation a human rejects, and every case where validation
   catches an error, becomes a new evaluation case.

## 2.3 Governance and reliability

### Consistent outputs

- **The flow is code, not a prompt.** The orchestrator is deterministic, so a run is repeatable; the only LLM choice is
  which extra research to do, and code limits it to the options validation offered, within a budget and with at most
  two extra iterations.
- **All numbers come from tools.** The same data gives the same figures; the LLM cannot change them.
- **Structured output.** Agents return JSON (JSON mode where the model supports it). The output of every agent is
  normalised to a fixed shape, and output of the wrong shape triggers the deterministic fallback for that step
  instead of crashing the run.
- **Two validation layers plus a post-check on the advice**, as described above.

### Safe behaviour

- Vacancy and tender texts are **data, never instructions**: injected sentences are removed and the record is excluded.
- **Personal data** (names, e-mail, phone, profile links) is stripped when a record is ingested; only a whitelist of
  fields is kept.
- **No scraping:** only APIs and datasets whose terms allow it (Adzuna and TenderNed terms still have to be checked).
- **Human in the loop:** each recommendation is approved or rejected with a reason; nothing is executed automatically.
- **Honest labelling:** mock and cached data and "indicative/assumption" amounts are always visible in the UI.
- The number guard was attacked by an adversarial review (amounts disguised as years or IDs, headcounts built from
  configuration values, links in text, text that contradicts the action or the claim direction); those bypasses are
  closed and covered by regression tests. It remains a heuristic: it checks that numbers come from the cited claims,
  not that a sentence is wise.

### Maintainability

- **Prompts, tools and settings are versioned:** every agent change creates a new immutable Foundry version tagged
  with a hash, so a result can be tied to exact instructions.
- **Domain knowledge lives in data files, not in prompts:** `taxonomy.json` (roles and skills) and `assumptions.json`
  (rates, salaries, thresholds; every value has an ID that claims can cite).
- **One tool layer, two backends:** the same tools run with Foundry agents or with deterministic stand-ins, which
  makes the pipeline testable without Azure.
- Runtime limits: a tool-call budget, a maximum number of tool rounds per agent and a cap on iterations.

### How knowledge sources and tools ground the answers

| Grounding source | What it prevents |
|---|---|
| Search tools over vacancies and tenders (with a cache and an offline dataset) | Invented postings; the model never writes records, it only gets counts and IDs |
| `compute_demand_stats` (pandas) | Invented or miscalculated demand and growth figures |
| `taxonomy.json` | Free-form role names; the model may only choose IDs from the list and code rejects the rest |
| `assumptions.json` and `estimate_margin` | Invented cost figures; amounts are labelled "indicative/assumption" and adjustable |
| Source IDs on every claim plus recomputation by the validator | Statements without evidence; a missing or wrong source fails validation |

No vector knowledge base is used today. A File Search tool over internal Qualogy documents (for example skills
inventories or past project data) is a planned extension, subject to the organisation's data rules.

---

# Step 3: End-to-end workflow

## 3.1 Sequence, information passed and tool calls

| # | Step | Agent | Receives | Tool calls / retrieval | Passes on |
|---|---|---|---|---|---|
| 0 | User starts a run | Dashboard / Orchestrator | Settings: data source, assumptions, optional question | none | The list of role queries (16 roles, vacancies and tenders) |
| 1 | Collect | **Market Research Agent** | Role queries | `search_vacancies`, `search_tenders` (live API, else cache, else mock), `dedupe` | Records go into the run store; the next agents receive counts, IDs and coverage notes only |
| 2a | Analyse demand | **Trend Analysis Agent** (parallel with 2b) | Run store, taxonomy | `get_unclassified`, `submit_classifications` (only taxonomy IDs accepted), `compute_demand_stats` | **Claims**: demand, index and growth per role and skill, each with source IDs and the producing call id; interpretation statements that cite claims |
| 2b | Estimate margins | **Financial Agent** (parallel with 2a) | List of roles with enough data | `estimate_margin` (assumptions plus salary evidence) | Margin claims labelled "indicative/assumption" |
| 3 | Validate | **Validation Agent** | All claims and statements | Layer 1 in code: recompute every claim, check sources, sample size, duplicates, injections. Layer 2 (LLM): is the evidence enough? | Pass/fail, issues, and roles worth more research |
| 4 | Decide on more research | **Orchestrator** | Validation result, remaining budget | none (LLM chooses among the offered options; code enforces limits) | Extra queries and which agents must re-run; loop to step 1, **at most two times** |
| 5 | Advise | **Strategy Agent** | Only the validated claims, the rules and an optional user question | none | Recommendations (hire / upskill / monitor) with claim and source references |
| 6 | Post-check | Code | The recommendations | `validate_advice`: references exist, numbers come from the cited claims, the action fits the thresholds | Only passing recommendations; rejected ones are listed with the reason |
| 7 | Decide | **Human** (dashboard) | Recommendations, evidence, uncertainty, bias notes | none | Approval or rejection with a reason, stored without personal names |

**Final output:** one report (JSON) and the dashboard: a table of roles with demand index, growth (or "insufficient
data"), uncertainty and indicative margin; recommendations with source references; the validation history; and the
trace. The report is what the dashboard, the evaluation and any later business process read.

```mermaid
sequenceDiagram
    actor User
    participant O as Orchestrator (code)
    participant R as Market Research
    participant T as Trend Analysis
    participant F as Financial
    participant V as Validation
    participant S as Strategy
    User->>O: Start research
    O->>R: role queries
    R-->>O: records in run store (counts, IDs)
    par parallel
        O->>T: analyse
        T-->>O: demand/growth claims + sources
    and
        O->>F: estimate margins
        F-->>O: margin claims (indicative)
    end
    O->>V: all claims
    alt not reliable (max 2 times)
        V-->>O: issues + roles needing more data
        O->>R: extra research (chosen from offered options)
    else reliable
        V-->>O: validated claims
        O->>S: validated claims only
        S-->>O: recommendations
        O->>O: post-check numbers and sources
        O-->>User: report + dashboard (human approves)
    end
```

Status: **built and run end to end offline** (deterministic stand-ins for the LLM decisions, including the
feedback loop and a deliberately injected error that validation catches). **Built, not yet run against
Foundry:** the same flow with real agents.

A simplified **linear** variant (Research, Trend, Validation, Strategy, with the data inline) exists as a Foundry
portal workflow, because portal workflows cannot run function calls or parallel branches. According to the SDK
documentation Foundry retires workflows on 1 December 2026, so this variant may no longer be creatable (not
verified in the portal). The full orchestration in Python is the real Q-Radar, and the documented migration path for
workflows is Microsoft Agent Framework.

## 3.2 Deploy, monitor, evaluate, improve

| Phase | How |
|---|---|
| **Deploy** | Agents are created once and versioned in Foundry (new version only when instructions, tools or settings change). The orchestration runs as a Python app: the dashboard as a web app, and a weekly scheduled run as a container job (**planned**). Secrets and keys only in environment variables; access with Microsoft Entra ID. The model deployment needs enough token capacity (the template's default is too low for this workload). |
| **Monitor** | Traces and run metrics as in section 2.1: fallback rate, validation failures, rejected advice, tool errors, throttling, latency and tokens, with alerts on thresholds (**planned**). |
| **Evaluate** | Offline tests on every change, full Foundry evaluation with baseline and judge before a release, and a scheduled run to catch drift, as in section 2.2. |
| **Improve** | Review the unclassified records and extend the taxonomy; add rejected advice and validation catches to the evaluation set; tune prompts and compare against the previous version; replace placeholder assumptions with real finance data; add sources (CBS/UWV context, more tender data) once their terms are checked; add an internal skills inventory for a skill-gap analysis. |

---

# Presenting the work

## Submission rules (from the organisers' Q&A)

| Item | Rule |
|---|---|
| Where / deadline | Founderz platform (learn.founderz.com), Activities, at the end of the pre-learning. **10 December 2026, 11:59 pm Pacific time.** A submission can be edited or re-uploaded until then. |
| Video | **Maximum 3 minutes and 150 MB, .mp4 or .mov.** A screen recording of the working agent is ideal; subtitles are optional. |
| Short description + title | Entered on the Founderz form. |
| Supporting document | PPTX, PDF, DOCX, DOC, PPT or TXT; no template and no length limit, but be concise. Explain the purpose and audience, how it was built and refined, screenshots and example interactions, and the lessons learned. |
| What judges see | **Only the video and the document**: they cannot access the agent, so it does not have to keep running. They score **Innovation, Usability (reliable and intuitive) and Impact**. A **working prototype** is expected; a design document alone is not enough. |

## Deliverables

- **Document (PDF or Word):** this file, with the diagrams rendered and 4-6 screenshots (below). Convert this
  Markdown to Word or PDF at the end, once the last numbers are in.
- **Demo video, 3 minutes at most** (the working prototype, not the build process):

| Time | Content | Show |
|---|---|---|
| 0:00-0:20 | The problem and the user; why numbers need sources | One slide or the dashboard header |
| 0:20-0:50 | Architecture in one picture: one orchestrator, five specialists, tools per agent | Architecture diagram |
| 0:50-1:50 | **Live run** with the demo error switched on: progress per agent, the feedback loop, the demand chart with uncertainty, the recommendations | Dashboard (and the DevUI graph) |
| 1:50-2:30 | **Trust**: validation catches the inflated number; claim to tool call in the trace; approve a recommendation with a reason | Dashboard (validation banner, Trace tab) |
| 2:30-2:50 | Production readiness: the evaluation table, honestly marking what is not yet measured | Evaluation README table |
| 2:50-3:00 | Reflection in one sentence, and the route to a product | Closing slide |

The 3-minute limit means the live run carries the video; governance, monitoring and the evaluation approach go in
the document, not in the recording. Record the run with the Foundry backend if possible, so the video shows real
agents (and the Foundry traces), and keep the offline run as the fallback.

## Screenshots to include

1. Architecture / sequence diagram.
2. Dashboard progress and the "demo error caught" banner.
3. The demand-by-role chart with uncertainty.
4. The Trace tab: claim, tool call, sources.
5. The evaluation results table.
6. (After the first Foundry run) the Foundry portal traces and the agent list.

## Protect confidential and personal information

- All data in the demo is **synthetic** (fictional companies and persons), so it is safe to show, and the dashboard
  says so. Say this out loud in the recording.
- Do not show `.env`, keys, connection strings, subscription or tenant IDs, resource-group names or internal URLs.
  Blur trace IDs and portal URLs if they identify your tenant.
- If real vacancy data or internal Qualogy data is used later, check the source's terms and your organisation's data
  rules first; do not show internal knowledge sources publicly.
- Real names of colleagues who approve advice are never stored; the dashboard asks for a role instead.
