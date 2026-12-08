import {
  ConnectionMode,
  type Node,
  type NodeChangeset,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
} from "@xyflow/react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { RunSession } from "../domain/RunSession";
import { type AgentNodeData, type StepKind, WorkflowGraph } from "../domain/WorkflowGraph";
import { AgentNode } from "./AgentNode";

const NODE_TYPES = { [WorkflowGraph.NODE_TYPE]: AgentNode };

interface Props {
  graph: WorkflowGraph;
  session: RunSession;
  /** Per node, how it really ran (a run saved before steps became code shows them as model agents). */
  kinds?: Readonly<Record<string, StepKind>>;
}

function Canvas({ graph, session, kinds }: Props) {
  // The nodes live here (not derived on every render): React Flow stores what it measured.
  const [nodes, setNodes] = useState(() => graph.toFlowNodes(session.nodes));
  const { fitView } = useReactFlow();

  const edges = useMemo(() => graph.toFlowEdges(session.nodes), [graph, session]);

  useEffect(() => {
    setNodes((current) => graph.withStates(current, session.nodes, kinds));
  }, [graph, session, kinds]);

  const onNodesChange = useCallback(
    (changes: NodeChangeset<Node<AgentNodeData>>) => setNodes((current) => changes.applyTo(current)),
    [],
  );

  const container = useRef<HTMLDivElement>(null);

  // Keep the whole graph visible and centred whenever the container changes size (window resize, the stage
  // shrinking while the page scrolls). No animation: it has to follow the scroll.
  useEffect(() => {
    const element = container.current;
    if (!element) return;
    const observer = new ResizeObserver(() => void fitView({ padding: 0.04, duration: 0 }));
    observer.observe(element);
    return () => observer.disconnect();
  }, [fitView]);

  return (
    <div className="canvas" ref={container}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        onNodesChange={onNodesChange}
        connectionMode={ConnectionMode.Loose}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        panOnDrag={false}
        zoomOnScroll={false}
        zoomOnPinch={false}
        zoomOnDoubleClick={false}
        preventScrolling={false}
        fitView
        fitViewOptions={{ padding: 0.04 }}
        minZoom={0.3}
        proOptions={{ hideAttribution: true }}
      />
    </div>
  );
}

export function WorkflowCanvas(props: Props) {
  return (
    <ReactFlowProvider>
      <Canvas {...props} />
    </ReactFlowProvider>
  );
}
