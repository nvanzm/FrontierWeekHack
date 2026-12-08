/** Explains the two kinds of workflow node: where a model is asked something and where plain code runs. */
export function KindLegend() {
  return (
    <div className="kind-legend">
      <span>
        <i className="llm" />
        LLM agent
      </span>
      <span>
        <i className="code" />
        deterministic code
      </span>
    </div>
  );
}
