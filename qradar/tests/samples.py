"""Well-formed answers of every agent: the shape contract the pipeline expects (see agent_output.py)."""

WELL_FORMED = {
    "research": {
        "queries_used": [{"dataset": "vacancies", "query": "AI Engineer", "page": 1, "n_new": 3}],
        "sources": ["mock"],
        "coverage_notes": "Vacancies: 3 fetched.",
    },
    "trend": {
        "interpretation": [
            {"text": "Strongest rise: AI Engineer (+55.5%).", "claim_refs": ["C-VAC-ai_engineer-growth"]}
        ],
        "uncertainty_notes": ["Synthetic data."],
        "classified": 4,
    },
    "financial": {"notes": ["No warnings from estimate_margin."], "label": "indicative"},
    "validation": {
        "pass": True,
        "issues": [{"code": "synthetic_data", "message": "Mock data."}],
        "needs_more_research": [{"dataset": "vacancies", "role_id": "ai_engineer", "reason": "n too small"}],
        "judgement": "Passed.",
    },
    "orchestrator": {
        "next_steps": [{"agent": "trend", "action": "rerun", "reason": "Error in claims."}],
        "extra_research": [{"dataset": "vacancies", "role_id": "ai_engineer", "page": 2}],
    },
    "strategy": {
        "recommendations": [
            {
                "id": "R1",
                "action": "hire",
                "role_id": "ai_engineer",
                "to_role_id": None,
                "text": "Hire AI Engineers.",
                "claim_refs": ["C-VAC-ai_engineer-growth"],
                "source_ids": ["S-VAC-role.ai_engineer"],
            }
        ],
        "rationale": "Substantiated.",
        "sources": ["S-VAC-role.ai_engineer"],
        "confidence": "medium",
    },
}
