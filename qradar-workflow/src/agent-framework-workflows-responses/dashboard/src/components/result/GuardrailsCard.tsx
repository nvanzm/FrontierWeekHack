import { type ReactNode, useState } from "react";

import type { ReportView } from "../../domain/types";
import { Formatter } from "../../format/Formatter";
import { Card, Chip } from "../ui";

function Layer({ number, ok, title, children }: { number: number; ok: boolean; title: string; children: ReactNode }) {
  return (
    <div className={`layer ${ok ? "ok" : "bad"}`}>
      <div className="n">{number}</div>
      <div style={{ minWidth: 0 }}>
        <div className="t">{title}</div>
        {children}
      </div>
    </div>
  );
}

export function GuardrailsCard({ report }: { report: ReportView }) {
  const g = report.guardrails;
  const [open, setOpen] = useState<number | null>(null);
  const claimsPercent = g.claims_checked ? ((g.claims_valid ?? 0) / g.claims_checked) * 100 : 0;
  const last = g.iterations[g.iterations.length - 1];
  const pc = g.post_check;

  return (
    <Card title="Guardrails" hint="Five layers between the raw data and the advice. Click an iteration for the details.">
      <div className="layers">
        <Layer number={1} ok title="Input hygiene">
          <div className="d">{Formatter.number(g.records_total)} records cleaned before any agent sees them.</div>
          <div className="flags">
            {g.hygiene.length ? (
              g.hygiene.map((flag) => (
                <Chip key={flag.flag}>
                  {flag.label}: <b>{Formatter.number(flag.count)}</b>
                </Chip>
              ))
            ) : (
              <Chip>nothing notable</Chip>
            )}
          </div>
        </Layer>

        <Layer number={2} ok={g.final_pass} title="Layer 1: code recomputes every claim">
          {g.claims_checked !== null && (
            <div className="d">
              {Formatter.number(g.claims_valid)} of {Formatter.number(g.claims_checked)} claims recomputed and confirmed ·{" "}
              {Formatter.number(g.statements_valid)} interpretations with a source.
            </div>
          )}
          <div className="progress">
            <i style={{ width: `${claimsPercent}%` }} />
          </div>
          <div className="iters">
            {g.iterations.map((it, i) => (
              <button key={it.iteration} type="button" className={`it ${it.l1_pass && it.l2_pass ? "ok" : "bad"}`} onClick={() => setOpen(open === i ? null : i)}>
                Iteration {it.iteration} {it.l1_pass ? "✅" : `❌ ${it.l1_errors} ${Formatter.plural(it.l1_errors, "error")}`}
              </button>
            ))}
          </div>
          {open !== null && g.iterations[open] && (
            <div className="detail open">
              <b>Iteration {g.iterations[open].iteration}</b> · layer 1: {g.iterations[open].l1_pass ? "passed" : "not passed"} (
              {g.iterations[open].l1_errors} errors, {g.iterations[open].l1_warnings} warnings, {g.iterations[open].l1_info} info) ·{" "}
              {g.iterations[open].extra_research} roles for additional research
              {g.iterations[open].l1_errors_list.length > 0 && (
                <ul>
                  {g.iterations[open].l1_errors_list.map((message) => (
                    <li key={message}>{message}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </Layer>

        <Layer number={3} ok={Boolean(last?.l2_pass)} title="Layer 2: an LLM judges the coherence">
          <div className="d">Checks that the story matches the validated claims and that coverage is sufficient.</div>
          <div className="iters">
            {g.iterations.map((it) => (
              <span key={it.iteration} className={`it ${it.l2_pass ? "ok" : "bad"}`}>
                Iteration {it.iteration} {it.l2_pass ? "✅" : "❌"}
              </span>
            ))}
          </div>
          {last && last.l2_issues.length > 0 && (
            <div className="detail open">
              <b>Latest findings</b>
              <ul>
                {last.l2_issues.map((message) => (
                  <li key={message}>{message}</li>
                ))}
              </ul>
            </div>
          )}
        </Layer>

        <Layer number={4} ok={pc.rejected === 0} title="Post-check on the advice">
          <div className="d">
            {pc.n_valid} of {pc.n_recommendations} recommendations passed the check (source, action and numbers).
            {pc.rejected > 0 && <b style={{ color: "#fca5a5" }}> {pc.rejected} rejected and not shown as advice.</b>}
          </div>
        </Layer>

        <Layer number={5} ok title="Human approves">
          <div className="d">{g.human_approval}</div>
        </Layer>
      </div>

      {report.demo_error && (
        <div className="warn">
          Demo error: inflated value {report.demo_error.value_error_caught ? "✅ caught" : "❌ missed"} · missing source{" "}
          {report.demo_error.source_error_caught ? "✅ caught" : "❌ missed"}
        </div>
      )}
      {g.warnings.map((warning) => (
        <div key={warning} className="warn">
          ⚠️ {warning}
        </div>
      ))}
    </Card>
  );
}
