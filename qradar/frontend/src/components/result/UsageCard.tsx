import type { AgentUsage, ReportView } from "../../domain/types";
import { Formatter } from "../../format/Formatter";
import { Bar, Card } from "../ui";

function Tile({ value, label }: { value: string; label: string }) {
  return (
    <div className="tile">
      <div className="v">{value}</div>
      <div className="l">{label}</div>
    </div>
  );
}

/** Pipeline order, so rows that ran as code sit between the model agents the way the workflow runs. */
const STEP_ORDER = ["orchestrator", "research", "trend", "financial", "validation", "strategy"];

type UsageRow =
  | { kind: "agent"; key: string; label: string; agent: AgentUsage }
  | { kind: "code"; key: string; label: string };

function AgentRow({ agent, maxTokens }: { agent: AgentUsage; maxTokens: number }) {
  const total = agent.tokens_in + agent.tokens_out;
  return (
    <tr>
      <td>
        <b>{agent.label}</b>
      </td>
      <td className="num">{agent.calls}</td>
      <td className="num">{Formatter.seconds(agent.latency_s)}</td>
      <td>
        <Bar
          width={Math.max(3, (total / maxTokens) * 100)}
          parts={[
            { percent: total ? (agent.tokens_in / total) * 100 : 0 },
            { percent: total ? (agent.tokens_out / total) * 100 : 0, className: "o" },
          ]}
        />
      </td>
      <td className="num">{Formatter.number(total)}</td>
      <td className="num">{Formatter.euro(agent.cost_eur)}</td>
    </tr>
  );
}

export function UsageCard({ report }: { report: ReportView }) {
  const u = report.usage;
  const maxTokens = Math.max(1, ...u.agents.map((a) => a.tokens_in + a.tokens_out));
  const rows: UsageRow[] = [
    ...u.agents.map((agent): UsageRow => ({ kind: "agent", key: agent.key, label: agent.label, agent })),
    ...u.code_steps.map((step): UsageRow => ({ kind: "code", ...step })),
  ].sort((a, b) => STEP_ORDER.indexOf(a.key) - STEP_ORDER.indexOf(b.key));
  const hint =
    report.backend === "foundry"
      ? `Measured via Foundry (${report.model ?? "model"}). Price is an assumption: € ${Formatter.number(u.price_in, 2)} per 1M input and € ${Formatter.number(u.price_out, 2)} per 1M output tokens.`
      : "Offline run: there are no LLM calls, so no tokens or cost.";
  return (
    <Card title="Tokens and cost" hint={hint}>
      <div className="tiles">
        <Tile value={Formatter.number(u.tokens_total)} label={`total tokens (${Formatter.number(u.tokens_in)} in · ${Formatter.number(u.tokens_out)} out)`} />
        <Tile value={Formatter.euro(u.cost_eur)} label="estimated cost of this run" />
        <Tile value={Formatter.seconds(u.latency_s)} label={`duration · ${u.iterations} iterations`} />
        <Tile value={Formatter.number(u.tool_calls)} label={`tool calls · ${u.fallbacks} fallbacks`} />
      </div>
      <div className="legend2">
        <span>
          <i style={{ background: "var(--accent)" }} />
          input
        </span>
        <span>
          <i style={{ background: "#6366f1" }} />
          output
        </span>
      </div>
      <table>
        <thead>
          <tr>
            <th>Agent</th>
            <th className="num">Calls</th>
            <th className="num">Time</th>
            <th style={{ width: "34%" }}>Tokens</th>
            <th className="num">Total</th>
            <th className="num">Cost</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) =>
            row.kind === "code" ? (
              <tr key={row.key} className="dim">
                <td>
                  <b>{row.label}</b>
                </td>
                <td className="num">—</td>
                <td className="num">—</td>
                <td className="na">code, no tokens</td>
                <td className="num">—</td>
                <td className="num">—</td>
              </tr>
            ) : (
              <AgentRow key={row.key} agent={row.agent} maxTokens={maxTokens} />
            ),
          )}
        </tbody>
      </table>
    </Card>
  );
}
