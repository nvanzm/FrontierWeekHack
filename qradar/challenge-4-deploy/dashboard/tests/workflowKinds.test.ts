import { describe, expect, it } from "vitest";

import { WorkflowGraph } from "../src/domain/WorkflowGraph";
import type { Usage } from "../src/domain/types";

describe("WorkflowGraph.kindsFor", () => {
  const usage = (keys: string[]) => ({ agents: keys.map((key) => ({ key })) }) as unknown as Usage;

  it("shows collection and margins as code when the run has no model calls for them", () => {
    expect(WorkflowGraph.kindsFor(usage(["trend"]))).toEqual({ market_research: "code", financial: "code" });
  });

  it("replays a run saved before the change with those steps as model agents", () => {
    expect(WorkflowGraph.kindsFor(usage(["research", "financial", "trend"]))).toEqual({
      market_research: "llm",
      financial: "llm",
    });
  });
});
