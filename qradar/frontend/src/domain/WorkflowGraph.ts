import { type Edge, MarkerType, type Node } from "@xyflow/react";

import type { NodeState, Usage } from "./types";

/** "llm" asks a model something; "code" runs as deterministic Python (mirrors Step.KIND in qradar_workflow.py). */
export type StepKind = "llm" | "code";

export type HandleSide = "t" | "r" | "b" | "l";

export interface NodeSpec {
  id: string;
  title: string;
  subtitle: string;
  icon: string;
  kind: StepKind;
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
  /** Short caption on the line, for the edges that need one to be understood. */
  label?: string;
}

export interface AgentNodeData extends Record<string, unknown> {
  title: string;
  subtitle: string;
  icon: string;
  kind: StepKind;
  state: NodeState;
  runs: number;
}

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
        { id: "orchestrator_start", title: "Orchestrator", subtitle: "search queries", icon: "🧭", kind: "code", x: 0, y: 100 },
        { id: "market_research", title: "Market Research", subtitle: "vacancies & tenders", icon: "🔎", kind: "code", x: 205, y: 100 },
        { id: "trend_analysis", title: "Trend Analysis", subtitle: "demand & growth", icon: "📈", kind: "llm", x: 410, y: 100 },
        { id: "financial", title: "Financial", subtitle: "margins (assumption)", icon: "💶", kind: "code", x: 615, y: 100 },
        { id: "validation", title: "Validation", subtitle: "layer 1 + layer 2", icon: "🛡️", kind: "llm", x: 820, y: 100 },
        { id: "orchestrator_decide", title: "Orchestrator", subtitle: "more research?", icon: "🔁", kind: "llm", x: 820, y: 230 },
        { id: "strategy", title: "Strategy", subtitle: "advice + post-check", icon: "🎯", kind: "llm", x: 1025, y: 100 },
      ],
      [
        { source: "orchestrator_start", target: "market_research", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "market_research", target: "trend_analysis", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "trend_analysis", target: "financial", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "financial", target: "validation", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "validation", target: "strategy", sourceSide: "r", targetSide: "l", conditional: false },
        { source: "validation", target: "orchestrator_decide", sourceSide: "b", targetSide: "t", conditional: true, label: "not reliable" },
        { source: "orchestrator_decide", target: "strategy", sourceSide: "r", targetSide: "b", conditional: true, label: "enough" },
        { source: "orchestrator_decide", target: "market_research", sourceSide: "l", targetSide: "b", conditional: true, label: "more research" },
      ],
    );
  }

  /** Report keys of the steps that run as code today; a run saved before that change has them as model agents. */
  private static readonly CODE_STEP_KEYS: Readonly<Record<string, string>> = {
    market_research: "research",
    financial: "financial",
  };

  /** The kind each of those nodes had in the given run, so an old run replays the way it actually ran. */
  static kindsFor(usage: Usage): Record<string, StepKind> {
    const llmKeys = new Set(usage.agents.map((a) => a.key));
    return Object.fromEntries(
      Object.entries(WorkflowGraph.CODE_STEP_KEYS).map(([node, key]) => [node, llmKeys.has(key) ? "llm" : "code"]),
    ) as Record<string, StepKind>;
  }

  hasNode(id: string): boolean {
    return this.nodes.some((n) => n.id === id);
  }

  /** React Flow nodes at their default positions. */
  toFlowNodes(
    states: Readonly<Record<string, { state: NodeState; runs: number }>>,
  ): Node<AgentNodeData>[] {
    return this.nodes.map((spec) => ({
      id: spec.id,
      type: WorkflowGraph.NODE_TYPE,
      position: { x: spec.x, y: spec.y },
      data: {
        title: spec.title,
        subtitle: spec.subtitle,
        icon: spec.icon,
        kind: spec.kind,
        state: states[spec.id]?.state ?? "idle",
        runs: states[spec.id]?.runs ?? 0,
      },
    }));
  }

  /** Copies the run state into existing nodes while keeping what React Flow measured. */
  withStates(
    nodes: Node<AgentNodeData>[],
    states: Readonly<Record<string, { state: NodeState; runs: number }>>,
    kinds: Readonly<Record<string, StepKind>> = {},
  ): Node<AgentNodeData>[] {
    const defaults = new Map(this.nodes.map((n) => [n.id, n.kind]));
    return nodes.map((node) => ({
      ...node,
      data: {
        ...node.data,
        kind: kinds[node.id] ?? defaults.get(node.id) ?? node.data.kind,
        state: states[node.id]?.state ?? "idle",
        runs: states[node.id]?.runs ?? 0,
      },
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
      // Rounded right-angle lines read as a clean loop; the straight chain stays plain.
      type: e.conditional ? "smoothstep" : "default",
      label: e.label,
      markerEnd: { type: MarkerType.ArrowClosed, width: 16, height: 16, color: "#4a4a4a" },
      className: [e.conditional ? "conditional" : "", states[e.target]?.state === "running" ? "active" : ""]
        .filter(Boolean)
        .join(" "),
    }));
  }
}
