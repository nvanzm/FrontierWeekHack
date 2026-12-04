"""Well-formed answers of every agent: the shape contract the pipeline expects (see agent_output.py)."""

WELL_FORMED = {
    "research": {
        "queries_used": [{"dataset": "vacancies", "query": "AI Engineer", "page": 1, "n_new": 3}],
        "sources": ["mock"],
        "coverage_notes": "Vacatures: 3 opgehaald.",
    },
    "trend": {
        "interpretation": [
            {"text": "Sterkste stijging: AI Engineer (+55,5%).", "claim_refs": ["C-VAC-ai_engineer-growth"]}
        ],
        "uncertainty_notes": ["Synthetische data."],
        "classified": 4,
    },
    "financial": {"notes": ["Geen waarschuwingen uit estimate_margin."], "label": "indicatief"},
    "validation": {
        "pass": True,
        "issues": [{"code": "synthetische_data", "message": "Mock-data."}],
        "needs_more_research": [{"dataset": "vacancies", "role_id": "ai_engineer", "reason": "n te klein"}],
        "judgement": "Akkoord.",
    },
    "orchestrator": {
        "next_steps": [{"agent": "trend", "action": "rerun", "reason": "Fout in claims."}],
        "extra_research": [{"dataset": "vacancies", "role_id": "ai_engineer", "page": 2}],
    },
    "strategy": {
        "recommendations": [
            {
                "id": "R1",
                "action": "werf",
                "role_id": "ai_engineer",
                "to_role_id": None,
                "text": "Werf AI Engineers.",
                "claim_refs": ["C-VAC-ai_engineer-growth"],
                "source_ids": ["S-VAC-role.ai_engineer"],
            }
        ],
        "rationale": "Onderbouwd.",
        "sources": ["S-VAC-role.ai_engineer"],
        "confidence": "middel",
    },
}
