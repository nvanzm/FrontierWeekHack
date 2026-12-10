import type { Recommendation, ReportView } from "../../domain/types";
import { Presentation } from "../../domain/Presentation";
import { Formatter } from "../../format/Formatter";
import { Card, Chip } from "../ui";

function Rec({ rec }: { rec: Recommendation }) {
  return (
    <div className={`rec ${rec.action}`}>
      <span className="rid">{rec.id}</span>
      {rec.text}
      <div className="src">
        {rec.claims.map((claim) => (
          <span key={claim}>{claim}</span>
        ))}
      </div>
    </div>
  );
}

function Verdict({ report }: { report: ReportView }) {
  return (
    <div className="verdict">
      {Presentation.ACTIONS.map((action) => {
        const count = report.recommendations.filter((r) => r.action === action.key).length;
        return (
          <Chip key={action.key} tone={count ? action.tone : "gray"}>
            <b>{count}</b> {action.key}
          </Chip>
        );
      })}
      {report.rejected.length > 0 && (
        <Chip tone="red">
          <b>{report.rejected.length}</b> rejected
        </Chip>
      )}
    </div>
  );
}

export function AdviceCard({ report }: { report: ReportView }) {
  const confidence = Presentation.confidence(report.confidence);
  const other = report.recommendations.filter((r) => !Presentation.isKnownAction(r.action));
  return (
    <Card
      title={
        <>
          Recommendations <Chip tone={confidence.tone}>{confidence.label}</Chip>{" "}
          <Chip tone={report.guardrails.final_pass ? "green" : "amber"}>
            {report.guardrails.final_pass ? "validation passed" : "validation not fully passed"}
          </Chip>
          {report.synthetic && <Chip>synthetic data</Chip>}
        </>
      }
    >
      <p className="q">
        {report.question ? `Question: ${report.question}` : "Standard market research"} · run {report.run_id}
      </p>
      <Verdict report={report} />
      {report.rationale && <blockquote>{report.rationale}</blockquote>}

      {Presentation.ACTIONS.map((action) => {
        const items = report.recommendations.filter((r) => r.action === action.key);
        return items.length ? (
          <div key={action.key}>
            <div className="group">
              {action.icon} {action.title}
            </div>
            {items.map((rec) => (
              <Rec key={rec.id} rec={rec} />
            ))}
          </div>
        ) : null;
      })}
      {other.length > 0 && (
        <div>
          <div className="group">OTHER</div>
          {other.map((rec) => (
            <Rec key={rec.id} rec={rec} />
          ))}
        </div>
      )}

      {report.rejected.length > 0 && (
        <details className="fold">
          <summary>
            ❌ {report.rejected.length} {Formatter.plural(report.rejected.length, "recommendation")} rejected by the
            post-check (not shown as advice)
          </summary>
          {report.rejected.map((rec) => (
            <div key={rec.id} className="rec rejected">
              <span className="rid">{rec.id}</span>
              {rec.text}
              {rec.issues.map((issue) => (
                <div key={issue} className="iss">
                  ↳ {issue}
                </div>
              ))}
            </div>
          ))}
        </details>
      )}
    </Card>
  );
}
