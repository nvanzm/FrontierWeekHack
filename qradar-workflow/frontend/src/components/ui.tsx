import type { ReactNode } from "react";

export type Tone = "red" | "amber" | "green" | "gray";

export function Chip({ tone = "gray", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`chip ${tone}`}>{children}</span>;
}

export function Card({ title, hint, children }: { title: ReactNode; hint?: ReactNode; children: ReactNode }) {
  return (
    <section className="card">
      <h2>{title}</h2>
      {hint && <p className="hint">{hint}</p>}
      {children}
    </section>
  );
}

/** A horizontal bar; `parts` are stacked left to right as percentages of the full width. */
export function Bar({ parts, width = 100 }: { parts: { percent: number; className?: string }[]; width?: number }) {
  return (
    <div className="bar" style={{ width: `${width}%` }}>
      {parts.map((part, i) => (
        <i key={i} className={part.className} style={{ width: `${part.percent}%` }} />
      ))}
    </div>
  );
}
