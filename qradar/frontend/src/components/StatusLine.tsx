import { useEffect, useState } from "react";

import type { DashboardState } from "../store/DashboardStore";
import { Formatter } from "../format/Formatter";
import { WorkflowGraph } from "../domain/WorkflowGraph";

/** One quiet line under the graph: what is running now, or how the last run went. Empty when idle. */
export function StatusLine({ state, graph }: { state: DashboardState; graph: WorkflowGraph }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (state.phase !== "running") return;
    const timer = window.setInterval(() => setNow(Date.now()), 500);
    return () => window.clearInterval(timer);
  }, [state.phase]);

  let content: React.ReactNode = null;
  if (state.phase === "running") {
    const names = state.session.runningNodes
      .map((id) => graph.nodes.find((n) => n.id === id)?.title)
      .filter(Boolean)
      .join(" + ");
    const seconds = Math.round((now - (state.startedAt ?? now)) / 1000);
    content = (
      <>
        Working: <b>{names || "please wait"}</b> · {seconds} s
      </>
    );
  } else if (state.phase === "done" && state.report) {
    const u = state.report.usage;
    content = (
      <>
        Done in <b>{Formatter.seconds(u.latency_s)}</b> · {Formatter.number(u.tokens_total)} tokens ·{" "}
        {Formatter.euro(u.cost_eur)}
      </>
    );
  }
  return (
    <div className={`status${state.phase === "running" ? " running" : ""}`} role="status" aria-live="polite">
      {content}
    </div>
  );
}
