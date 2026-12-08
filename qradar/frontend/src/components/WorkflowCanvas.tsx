import {
  ConnectionMode,
  type Node,
  type NodeChangeset,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
} from "@xyflow/react";
import { useCallback, useEffect, useMemo, useState } from "react";

import type { RunSession } from "../domain/RunSession";
import { type AgentNodeData, WorkflowGraph } from "../domain/WorkflowGraph";
import { AgentNode } from "./AgentNode";

const NODE_TYPES = { [WorkflowGraph.NODE_TYPE]: AgentNode };

interface Props {
  graph: WorkflowGraph;
  session: RunSession;
  /** The canvas shrinks once a result is shown. */
  compact: boolean;
}

function Canvas({ graph, session, compact }: Props) {
  // The nodes live here (not derived on every render): React Flow stores what it measured.
  const [nodes, setNodes] = useState(() => graph.toFlowNodes(session.nodes));
  const { fitView } = useReactFlow();

  const edges = useMemo(() => graph.toFlowEdges(session.nodes), [graph, session]);

  useEffect(() => {
    setNodes((current) => graph.withStates(current, session.nodes));
  }, [graph, session]);

  const onNodesChange = useCallback(
    (changes: NodeChangeset<Node<AgentNodeData>>) => setNodes((current) => changes.applyTo(current)),
    [],
  );

  const refit = useCallback(() => void fitView({ padding: 0.12, duration: 400 }), [fitView]);

  // The container animates its height when the result appears; fit the graph again once that is done.
  useEffect(() => {
    const timer = window.setTimeout(refit, 750);
    return () => window.clearTimeout(timer);
  }, [compact, refit]);

  return (
    <div className="canvas">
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
        fitViewOptions={{ padding: 0.12 }}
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
