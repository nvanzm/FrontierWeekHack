import { useEffect, useMemo } from "react";

import { DashboardApi } from "../api/DashboardApi";
import { LayoutStorage } from "../domain/LayoutStorage";
import { WorkflowGraph } from "../domain/WorkflowGraph";
import { DashboardStore } from "../store/DashboardStore";
import { useDashboard } from "../store/useDashboard";
import { Composer } from "./Composer";
import { ResultView } from "./result/ResultView";
import { StatusLine } from "./StatusLine";
import { WorkflowCanvas } from "./WorkflowCanvas";

export function App() {
  const graph = useMemo(() => WorkflowGraph.qradar(), []);
  const layout = useMemo(() => new LayoutStorage(), []);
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
          <p>One orchestrator and five specialists research the Dutch IT market. A human approves the recommendations.</p>
        </div>

        <div className="stage">
          <WorkflowCanvas graph={graph} session={state.session} layout={layout} compact={hasResult} />
          <StatusLine state={state} graph={graph} />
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
