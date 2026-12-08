import { useEffect, useMemo, useRef } from "react";

import { DashboardApi } from "../api/DashboardApi";
import { ScrollFocus } from "../domain/ScrollFocus";
import { WorkflowGraph } from "../domain/WorkflowGraph";
import { DashboardStore } from "../store/DashboardStore";
import { useDashboard } from "../store/useDashboard";
import { Composer } from "./Composer";
import { ResultView } from "./result/ResultView";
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
  // The workflow is largest at the very top of the page and shrinks while you scroll down to the output.
  const stage = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!stage.current) return;
    return new ScrollFocus().attach(stage.current);
  }, []);

  // While a run is busy the page does not scroll: everything that matters (graph, progress, tokens) is in view.
  useEffect(() => {
    if (!running) return;
    window.scrollTo({ top: 0 });
    document.documentElement.classList.add("locked");
    return () => document.documentElement.classList.remove("locked");
  }, [running]);

  // Like a chat: when an answer arrives, end on the last output instead of staying at the top.
  useEffect(() => {
    if (!state.report) return;
    const timer = window.setTimeout(
      () => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "smooth" }),
      250,
    );
    return () => window.clearTimeout(timer);
  }, [state.report]);

  const kinds = useMemo(() => (state.report ? WorkflowGraph.kindsFor(state.report.usage) : undefined), [state.report]);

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

        <div className="stage" ref={stage}>
          <WorkflowCanvas graph={graph} session={state.session} kinds={kinds} />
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
