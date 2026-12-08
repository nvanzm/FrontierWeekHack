import type { DashboardApi } from "../api/DashboardApi";
import { RunSession } from "../domain/RunSession";
import type { ReportView, RunEvent } from "../domain/types";
import type { WorkflowGraph } from "../domain/WorkflowGraph";

export type Phase = "idle" | "running" | "done" | "error";

export interface DashboardState {
  phase: Phase;
  session: RunSession;
  report: ReportView | null;
  reportText: string;
  error: string | null;
  startedAt: number | null;
  backend: string | null;
}

/**
 * Owns everything that changes during a run and tells subscribers when it did (the contract React's
 * useSyncExternalStore expects). Views never call the API themselves; they ask the store.
 */
export class DashboardStore {
  private state: DashboardState = {
    phase: "idle",
    session: RunSession.EMPTY,
    report: null,
    reportText: "",
    error: null,
    startedAt: null,
    backend: null,
  };
  private readonly listeners = new Set<() => void>();

  constructor(
    private readonly api: DashboardApi,
    private readonly graph: WorkflowGraph,
  ) {}

  // --- useSyncExternalStore contract (arrow functions keep `this`) --------------------------------------------
  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getSnapshot = (): DashboardState => this.state;

  // --- queries -------------------------------------------------------------------------------------------------
  isRunning(): boolean {
    return this.state.phase === "running";
  }

  /** Same rule as ChatGPT and Claude: nothing can be sent while a run is busy or while the box is empty. */
  canSubmit(message: string): boolean {
    return !this.isRunning() && message.trim().length > 0;
  }

  // --- commands ------------------------------------------------------------------------------------------------
  async loadServerInfo(): Promise<void> {
    try {
      this.patch({ backend: (await this.api.info()).backend });
    } catch {
      /* the badge simply stays empty */
    }
  }

  async start(message: string): Promise<void> {
    if (!this.canSubmit(message)) return;
    this.patch({
      phase: "running",
      session: RunSession.EMPTY,
      report: null,
      reportText: "",
      error: null,
      startedAt: Date.now(),
      });
    try {
      await this.api.streamRun(message.trim(), (event) => this.handle(event));
      if (this.state.phase === "running") this.fail("The connection closed before the run finished.");
    } catch (error) {
      this.fail(error instanceof Error ? error.message : String(error));
    }
  }

  async showSavedRun(runId: string): Promise<void> {
    const saved = await this.api.savedRun(runId);
    if (saved.view) {
      this.patch({
        phase: "done",
        session: RunSession.completed(this.graph.nodes.map((n) => n.id)),
        report: saved.view,
        reportText: saved.text ?? "",
        error: null,
      });
    } else {
      this.fail(saved.error ?? "That run could not be loaded.");
    }
  }

  // --- internals -----------------------------------------------------------------------------------------------
  private handle(event: RunEvent): void {
    switch (event.type) {
      case "start":
        this.patch({ backend: event.backend });
        break;
      case "node":
        if (this.graph.hasNode(event.id)) this.patch({ session: this.state.session.apply(event) });
        break;
      case "report":
        this.patch({ phase: "done", report: event.view, reportText: event.text, error: null });
        break;
      case "error":
        this.fail(event.message);
        break;
    }
  }

  private fail(message: string): void {
    this.patch({ phase: "error", error: message });
  }

  private patch(change: Partial<DashboardState>): void {
    this.state = { ...this.state, ...change };
    this.listeners.forEach((listener) => listener());
  }
}
