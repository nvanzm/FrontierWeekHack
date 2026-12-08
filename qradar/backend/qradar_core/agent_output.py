"""
The output contract of each Q-Radar agent.

An agent answers in JSON, and valid JSON can still have the wrong shape. OutputNormalizer.normalize() coerces an agent's
parsed answer to exactly the shape its consumers (the pipeline, the report, the post-check) expect, using the
helpers in qradar_core.shapes. It is the ONLY place that knows these shapes: AgentRunner.run applies it to every
Foundry answer, and the pipeline applies it again to whatever a runner returns (it is idempotent), so bad output
from any runner is rejected visibly instead of crashing a run.
"""

from qradar_core.shapes import (
    as_bool,
    as_int,
    as_text,
    dict_list,
    id_list,
    ident,
    opt_id,
    ref_list,
    text_list,
)

NO_ADVICE_TEXT = "No advice: insufficient validated data."


class OutputNormalizer:
    """Coerces each agent's parsed JSON to the shape its consumers expect (see the module docstring)."""

    CONFIDENCE_LEVELS = ("low", "medium", "high")

    def __init__(self):
        self._by_agent = {
            "research": self._research,
            "trend": self._trend,
            "financial": self._financial,
            "validation": self._validation,
            "orchestrator": self._orchestrator,
            "strategy": self._strategy,
        }

    def normalize(self, key: str, data) -> dict:
        """
        Coerce an agent's parsed JSON to the shape its consumers expect (strings instead of objects, null instead of
        text, "false" as a string, IDs that are not strings, missing keys). Keys outside the shape are kept.
        Raises ValueError when the output is unusable (not a JSON object), so AgentRunner.run falls back to the
        deterministic agent. Agents without a known shape (the evaluation's baseline and judge) pass through unchanged.
        """
        if not isinstance(data, dict):
            raise ValueError(
                "invalid JSON from the model"
                if data is None
                else f"the model's JSON is not an object but {type(data).__name__}"
            )
        normalizer = self._by_agent.get(key)
        return normalizer(data) if normalizer else data

    @staticmethod
    def statements(value) -> list[dict]:
        """Trend interpretation: only objects, with the text as a string and claim_refs as a list of strings."""
        return [
            {**st, "text": as_text(st.get("text")), "claim_refs": ref_list(st.get("claim_refs"))}
            for st in dict_list(value)
        ]

    @staticmethod
    def _research(d: dict) -> dict:
        return {
            **d,
            "queries_used": dict_list(d.get("queries_used")),
            "sources": id_list(d.get("sources")),
            "coverage_notes": as_text(d.get("coverage_notes")),
        }

    def _trend(self, d: dict) -> dict:
        out = {
            **d,
            "interpretation": self.statements(d.get("interpretation")),
            "uncertainty_notes": text_list(d.get("uncertainty_notes")),
            "classified": as_int(d.get("classified")),
        }
        # MODE B (inline classification, read by the evaluation): only when the model returned these keys
        if "role" in d:
            out["role"] = opt_id(d["role"])
        if "skills" in d:
            out["skills"] = id_list(d["skills"])
        if "seniority" in d:
            out["seniority"] = opt_id(d["seniority"])
        return out

    @staticmethod
    def _financial(d: dict) -> dict:
        return {**d, "notes": text_list(d.get("notes")), "label": as_text(d.get("label")) or "indicative"}

    @staticmethod
    def _validation(d: dict) -> dict:
        return {
            **d,
            "pass": as_bool(d.get("pass", False)),
            "issues": [
                {**i, "code": as_text(i.get("code")), "message": as_text(i.get("message"))}
                for i in dict_list(d.get("issues"))
            ],
            "needs_more_research": [
                {**n, "dataset": ident(n.get("dataset")), "role_id": ident(n.get("role_id"))}
                for n in dict_list(d.get("needs_more_research"))
            ],
            "judgement": as_text(d.get("judgement")),
        }

    @staticmethod
    def _orchestrator(d: dict) -> dict:
        return {
            **d,
            "next_steps": [
                {
                    **s,
                    "agent": ident(s.get("agent")),
                    "action": ident(s.get("action")),
                    "reason": as_text(s.get("reason")),
                }
                for s in dict_list(d.get("next_steps"))
            ],
            "extra_research": [
                {
                    **e,
                    "dataset": ident(e.get("dataset")),
                    "role_id": ident(e.get("role_id")),
                    "page": as_int(e.get("page"), 1),
                }
                for e in dict_list(d.get("extra_research"))
            ],
        }

    @classmethod
    def _strategy(cls, d: dict) -> dict:
        recs = []
        for i, raw in enumerate(dict_list(d.get("recommendations")), start=1):
            # Whitelist: keys the model adds (that no check looks at) never reach the report or the UI.
            rec = {"action": as_text(raw.get("action"))}  # key order = the order the offline strategy writes
            for key in ("role_id", "to_role_id"):
                rec[key] = None if raw.get(key) is None else as_text(raw[key])  # a wrong role stays visible
            rec["text"] = as_text(raw.get("text"))
            if rec["action"] == "no_advice" and not rec["text"].strip():
                rec["text"] = NO_ADVICE_TEXT
            rec["claim_refs"] = ref_list(raw.get("claim_refs"))
            rec["id"] = f"R{i}"  # unique ids, whatever the model returned
            rec["source_ids"] = ref_list(raw.get("source_ids"))
            recs.append(rec)
        confidence = as_text(d.get("confidence")).strip().lower()
        return {
            **d,
            "recommendations": recs,
            "rationale": as_text(d.get("rationale")),
            "sources": id_list(d.get("sources")),
            "confidence": confidence if confidence in cls.CONFIDENCE_LEVELS else "low",
        }


_NORMALIZER = OutputNormalizer()
normalize_output = _NORMALIZER.normalize
normalize_statements = OutputNormalizer.statements
