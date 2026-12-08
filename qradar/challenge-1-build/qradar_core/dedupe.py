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


def dedupe_records(records: list[dict], title_threshold: float = 0.88, max_days: int = 45):
    """Return (unique, duplicates, conflicts). The earliest record of a group is kept."""
    tax = get_taxonomy()
    blocks: dict[str, list] = defaultdict(list)
    unique, duplicates, conflicts = [], [], []
    for rec in sorted(records, key=lambda r: (r.get("posted") or "9999-12-31", r["id"])):
        nc = norm_company(rec.get("company"))
        nt = norm_title(rec.get("title"))
        nl = norm_location(rec.get("location"))
        posted = _to_date(rec.get("posted"))
        level = detect_seniority(rec.get("title"))
        role = tax.role_from_title(rec.get("title"))
        match = None
        for c_nt, c_nc, c_nl, c_posted, c_rec in blocks[nc.replace(" ", "")[:8]]:
            if nl != c_nl:
                continue
            if posted and c_posted and abs((posted - c_posted).days) > max_days:
                continue
            c_level = detect_seniority(c_rec.get("title"))
            if level != c_level and "unknown" not in (level, c_level):
                continue  # 'Senior X' and 'Junior X' at the same employer are different jobs
            c_role = tax.role_from_title(c_rec.get("title"))
            if role and c_role and role != c_role:
                continue  # different job families are never duplicates (shared boilerplate in long titles)
            if nc != c_nc and difflib.SequenceMatcher(None, nc, c_nc).ratio() < 0.9:
                continue
            sim = 1.0 if nt == c_nt else difflib.SequenceMatcher(None, nt, c_nt).ratio()
            if sim >= title_threshold:
                match = (c_rec, sim)
                break
        if match:
            canon, sim = match
            duplicates.append({"id": rec["id"], "dup_of": canon["id"], "title_similarity": round(sim, 3)})
            conflict = _conflict(rec, canon)
            if conflict:
                conflicts.append({"id": rec["id"], "dup_of": canon["id"], **conflict})
        else:
            blocks[nc.replace(" ", "")[:8]].append((nt, nc, nl, posted, rec))
            unique.append(rec)
    return unique, duplicates, conflicts
