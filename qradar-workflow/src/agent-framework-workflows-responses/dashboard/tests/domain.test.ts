import { describe, expect, it } from "vitest";

import { LayoutStorage } from "../src/domain/LayoutStorage";
import { RunSession } from "../src/domain/RunSession";
import { WorkflowGraph } from "../src/domain/WorkflowGraph";
import { Formatter } from "../src/format/Formatter";

describe("WorkflowGraph", () => {
  const graph = WorkflowGraph.qradar();

  it("has the seven Q-Radar steps and only edges between known nodes", () => {
    expect(graph.nodes).toHaveLength(7);
    for (const edge of graph.edges) {
      expect(graph.hasNode(edge.source)).toBe(true);
      expect(graph.hasNode(edge.target)).toBe(true);
    }
  });

  it("draws the feedback loop and its exits as conditional edges", () => {
    const conditional = graph.edges.filter((e) => e.conditional).map((e) => `${e.source}->${e.target}`);
    expect(conditional.sort()).toEqual([
      "orchestrator_decide->market_research",
      "orchestrator_decide->strategy",
      "validation->orchestrator_decide",
    ]);
  });

  it("uses a saved position over the default one", () => {
    const nodes = graph.toFlowNodes({}, { strategy: { x: 5, y: 6 } });
    expect(nodes.find((n) => n.id === "strategy")?.position).toEqual({ x: 5, y: 6 });
    expect(nodes.find((n) => n.id === "validation")?.position).toEqual({ x: 670, y: 120 });
  });

  it("copies run states into existing nodes without losing their position", () => {
    const moved = graph.toFlowNodes({}, { strategy: { x: 9, y: 9 } });
    const next = graph.withStates(moved, { strategy: { state: "running", runs: 2 } });
    const strategy = next.find((n) => n.id === "strategy")!;
    expect(strategy.position).toEqual({ x: 9, y: 9 });
    expect(strategy.data).toMatchObject({ state: "running", runs: 2 });
    expect(next.find((n) => n.id === "financial")!.data.state).toBe("idle");
  });

  it("animates the edges that point to a running node", () => {
    const session = RunSession.EMPTY.apply({ type: "node", id: "validation", state: "running", runs: 1 });
    const active = graph.toFlowEdges(session.nodes).filter((e) => e.className?.includes("active"));
    expect(active.map((e) => e.target)).toEqual(["validation", "validation"]);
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

describe("LayoutStorage", () => {
  function fakeStorage() {
    const data = new Map<string, string>();
    return {
      getItem: (k: string) => data.get(k) ?? null,
      setItem: (k: string, v: string) => void data.set(k, v),
      removeItem: (k: string) => void data.delete(k),
    };
  }

  it("saves, loads and resets positions", () => {
    const layout = new LayoutStorage("k", fakeStorage());
    expect(layout.load()).toEqual({});
    layout.save({ a: { x: 1, y: 2 } });
    expect(layout.load()).toEqual({ a: { x: 1, y: 2 } });
    layout.reset();
    expect(layout.load()).toEqual({});
  });

  it("survives broken stored data and a missing storage", () => {
    const broken = fakeStorage();
    broken.setItem("k", "{not json");
    expect(new LayoutStorage("k", broken).load()).toEqual({});
    expect(new LayoutStorage("k", null).load()).toEqual({});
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
