"""Rule-based classification. The Trend Analysis Agent only handles what the rules cannot."""

from __future__ import annotations

from .hygiene import detect_seniority
from .taxonomy import Taxonomy


def classify_record(rec: dict, tax: Taxonomy, max_skills: int = 10) -> dict:
    title = rec.get("title") or ""
    skills = tax.find_skills(title + " \n " + (rec.get("description") or ""))
    role = tax.role_from_title(title)
    method = "title" if role else None
    if role is None:
        scores = sorted(
            ((len(set(skills) & set(r["signature_skills"])), rid) for rid, r in tax.roles.items()), reverse=True
        )
        if scores[0][0] >= 2 and scores[0][0] > scores[1][0]:
            role, method = scores[0][1], "skills"
    listing = len(skills) > max_skills
    return {
        "role": role,
        "skills": skills,
        "skills_counted": [] if listing else skills,
        "skill_listing": listing,
        "seniority": detect_seniority(title),
        "method": method or "none",
    }
