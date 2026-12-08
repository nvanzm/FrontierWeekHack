import { useEffect, useMemo } from "react";

import { DashboardApi } from "../api/DashboardApi";
import { WorkflowGraph } from "../domain/WorkflowGraph";
import { DashboardStore } from "../store/DashboardStore";
import { useDashboard } from "../store/useDashboard";
import { Composer } from "./Composer";
import { ResultView } from "./result/ResultView";
import { KindLegend } from "./KindLegend";
import { StatusLine } from "./StatusLine";
import { WorkflowCanvas } from "./WorkflowCanvas";

export function App() {
  const graph = useMemo(() => WorkflowGraph.qradar(), []);
  const store = useMemo(() => new DashboardStore(new DashboardApi(), graph), [graph]);
  const state = useDashboard(store);

  const params = useMemo(() => new URLSearchParams(window.location.search), []);
  const presetQuestion = params.get("q") ?? "";

  useEffect(() => {
    void store.loadServerInfo();
    const savedRun = params.get("run");
    if (savedRun) void store.showSavedRun(savedRun);
    else if (presetQuestion) void store.start(presetQuestion);
  }, [store, params, presetQuestion]);

  const hasResult = state.phase === "done" && state.report !== null;
  const running = state.phase === "running";
  const phaseClass = hasResult ? "has-result" : running ? "running" : "";

  return (
    <div className={`app ${phaseClass}`}>
      <header>
        <span className="logo">Q-Radar</span>
        {state.backend && (
          <span className={`pill${state.backend === "foundry" ? " live" : ""}`}>
            {state.backend === "foundry" ? "Foundry (live agents)" : "offline (rules, no LLM)"}
          </span>
        )}
      </header>

      <main>
        <div className="hero">
          <h1>What do you want to research?</h1>
          <p>Three LLM agents and an orchestrator research the Dutch IT market; collection and margins run as code. The result is advice only.</p>
        </div>

        <div className="stage">
          <WorkflowCanvas graph={graph} session={state.session} compact={hasResult} />
          <StatusLine state={state} graph={graph} />
          <KindLegend />
        </div>

        {state.phase === "error" && state.error && (
          <div className="err">
            <b>Something went wrong.</b>
            <br />
            {state.error}
          </div>
        )}
        {hasResult && state.report && <ResultView report={state.report} text={state.reportText} />}
      </main>

      <Composer store={store} running={running} initialValue={presetQuestion} />
    </div>
  );
}
