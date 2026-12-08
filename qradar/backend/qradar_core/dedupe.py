"""Fuzzy de-duplication on title, company, location and date, with seniority and role guards."""

from __future__ import annotations

import difflib
import re
from collections import defaultdict
from datetime import date

from .hygiene import detect_seniority
from .taxonomy import get_taxonomy

_PAREN_RX = re.compile(r"\(.*?\)")


_GENDER_RX = re.compile(r"\b[mvf]\s*/\s*[vmfx](?:\s*/\s*[xdv])?\b", re.I)


# Dutch prefixes are kept on purpose (real TenderNed corrections); the English ones cover the English mock data.
_REPUB_RX = re.compile(
    r"^\s*(rectificatie|herpublicatie|correctie|update|gewijzigd|correction|republication|amended)\s*[:\-–]\s*", re.I
)


# Dutch legal forms (B.V., N.V.) are kept on purpose: they are part of real company names.
_LEGAL_RX = re.compile(r"\b(b\.?v\.?|n\.?v\.?|holding|groep|group)(?=\s|$)")


def norm_title(title: str) -> str:
    t = _REPUB_RX.sub("", (title or "").lower())
    t = _PAREN_RX.sub(" ", t)
    t = _GENDER_RX.sub(" ", t)
    t = re.sub(r"[^a-z0-9+#./ ]", " ", t)
    return " ".join(t.split())


def norm_company(company: str) -> str:
    c = _LEGAL_RX.sub(" ", (company or "").lower())
    c = re.sub(r"[^a-z0-9 ]", " ", c)
    return " ".join(c.split())


def norm_location(location: str) -> str:
    return " ".join((location or "").lower().replace("-", " ").split())


def _to_date(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _conflict(rec: dict, canon: dict) -> dict | None:
    """A conflicting salary or maximum rate (> 20% apart) between a duplicate and its kept record."""
    if rec.get("salary_min") and canon.get("salary_min"):
        a = (rec["salary_min"] + rec["salary_max"]) / 2
        b = (canon["salary_min"] + canon["salary_max"]) / 2
        if abs(a - b) / max(a, b) > 0.2:
            return {"field": "salary", "values": [b, a]}
    if rec.get("max_rate_eur_h") and canon.get("max_rate_eur_h"):
        a, b = rec["max_rate_eur_h"], canon["max_rate_eur_h"]
        if abs(a - b) / max(a, b) > 0.2:
            return {"field": "max_rate", "values": [b, a]}
    return None


class _Fingerprint:
    """Normalised comparison keys of one record."""

    def __init__(self, rec: dict, tax):
        self.rec = rec
        self.company = norm_company(rec.get("company"))
        self.title = norm_title(rec.get("title"))
        self.location = norm_location(rec.get("location"))
        self.posted = _to_date(rec.get("posted"))
        self.level = detect_seniority(rec.get("title"))
        self.role = tax.role_from_title(rec.get("title"))

    @property
    def block_key(self) -> str:
        return self.company.replace(" ", "")[:8]


class Deduplicator:
    """Fuzzy de-duplication. The earliest record of a group is kept."""

    def __init__(self, title_threshold: float = 0.88, max_days: int = 45):
        self.title_threshold = title_threshold
        self.max_days = max_days
        self.tax = get_taxonomy()

    def run(self, records: list[dict]):
        """Return (unique, duplicates, conflicts)."""
        blocks: dict[str, list[_Fingerprint]] = defaultdict(list)
        unique, duplicates, conflicts = [], [], []
        for rec in sorted(records, key=lambda r: (r.get("posted") or "9999-12-31", r["id"])):
            fp = _Fingerprint(rec, self.tax)
            match = self._find_match(fp, blocks[fp.block_key])
            if match is None:
                blocks[fp.block_key].append(fp)
                unique.append(rec)
                continue
            canon, sim = match
            duplicates.append({"id": rec["id"], "dup_of": canon["id"], "title_similarity": round(sim, 3)})
            conflict = _conflict(rec, canon)
            if conflict:
                conflicts.append({"id": rec["id"], "dup_of": canon["id"], **conflict})
        return unique, duplicates, conflicts

    def _find_match(self, fp: _Fingerprint, candidates: list[_Fingerprint]):
        """The first earlier record that is a duplicate of `fp`, as (record, title similarity), or None."""
        for cand in candidates:
            if not self._comparable(fp, cand):
                continue
            sim = 1.0 if fp.title == cand.title else difflib.SequenceMatcher(None, fp.title, cand.title).ratio()
            if sim >= self.title_threshold:
                return cand.rec, sim
        return None

    def _comparable(self, fp: _Fingerprint, cand: _Fingerprint) -> bool:
        """Guards that must hold before titles are compared: location, date, seniority, role family, company."""
        if fp.location != cand.location:
            return False
        if fp.posted and cand.posted and abs((fp.posted - cand.posted).days) > self.max_days:
            return False
        if fp.level != cand.level and "unknown" not in (fp.level, cand.level):
            return False  # 'Senior X' and 'Junior X' at the same employer are different jobs
        if fp.role and cand.role and fp.role != cand.role:
            return False  # different job families are never duplicates (shared boilerplate in long titles)
        return fp.company == cand.company or difflib.SequenceMatcher(None, fp.company, cand.company).ratio() >= 0.9


def dedupe_records(records: list[dict], title_threshold: float = 0.88, max_days: int = 45):
    """Return (unique, duplicates, conflicts). The earliest record of a group is kept."""
    return Deduplicator(title_threshold, max_days).run(records)
