"""The fixed role/skill taxonomy. The LLM may only choose IDs from it; code rejects everything else."""

from __future__ import annotations

import re
from collections import defaultdict

from .config import load_json


def keyword_regex(text: str) -> re.Pattern:
    """Case-insensitive keyword regex that respects word boundaries (also for '.net', 'c#', 'ci/cd')."""
    return re.compile(r"(?<![a-z0-9])" + re.escape(text.lower()) + r"(?![a-z0-9])")


class Taxonomy:
    """Fixed role/skill taxonomy. The LLM may only choose from these IDs."""

    def __init__(self, data: dict):
        self.version = data.get("version")
        self.roles = {r["id"]: r for r in data["roles"]}
        self.skills = {s["id"]: s for s in data["skills"]}
        ranked = []
        for order, role in enumerate(data["roles"]):
            for kw in role["title_keywords"]:
                ranked.append((-len(kw), order, role["id"], keyword_regex(kw)))
        ranked.sort(key=lambda x: (x[0], x[1]))
        self._title_kws = [(rid, rx) for _, _, rid, rx in ranked]  # longest keyword wins
        self._title_by_role = defaultdict(list)
        for rid, rx in self._title_kws:
            self._title_by_role[rid].append(rx)
        self._search_terms = {r["id"]: [keyword_regex(t) for t in r.get("search_terms", [])] for r in data["roles"]}
        self._skill_rx = {s["id"]: [keyword_regex(syn) for syn in s["synonyms"]] for s in data["skills"]}
        self._query_map = {}
        for role in data["roles"]:
            for key in [role["id"], role["label"], *role["title_keywords"]]:
                self._query_map[key.lower().strip()] = role["id"]

    def label(self, role_id: str | None) -> str:
        return self.roles[role_id]["label"] if role_id in self.roles else str(role_id)

    def skill_label(self, skill_id: str) -> str:
        return self.skills[skill_id]["label"] if skill_id in self.skills else str(skill_id)

    def role_from_title(self, title: str) -> str | None:
        t = (title or "").lower()
        for rid, rx in self._title_kws:
            if rx.search(t):
                return rid
        return None

    def role_for_query(self, query: str) -> str | None:
        q = (query or "").lower().strip()
        return self._query_map.get(q) or self.role_from_title(q)

    def title_match_rank(self, title: str, role_id: str) -> int:
        """2 = exact role keyword in title, 1 = broader search term in title, 0 = no match."""
        t = (title or "").lower()
        if any(rx.search(t) for rx in self._title_by_role[role_id]):
            return 2
        if any(rx.search(t) for rx in self._search_terms[role_id]):
            return 1
        return 0

    def find_skills(self, text: str) -> list[str]:
        t = (text or "").lower()
        return [sid for sid, rxs in self._skill_rx.items() if any(rx.search(t) for rx in rxs)]

    def prompt_listing(self) -> str:
        roles = ", ".join(f"{r['id']} ({r['label']})" for r in self.roles.values())
        skills = ", ".join(self.skills)
        return f"ROLE IDS: {roles}\nSKILL IDS: {skills}"


class TaxonomyRepository:
    """Loads the fixed taxonomy once and hands out the same instance."""

    def __init__(self):
        self._taxonomy: Taxonomy | None = None

    def get(self) -> Taxonomy:
        if self._taxonomy is None:
            self._taxonomy = Taxonomy(load_json("taxonomy.json"))
        return self._taxonomy


_REPOSITORY = TaxonomyRepository()


def get_taxonomy() -> Taxonomy:
    return _REPOSITORY.get()
