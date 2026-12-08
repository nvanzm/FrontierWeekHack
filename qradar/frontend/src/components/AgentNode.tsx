import { Handle, type Node, type NodeProps, Position } from "@xyflow/react";

import type { AgentNodeData } from "../domain/WorkflowGraph";

const SIDES = [
  { id: "t", position: Position.Top },
  { id: "r", position: Position.Right },
  { id: "b", position: Position.Bottom },
  { id: "l", position: Position.Left },
] as const;

/** One workflow step. All four sides have a handle so connection lines can leave and enter from any side. */
export function AgentNode({ data }: NodeProps<Node<AgentNodeData>>) {
  return (
    <div className={`agent-node ${data.kind} ${data.state}${data.runs > 1 ? " multi" : ""}`}>
      {SIDES.map((side) => (
        <Handle key={side.id} id={side.id} type="source" position={side.position} isConnectable={false} />
      ))}
      <span className="agent-icon" aria-hidden>
        {data.icon}
      </span>
      <div className="agent-text">
        <div className="agent-title">{data.title}</div>
        <div className="agent-sub">{data.subtitle}</div>
      </div>
      {data.state === "done" && (
        <span className="agent-ok" aria-label="done">
          ✓
        </span>
      )}
      {data.runs > 1 && <span className="agent-badge">×{data.runs}</span>}
    </div>
  );
}
