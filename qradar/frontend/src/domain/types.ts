/** Shapes of the JSON documents the Python server sends (see ReportViewBuilder in qradar_dashboard.py). */

export type Level = "low" | "medium" | "high";
export type NodeState = "idle" | "running" | "done";

export interface RoleRow {
  label: string;
  index: number;
  index_text: string;
  growth: number | null;
  growth_text: string;
  margin: number | null;
  margin_text: string;
  uncertainty: Level | string;
}

export interface Recommendation {
  id: string;
  action: string;
  text: string;
  claims: string[];
  role: string | null;
  to_role: string | null;
}

export interface RejectedRecommendation {
  id: string;
  text: string;
  issues: string[];
}

export interface AgentUsage {
  key: string;
  label: string;
  calls: number;
  latency_s: number;
  tokens_in: number;
  tokens_out: number;
  tool_calls: number;
  fallbacks: number;
  backend: string;
  cost_eur: number;
}

export interface Usage {
  tokens_in: number;
  tokens_out: number;
  tokens_total: number;
  agents: AgentUsage[];
  /** Steps that ran as code in this run (no model calls); a run saved before the change has none. */
  code_steps: { key: string; label: string }[];
  cost_eur: number;
  price_in: number;
  price_out: number;
  latency_s: number;
  tool_calls: number;
  iterations: number;
  fallbacks: number;
}

export interface IterationView {
  iteration: number;
  l1_pass: boolean;
  l1_errors: number;
  l1_warnings: number;
  l1_info: number;
  extra_research: number;
  l1_errors_list: string[];
  l2_pass: boolean;
  l2_issues: string[];
}

export interface HygieneFlag {
  flag: string;
  label: string;
  count: number;
}

export interface Guardrails {
  claims_checked: number | null;
  claims_valid: number | null;
  statements_valid: number | null;
  iterations: IterationView[];
  final_pass: boolean;
  post_check: { pass: boolean; n_recommendations: number; n_valid: number; rejected: number };
  hygiene: HygieneFlag[];
  records_total: number;
  warnings: string[];
  advice_only: string;
}

export interface ReportView {
  run_id: string;
  question: string | null;
  backend: string;
  model: string | null;
  data_mode: string;
  synthetic: boolean;
  demo_error: { value_error_caught: boolean; source_error_caught: boolean } | null;
  confidence: Level | string;
  rationale: string;
  recommendations: Recommendation[];
  rejected: RejectedRecommendation[];
  roles: RoleRow[];
  usage: Usage;
  guardrails: Guardrails;
}

/** Server-sent events of POST /api/run. */
export type RunEvent =
  | { type: "start"; message: string; backend: string }
  | { type: "node"; id: string; state: "running" | "done"; runs: number }
  | { type: "report"; view: ReportView; text: string }
  | { type: "error"; message: string };

export interface ServerInfo {
  backend: string;
  price_in: number;
  price_out: number;
}

export interface SavedRun {
  view?: ReportView;
  text?: string;
  error?: string;
}

