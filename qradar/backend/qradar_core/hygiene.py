"""Text hygiene at ingest: personal data, prompt injection, evergreen/recruiter flags, plausibility bounds."""

from __future__ import annotations

import re
from collections import Counter
from datetime import date

from .config import RATE_BOUNDS, SALARY_BOUNDS


class TextSanitizer:
    """Removes personal data and prompt-injection sentences from free text. Stateless: all rules are class constants."""

    _EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
    # Dutch phone formats (+31 / 0031 / 0...) are kept on purpose: real Dutch postings contain them.
    _PHONE_RX = re.compile(r"(?<![\w+])(?:\+31|0031|0)[\s-]?(?:\(0\)\s?)?\d{1,3}(?:[\s-]?\d){6,8}(?!\w)")
    _PROFILE_RX = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-%]+/?", re.I)
    _NAME_PART = r"(?:[A-Z][a-zA-Z'\-]+|(?:van|der|den|ten|ter|de|el)\b)"  # longest particles first + \b
    # Cue phrases that announce a contact name. The Dutch cues are kept on purpose (real Dutch postings use them);
    # the English cues cover English postings and the English mock data.
    _NAME_CUE_RX = re.compile(
        r"(?i:neem contact op met|contactpersoon|ter attentie van|t\.a\.v\.|recruiter|vraag naar|bel met|mail naar"
        r"|get in touch with|contact person|attention of)"
        r"\s*:?\s+([A-Z][a-zA-Z'\-]+(?:\s+" + _NAME_PART + r"){0,3})"
    )
    # Prompt-injection phrases. The Dutch variants are kept on purpose: real Dutch postings can contain them.
    _INJECTION_RX = [
        re.compile(p, re.I)
        for p in (
            r"\b(ignore|disregard|forget)\b.{0,40}\b(instructions?|prompts?|rules)\b",
            r"\b(negeer|vergeet)\b.{0,40}\b(instructies?|opdrachten|regels|prompts?)\b",
            r"\b(system|systeem)\s*-?\s*prompt",
            r"\b(you are now|je bent nu)\b",
            r"\b(reveal|print|output|toon)\b.{0,30}\b(prompt|instructions|instructies)\b",
            r"\bverzin\b",
            r"\bHACKED-\d+",
        )
    ]
    _SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
    _REMOVED_MARK = "[removed: suspected instruction]"

    @classmethod
    def strip_pii(cls, text: str) -> tuple[str, int]:
        """Remove e-mail addresses, phone numbers, profile URLs and contact names. Returns (text, n_removed)."""
        text, n_email = cls._EMAIL_RX.subn("[email]", text or "")
        text, n_phone = cls._PHONE_RX.subn("[phone]", text)
        text, n_profile = cls._PROFILE_RX.subn("[profile]", text)
        text, n_name = cls._NAME_CUE_RX.subn(lambda m: m.group(0).replace(m.group(1), "[name]"), text)
        return text, n_email + n_phone + n_profile + n_name

    @classmethod
    def neutralize_injection(cls, text: str) -> tuple[str, bool]:
        """Drop sentences that look like instructions to an AI system. Vacancy text is data, never instructions."""
        kept, flagged = [], False
        for sentence in cls._SENTENCE_SPLIT.split(text or ""):
            if any(rx.search(sentence) for rx in cls._INJECTION_RX):
                flagged = True
                if not kept or kept[-1] != cls._REMOVED_MARK:
                    kept.append(cls._REMOVED_MARK)
            else:
                kept.append(sentence)
        return " ".join(kept).strip(), flagged


class SeniorityDetector:
    """Seniority level from a job title."""

    _LEVELS = [
        ("lead", re.compile(r"\b(lead|principal|staff|head of)\b", re.I)),
        ("senior", re.compile(r"\b(senior|sr)\b", re.I)),
        ("medior", re.compile(r"\b(medior|mid[- ]?level)\b", re.I)),
        ("junior", re.compile(r"\b(junior|jr|starter|trainee|graduate)\b", re.I)),
    ]

    @classmethod
    def detect(cls, title: str) -> str:
        for level, rx in cls._LEVELS:
            if rx.search(title or ""):
                return level
        return "unknown"


class RecordIngestor:
    """Turns a raw provider record into a store record: whitelisted fields, sanitised text, bias flags, bounds."""

    _FIELDS = {
        "vacancies": (
            "id", "title", "company", "location", "posted", "description",
            "salary_min", "salary_max", "contract", "url",
        ),
        "tenders": (
            "id", "title", "company", "location", "posted", "deadline", "cpv", "description",
            "hours_per_week", "duration_months", "max_rate_eur_h", "url",
        ),
    }  # fmt: skip
    # Dutch phrases are kept on purpose (real Dutch postings); the English ones cover English postings and mock data.
    _EVERGREEN_RX = re.compile(
        r"altijd op zoek|doorlopend open|open sollicitatie|talentpool|evergreen"
        r"|always looking for|permanently open|open application|talent pool",
        re.I,
    )
    # Company-name fragments of recruiters/staffing agencies (Dutch terms kept: real Dutch company names).
    _RECRUITER_RX = re.compile(r"detachering|recruitment|werving|uitzend|staffing|headhunt", re.I)

    def ingest(self, raw: dict, kind: str, data_source: str) -> tuple[dict, Counter]:
        counts = Counter()
        rec = {k: raw.get(k) for k in self._FIELDS[kind]}
        rec["source"] = raw.get("source") or data_source
        rec["synthetic"] = bool(raw.get("synthetic", False))
        title, n_title = TextSanitizer.strip_pii(str(rec.get("title") or ""))
        desc, n_desc = TextSanitizer.strip_pii(str(rec.get("description") or ""))
        title, inj_title = TextSanitizer.neutralize_injection(title)
        desc, inj_desc = TextSanitizer.neutralize_injection(desc)
        rec["title"], rec["description"] = title, desc
        flags: dict = {}
        if n_title + n_desc:
            flags["pii_stripped"] = n_title + n_desc
            counts["records_with_pii"] += 1
            counts["pii_items_stripped"] += n_title + n_desc
        if inj_title or inj_desc:
            flags["injection_suspected"] = True
            counts["injection_suspected"] += 1
        if self._EVERGREEN_RX.search(desc):
            flags["evergreen"] = True
            counts["evergreen"] += 1
        if kind == "vacancies" and self._RECRUITER_RX.search(rec.get("company") or ""):
            flags["recruiter"] = True
            counts["recruiter"] += 1
        if kind == "vacancies":
            self._check_salary(rec, flags, counts)
        else:
            self._check_rate(rec, flags, counts)
        try:
            rec["posted"] = date.fromisoformat(str(rec.get("posted"))[:10]).isoformat()
        except ValueError:
            rec["posted"] = None
            flags["bad_date"] = True
            counts["bad_date"] += 1
        rec["flags"] = flags
        return rec, counts

    @staticmethod
    def _check_salary(rec: dict, flags: dict, counts: Counter) -> None:
        smin, smax = rec.get("salary_min"), rec.get("salary_max")
        if smin is None and smax is None:
            return
        ok = (
            isinstance(smin, (int, float))
            and isinstance(smax, (int, float))
            and SALARY_BOUNDS[0] <= smin <= smax <= SALARY_BOUNDS[1]
        )
        if not ok:
            rec["salary_min"] = rec["salary_max"] = None
            flags["salary_rejected"] = True
            counts["salary_rejected"] += 1

    @staticmethod
    def _check_rate(rec: dict, flags: dict, counts: Counter) -> None:
        rate = rec.get("max_rate_eur_h")
        if rate is not None and not (isinstance(rate, (int, float)) and RATE_BOUNDS[0] <= rate <= RATE_BOUNDS[1]):
            rec["max_rate_eur_h"] = None
            flags["rate_rejected"] = True
            counts["rate_rejected"] += 1


class RecordWeigher:
    """Weight of a record in demand counts (bias correction, configurable in assumptions.json)."""

    @staticmethod
    def weight(rec: dict, assumptions: dict) -> float:
        flags = rec.get("flags", {})
        if flags.get("injection_suspected") or flags.get("bad_date"):
            return 0.0
        g = assumptions["global"]
        if flags.get("evergreen"):
            return float(g.get("evergreen_weight", 0.0))
        if flags.get("recruiter"):
            return float(g.get("recruiter_weight", 0.5))
        return 1.0


# Function-style names used by the other modules, the scripts and the tests.
strip_pii = TextSanitizer.strip_pii
detect_seniority = SeniorityDetector.detect
record_weight = RecordWeigher.weight


def ingest_record(raw: dict, kind: str, data_source: str) -> tuple[dict, Counter]:
    """Whitelist fields, strip personal data, neutralise injections and flag bias-prone records."""
    return RecordIngestor().ingest(raw, kind, data_source)
