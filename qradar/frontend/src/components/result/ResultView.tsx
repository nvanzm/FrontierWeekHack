import type { ReportView } from "../../domain/types";
import { AdviceCard } from "./AdviceCard";
import { GuardrailsCard } from "./GuardrailsCard";
import { RolesCard } from "./RolesCard";
import { UsageCard } from "./UsageCard";

export function ResultView({ report, text }: { report: ReportView; text: string }) {
  return (
    <div id="results">
      <AdviceCard report={report} />
      <RolesCard roles={report.roles} />
      <UsageCard report={report} />
      <GuardrailsCard report={report} />
      <details className="raw card">
        <summary>Show report as text (copy)</summary>
        <pre className="raw">{text}</pre>
      </details>
    </div>
  );
}
