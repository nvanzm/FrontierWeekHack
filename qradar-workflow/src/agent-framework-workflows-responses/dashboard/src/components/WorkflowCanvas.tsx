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
import type { LayoutStorage } from "../domain/LayoutStorage";
import { type AgentNodeData, type PositionMap, WorkflowGraph } from "../domain/WorkflowGraph";
import { AgentNode } from "./AgentNode";

const NODE_TYPES = { [WorkflowGraph.NODE_TYPE]: AgentNode };

interface Props {
  graph: WorkflowGraph;
  session: RunSession;
  layout: LayoutStorage;
  /** The canvas shrinks once a result is shown. */
  compact: boolean;
}

function Canvas({ graph, session, layout, compact }: Props) {
  // The nodes live here (not derived on every render): React Flow stores what it measured and where the user dragged.
  const [nodes, setNodes] = useState(() => graph.toFlowNodes(session.nodes, layout.load()));
  const { fitView } = useReactFlow();

  const edges = useMemo(() => graph.toFlowEdges(session.nodes), [graph, session]);

  useEffect(() => {
    setNodes((current) => graph.withStates(current, session.nodes));
  }, [graph, session]);

  const onNodesChange = useCallback(
    (changes: NodeChangeset<Node<AgentNodeData>>) => setNodes((current) => changes.applyTo(current)),
    [],
  );

  const savePositions = useCallback(() => {
    layout.save(Object.fromEntries(nodes.map((n) => [n.id, n.position])) as PositionMap);
  }, [layout, nodes]);

  const refit = useCallback(() => void fitView({ padding: 0.12, duration: 400 }), [fitView]);

  // The container animates its height when the result appears; fit the graph again once that is done.
  useEffect(() => {
    const timer = window.setTimeout(refit, 750);
    return () => window.clearTimeout(timer);
  }, [compact, refit]);

  const resetLayout = () => {
    layout.reset();
    const defaults = graph.defaultPositions;
    setNodes((current) => current.map((n) => ({ ...n, position: defaults[n.id] ?? n.position })));
    window.setTimeout(refit, 50);
  };

  return (
    <div className="canvas">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        onNodesChange={onNodesChange}
        onNodeDragStop={savePositions}
        connectionMode={ConnectionMode.Loose}
        nodesDraggable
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
      <button type="button" className="ghost reset-layout" onClick={resetLayout} title="Put the nodes back in their default place">
        Reset layout
      </button>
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
