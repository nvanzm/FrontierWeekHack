export interface ActionStyle {
  key: string;
  icon: string;
  title: string;
  /** Chip colour used in the verdict row. */
  tone: "green" | "amber";
}

/** How domain values are shown: icons, labels and colours in one place. */
export class Presentation {
  static readonly ACTIONS: readonly ActionStyle[] = [
    { key: "hire", icon: "🟢", title: "HIRE", tone: "green" },
    { key: "upskill", icon: "🔵", title: "UPSKILL", tone: "green" },
    { key: "monitor", icon: "🟡", title: "MONITOR", tone: "amber" },
  ];

  static isKnownAction(action: string): boolean {
    return Presentation.ACTIONS.some((a) => a.key === action);
  }

  static confidence(level: string): { tone: "red" | "amber" | "green" | "gray"; label: string } {
    const tones = { low: "red", medium: "amber", high: "green" } as const;
    return { tone: tones[level as keyof typeof tones] ?? "gray", label: `Confidence: ${level}` };
  }

  static uncertaintyColor(level: string): string {
    return { low: "var(--green)", medium: "var(--amber)", high: "var(--red)" }[level] ?? "#777";
  }
}
