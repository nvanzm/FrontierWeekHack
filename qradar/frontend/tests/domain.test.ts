import { describe, expect, it } from "vitest";

import { RunSession } from "../src/domain/RunSession";
import { WorkflowGraph } from "../src/domain/WorkflowGraph";
import { Formatter } from "../src/format/Formatter";

describe("WorkflowGraph", () => {
  const graph = WorkflowGraph.qradar();

  it("has the seven Q-Radar steps in one chain and only edges between known nodes", () => {
    expect(graph.nodes).toHaveLength(7);
    for (const edge of graph.edges) {
      expect(graph.hasNode(edge.source)).toBe(true);
      expect(graph.hasNode(edge.target)).toBe(true);
    }
  });

  it("has no parallel branch: every step has at most one unconditional way forward", () => {
    for (const node of graph.nodes) {
      const forward = graph.edges.filter((e) => e.source === node.id && !e.conditional);
      expect(forward.length).toBeLessThanOrEqual(1);
    }
  });

  it("marks the three deterministic steps as code and the rest as LLM", () => {
    const code = graph.nodes.filter((n) => n.kind === "code").map((n) => n.id);
    expect(code).toEqual(["orchestrator_start", "market_research", "financial"]);
  });

  it("draws the feedback loop and its exits as conditional edges", () => {
    const conditional = graph.edges.filter((e) => e.conditional).map((e) => `${e.source}->${e.target}`);
    expect(conditional.sort()).toEqual([
      "orchestrator_decide->market_research",
      "orchestrator_decide->strategy",
      "validation->orchestrator_decide",
    ]);
  });

  it("copies run states into existing nodes without losing their measured data", () => {
    const moved = graph.toFlowNodes({});
    const next = graph.withStates(moved, { strategy: { state: "running", runs: 2 } });
    const strategy = next.find((n) => n.id === "strategy")!;
    expect(strategy.position).toEqual({ x: 1025, y: 100 });
    expect(strategy.data).toMatchObject({ state: "running", runs: 2 });
    expect(next.find((n) => n.id === "financial")!.data.state).toBe("idle");
  });

  it("animates the edges that point to a running node", () => {
    const session = RunSession.EMPTY.apply({ type: "node", id: "validation", state: "running", runs: 1 });
    const active = graph.toFlowEdges(session.nodes).filter((e) => e.className?.includes("active"));
    expect(active.map((e) => e.target)).toEqual(["validation"]);
  });
});

describe("RunSession", () => {
  it("tracks running nodes and how often each ran", () => {
    let session = RunSession.EMPTY;
    session = session.apply({ type: "node", id: "market_research", state: "running", runs: 1 });
    expect(session.isBusy()).toBe(true);
    session = session.apply({ type: "node", id: "market_research", state: "done", runs: 1 });
    session = session.apply({ type: "node", id: "market_research", state: "running", runs: 2 });
    expect(session.runningNodes).toEqual(["market_research"]);
    expect(session.nodes.market_research).toEqual({ state: "running", runs: 2 });
  });

  it("is immutable: applying an event returns a new session", () => {
    const next = RunSession.EMPTY.apply({ type: "node", id: "financial", state: "running", runs: 1 });
    expect(next).not.toBe(RunSession.EMPTY);
    expect(RunSession.EMPTY.isBusy()).toBe(false);
  });

  it("ignores events that are not about nodes", () => {
    expect(RunSession.EMPTY.apply({ type: "error", message: "x" })).toBe(RunSession.EMPTY);
  });

  it("marks every node done for a saved run", () => {
    const session = RunSession.completed(["a", "b"]);
    expect(session.nodes.a.state).toBe("done");
    expect(session.isBusy()).toBe(false);
  });
});

describe("Formatter", () => {
  it("formats numbers the English way", () => {
    expect(Formatter.number(1234.5, 1)).toBe("1,234.5");
    expect(Formatter.number(null)).toBe("n/a");
    expect(Formatter.euro(0.321)).toBe("€ 0.32");
    expect(Formatter.euro(0.004)).toBe("€ <0.01");
    expect(Formatter.euro(0)).toBe("€ 0.00");
  });
});
