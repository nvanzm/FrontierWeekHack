import type { ReportView } from "../../domain/types";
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

export function UsageCard({ report }: { report: ReportView }) {
  const u = report.usage;
  const maxTokens = Math.max(1, ...u.agents.map((a) => a.tokens_in + a.tokens_out));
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
          {u.agents.map((agent) => {
            const total = agent.tokens_in + agent.tokens_out;
            return (
              <tr key={agent.key}>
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
          })}
        </tbody>
      </table>
    </Card>
  );
}
