import { describe, expect, it } from "vitest";

import type { DashboardApi } from "../src/api/DashboardApi";
import type { ReportView, RunEvent } from "../src/domain/types";
import { WorkflowGraph } from "../src/domain/WorkflowGraph";
import { DashboardStore } from "../src/store/DashboardStore";

const REPORT = { run_id: "r1" } as unknown as ReportView;

/** A stand-in for the server: replays the given events (optionally pausing before the last one). */
class FakeApi {
  constructor(
    private readonly events: RunEvent[],
    private readonly gate?: Promise<void>,
  ) {}
  async info() {
    return { backend: "offline", price_in: 2, price_out: 8 };
  }
  async savedRun() {
    return { view: REPORT, text: "saved" };
  }
  async streamRun(_message: string, onEvent: (e: RunEvent) => void) {
    for (const [i, event] of this.events.entries()) {
      if (this.gate && i === this.events.length - 1) await this.gate;
      onEvent(event);
    }
  }
}

const make = (api: FakeApi) => new DashboardStore(api as unknown as DashboardApi, WorkflowGraph.qradar());

describe("DashboardStore", () => {
  it("does not allow sending an empty question", () => {
    const store = make(new FakeApi([]));
    expect(store.canSubmit("")).toBe(false);
    expect(store.canSubmit("   ")).toBe(false);
    expect(store.canSubmit("Which roles?")).toBe(true);
  });

  it("blocks a second send while a run is busy and allows it again afterwards", async () => {
    let release!: () => void;
    const gate = new Promise<void>((resolve) => (release = resolve));
    const store = make(
      new FakeApi(
        [
          { type: "node", id: "market_research", state: "running", runs: 1 },
          { type: "report", view: REPORT, text: "report" },
        ],
        gate,
      ),
    );

    const running = store.start("Which roles?");
    expect(store.getSnapshot().phase).toBe("running");
    expect(store.canSubmit("Another question")).toBe(false); // the send button is disabled now
    await store.start("Another question"); // ignored, must not start a second run
    expect(store.getSnapshot().session.runningNodes).toEqual(["market_research"]);

    release();
    await running;
    expect(store.getSnapshot().phase).toBe("done");
    expect(store.getSnapshot().report).toBe(REPORT);
    expect(store.canSubmit("Another question")).toBe(true);
  });

  it("turns a server error into the error phase", async () => {
    const store = make(new FakeApi([{ type: "error", message: "Not signed in" }]));
    await store.start("Which roles?");
    expect(store.getSnapshot()).toMatchObject({ phase: "error", error: "Not signed in" });
  });

  it("reports a stream that ends without a result", async () => {
    const store = make(new FakeApi([{ type: "node", id: "financial", state: "running", runs: 1 }]));
    await store.start("Which roles?");
    expect(store.getSnapshot().phase).toBe("error");
  });

  it("notifies subscribers and shows a saved run as completed", async () => {
    const store = make(new FakeApi([]));
    let calls = 0;
    const unsubscribe = store.subscribe(() => calls++);
    await store.showSavedRun("r1");
    expect(calls).toBeGreaterThan(0);
    expect(store.getSnapshot()).toMatchObject({ phase: "done", reportText: "saved" });
    unsubscribe();
  });
});
