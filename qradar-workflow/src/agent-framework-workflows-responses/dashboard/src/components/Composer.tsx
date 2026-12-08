import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";

import type { DashboardStore } from "../store/DashboardStore";

const SUGGESTIONS = [
  "Which roles should we hire next year?",
  "Where should we invest in training?",
  "Can we upskill Data Scientists towards AI Engineer?",
  "Start market research --inject-error",
];

interface Props {
  store: DashboardStore;
  running: boolean;
  /** A question to start with, e.g. from ?q= in the URL. */
  initialValue?: string;
}

/** The question box. Like ChatGPT and Claude, the send button is disabled while a run is busy or the box is empty. */
export function Composer({ store, running, initialValue = "" }: Props) {
  const [value, setValue] = useState(initialValue);
  const box = useRef<HTMLTextAreaElement>(null);
  const canSend = !running && value.trim().length > 0;

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(140, el.scrollHeight)}px`;
  }, [value]);

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (!canSend) return;
    void store.start(value);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <div className="dock">
      <form className="composer" onSubmit={submit}>
        <textarea
          ref={box}
          rows={1}
          value={value}
          placeholder="Ask a question, for example: Which roles should we hire next year?"
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={onKeyDown}
          aria-label="Your question"
        />
        <button type="submit" className={`send${running ? " busy" : ""}`} disabled={!canSend} aria-label={running ? "Running" : "Send"}>
          {running ? <span className="spinner" aria-hidden /> : "↑"}
        </button>
      </form>
      <div className="chips">
        {SUGGESTIONS.map((text) => (
          <button
            key={text}
            type="button"
            disabled={running}
            onClick={() => {
              setValue(text);
              void store.start(text);
            }}
          >
            {text}
          </button>
        ))}
      </div>
      <div className="foot">Copyright © 2026 Q-Radar. All rights reserved.</div>
    </div>
  );
}
