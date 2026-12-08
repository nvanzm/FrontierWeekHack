import type { NodeState, RunEvent } from "./types";

export interface NodeStatus {
  state: NodeState;
  runs: number;
}

/**
 * The live state of one workflow run: which node is running or done, and how often each one ran (the feedback
 * loop makes some nodes run several times). Instances are immutable: every change returns a new session, so
 * React can detect it by reference.
 */
export class RunSession {
  static readonly EMPTY = new RunSession({}, new Set());

  readonly nodes: Readonly<Record<string, NodeStatus>>;
  private readonly running: ReadonlySet<string>;

  private constructor(nodes: Readonly<Record<string, NodeStatus>>, running: ReadonlySet<string>) {
    this.nodes = nodes;
    this.running = running;
  }

  get runningNodes(): string[] {
    return [...this.running];
  }

  isBusy(): boolean {
    return this.running.size > 0;
  }

  apply(event: RunEvent): RunSession {
    if (event.type !== "node") return this;
    const running = new Set(this.running);
    if (event.state === "running") running.add(event.id);
    else running.delete(event.id);
    return new RunSession({ ...this.nodes, [event.id]: { state: event.state, runs: event.runs } }, running);
  }

  /** A finished run, e.g. a saved report: every known node counts as done once. */
  static completed(nodeIds: readonly string[]): RunSession {
    return new RunSession(Object.fromEntries(nodeIds.map((id) => [id, { state: "done" as const, runs: 1 }])), new Set());
  }
}
