# Workflow orchestration

Which Q-Radar steps run as LLM agents and which run as deterministic code, the shape of the resulting
graph, and the invariants that must hold when a step moves from one category to the other.

## ADDED Requirements

### Requirement: Collection of market records runs deterministically

The research step SHALL collect vacancies and contract-staff tenders without invoking an LLM agent. The step
SHALL execute every query produced by the current iteration's query list, de-duplicate both datasets, and derive
its coverage notes from the run context.

#### Scenario: A full iteration collects every query

- **WHEN** the research step runs for an iteration whose query list holds N queries
- **THEN** the run's search log contains one search per query, both datasets have been de-duplicated, and no
  LLM call was made for the research step

#### Scenario: Collection is identical to the previous agent-driven path

- **WHEN** a complete offline run is executed before and after this change with the same seed and data mode
- **THEN** the record counts per dataset, the search log entries, and the resulting statistics claims are
  identical

#### Scenario: Coverage notes are still reported

- **WHEN** the consolidated report is produced
- **THEN** `report["research"]["coverage_notes"]` is a non-empty string derived from the run context

### Requirement: Margin estimation runs deterministically

The pipeline SHALL produce an indicative margin and its `C-FIN` claims for every focus role without invoking an
LLM agent. Margins SHALL continue to originate solely from the `estimate_margin` tool.

#### Scenario: Every focus role gets a margin

- **WHEN** the collect step runs for an iteration with a non-empty focus-role list
- **THEN** `ctx.financial` holds an entry for each focus role and the claim set contains that role's `C-FIN`
  claims, with no LLM call made for the financial step

#### Scenario: Margins remain labelled as assumptions

- **WHEN** the report renders the financial section
- **THEN** each margin is still marked indicative, and no recommendation presents a margin as proof of
  commercial feasibility

### Requirement: The report contract is unchanged by removing an agent

Removing a step's LLM agent SHALL NOT change the shape of the consolidated report. Every key that existed before
the change SHALL still exist, including `metrics.per_agent`.

#### Scenario: Report keys survive

- **WHEN** a run completes after this change
- **THEN** the report contains the same top-level keys as before, and `metrics.per_agent` contains an entry for
  every agent that actually ran

#### Scenario: Dashboard view builds from the report

- **WHEN** the dashboard builds its view from a report produced after this change
- **THEN** the view renders without error, and the per-agent token and cost panel lists only agents that ran

### Requirement: Removed agents remain defined and deployable

An agent removed from the production pipeline SHALL remain registered in the agent registry with its prompt,
tools and version hash intact, so that it can still be deployed and demonstrated independently.

#### Scenario: Registry still holds every agent

- **WHEN** the agent registry is enumerated for deployment
- **THEN** the market-research and financial agent specifications are present with unchanged instructions and
  tool lists, and deploying them creates no new version

#### Scenario: Challenge 1 still demonstrates its agents

- **WHEN** the Challenge 1 build script is run
- **THEN** it deploys and executes the Market Research Agent and the Trend Analysis Agent end to end, with
  their tool calls visible

### Requirement: The workflow graph shows where the model is used

The Agent Framework workflow and the dashboard graph SHALL contain one node per pipeline step, and each node
SHALL indicate whether it invokes an LLM or runs deterministically.

#### Scenario: Deterministic nodes are distinguishable

- **WHEN** the dashboard renders the workflow graph
- **THEN** steps that invoke an LLM are visually distinct from steps that run deterministically, and the legend
  explains the distinction

#### Scenario: Graph has no orphaned nodes or edges

- **WHEN** the workflow is built
- **THEN** every edge connects two existing executors, every executor is reachable from the start executor, and
  node identifiers in the dashboard match the executor identifiers that emit progress events

#### Scenario: Progress events still light the graph

- **WHEN** a run is streamed to the dashboard
- **THEN** each node transitions to running and then to done, and the loop edge is highlighted when the
  feedback loop is taken

### Requirement: A run costs measurably less after the change

The change SHALL reduce the measured token usage of a comparable run, and the reduction SHALL be verifiable from
the run report.

#### Scenario: Token usage drops

- **WHEN** a Foundry run is compared with the recorded baseline run of 103,451 tokens across 16 agent calls
- **THEN** the new run reports no agent calls for the research and financial steps, and a total token count at
  least 30% lower
