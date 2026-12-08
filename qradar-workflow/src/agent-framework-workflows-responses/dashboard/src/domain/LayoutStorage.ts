import type { PositionMap } from "./WorkflowGraph";

/** Remembers where the user dragged the workflow nodes (per browser). */
export class LayoutStorage {
  constructor(
    private readonly key: string = "qradar.workflow.layout.v1",
    private readonly storage: Pick<Storage, "getItem" | "setItem" | "removeItem"> | null = LayoutStorage.defaultStorage(),
  ) {}

  private static defaultStorage(): Storage | null {
    try {
      return typeof localStorage === "undefined" ? null : localStorage;
    } catch {
      return null; // storage can be blocked (private mode)
    }
  }

  load(): PositionMap {
    try {
      const raw = this.storage?.getItem(this.key);
      return raw ? (JSON.parse(raw) as PositionMap) : {};
    } catch {
      return {};
    }
  }

  save(positions: PositionMap): void {
    try {
      this.storage?.setItem(this.key, JSON.stringify(positions));
    } catch {
      /* ignore: the layout is a convenience, not data */
    }
  }

  reset(): void {
    try {
      this.storage?.removeItem(this.key);
    } catch {
      /* ignore */
    }
  }
}
