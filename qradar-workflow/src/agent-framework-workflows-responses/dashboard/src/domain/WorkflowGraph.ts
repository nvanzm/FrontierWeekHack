import type { Edge, Node } from "@xyflow/react";

import type { NodeState } from "./types";

export type HandleSide = "t" | "r" | "b" | "l";

export interface NodeSpec {
  id: string;
  title: string;
  subtitle: string;
  icon: string;
  x: number;
  y: number;
}

export interface EdgeSpec {
  source: string;
  target: string;
  sourceSide: HandleSide;
  targetSide: HandleSide;
  /** Conditional edges (the feedback loop and its exits) are drawn dashed. */
  conditional: boolean;
}

export interface AgentNodeData extends Record<string, unknown> {
  title: string;
  subtitle: string;
  icon: string;
  state: NodeState;
  runs: number;
}

export type PositionMap = Record<string, { x: number; y: number }>;

/**
 * The Q-Radar workflow as data: which nodes exist, where they start and how they are connected.
 * It mirrors build_workflow() in qradar_workflow.py and turns itself into React Flow nodes and edges.
 */
export class WorkflowGraph {
  static readonly NODE_TYPE = "agent";

  readonly nodes: readonly NodeSpec[];
  readonly edges: readonly EdgeSpec[];

  constructor(nodes: readonly NodeSpec[], edges: readonly EdgeSpec[]) {
    this.nodes = nodes;
    this.edges = edges;
  }

  static qradar(): WorkflowGraph {
    return new WorkflowGraph(
      [
        { id: "orchestrator_start", title: "Orchestrator", subtitle: "search queries", icon: "🧭", x: 0, y: 120 },
        { id: "market_research", title: "Market Research", subtitle: "vacancies & tenders", icon: "🔎", x: 210, y: 120 },
        { id: "trend_analysis", title: "Trend Analysis", subtitle: "demand & growth", icon: "📈", x: 440, y: 20 },
        { id: "financial", title: "Financial", subtitle: "margins (assumption)", icon: "💶", x: 440, y: 220 },
        { id: "validation", title: "Validation", subtitle: "layer 1 + layer 2", icon: "🛡️", x: 670, y: 120 },
        { id: "orchestrator_decide", title: "Orchestrator", subtitle: "more research?", icon: "🔁", x: 880, y: 250 },
        { id: "strategy", title: "Strategy", subtitle: "advice + post-check", icon: "🎯", x: 1060, y: 120 },
      ],
      [
        { source: "orchestrator_start", target: "market_research", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "market_research", target: "trend_analysis", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "market_research", target: "financial", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "trend_analysis", target: "validation", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "financial", target: "validation", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "validation", target: "strategy", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "validation", target: "orchestrator_decide", sourceSide: "b", targetSide: "l", conditional: true },
        { source: "orchestrator_decide", target: "strategy", sourceSide: "r", targetSide: "b", conditional: true },
        { source: "orchestrator_decide", target: "market_research", sourceSide: "b", targetSide: "b", conditional: true },
      ],
    );
  }

  get defaultPositions(): PositionMap {
    return Object.fromEntries(this.nodes.map((n) => [n.id, { x: n.x, y: n.y }]));
  }

  hasNode(id: string): boolean {
    return this.nodes.some((n) => n.id === id);
  }

  /** React Flow nodes; `positions` (e.g. a saved layout) overrides the defaults. */
  toFlowNodes(
    states: Readonly<Record<string, { state: NodeState; runs: number }>>,
    positions: PositionMap = {},
  ): Node<AgentNodeData>[] {
    return this.nodes.map((spec) => ({
      id: spec.id,
      type: WorkflowGraph.NODE_TYPE,
      position: positions[spec.id] ?? { x: spec.x, y: spec.y },
      data: {
        title: spec.title,
        subtitle: spec.subtitle,
        icon: spec.icon,
        state: states[spec.id]?.state ?? "idle",
        runs: states[spec.id]?.runs ?? 0,
      },
    }));
  }

  /** Copies the run state into existing nodes while keeping what React Flow measured and the user dragged. */
  withStates(
    nodes: Node<AgentNodeData>[],
    states: Readonly<Record<string, { state: NodeState; runs: number }>>,
  ): Node<AgentNodeData>[] {
    return nodes.map((node) => ({
      ...node,
      data: { ...node.data, state: states[node.id]?.state ?? "idle", runs: states[node.id]?.runs ?? 0 },
    }));
  }

  /** An edge is animated while the node it points to is running. */
  toFlowEdges(states: Readonly<Record<string, { state: NodeState; runs: number }>>): Edge[] {
    return this.edges.map((e) => ({
      id: `${e.source}->${e.target}`,
      source: e.source,
      target: e.target,
      sourceHandle: e.sourceSide,
      targetHandle: e.targetSide,
      className: [e.conditional ? "conditional" : "", states[e.target]?.state === "running" ? "active" : ""]
        .filter(Boolean)
        .join(" "),
    }));
  }
}
