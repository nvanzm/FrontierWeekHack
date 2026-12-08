import type { RunEvent, SavedRun, ServerInfo } from "../domain/types";

/** Talks to the Python server (qradar_dashboard.py). The only place that knows the URLs. */
export class DashboardApi {
  constructor(private readonly baseUrl: string = "") {}

  async info(): Promise<ServerInfo> {
    const res = await fetch(`${this.baseUrl}/api/info`);
    if (!res.ok) throw new Error(`Server answered ${res.status}`);
    return (await res.json()) as ServerInfo;
  }

  async savedRun(runId: string): Promise<SavedRun> {
    const res = await fetch(`${this.baseUrl}/api/saved?run=${encodeURIComponent(runId)}`);
    return (await res.json()) as SavedRun;
  }

  /** Starts a run and calls `onEvent` for every server-sent event until the stream ends. */
  async streamRun(message: string, onEvent: (event: RunEvent) => void, signal?: AbortSignal): Promise<void> {
    const res = await fetch(`${this.baseUrl}/api/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
      signal,
    });
    if (!res.ok || !res.body) throw new Error(`Server answered ${res.status}`);

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let end: number;
      while ((end = buffer.indexOf("\n\n")) >= 0) {
        const block = buffer.slice(0, end).trim();
        buffer = buffer.slice(end + 2);
        const event = DashboardApi.parseEvent(block);
        if (event) onEvent(event);
      }
    }
  }

  static parseEvent(block: string): RunEvent | null {
    if (!block.startsWith("data:")) return null;
    try {
      return JSON.parse(block.slice(5)) as RunEvent;
    } catch {
      return null;
    }
  }
}
