"""Guard for LLM text: every number must come from the claims it cites; links and HTML are refused."""

from __future__ import annotations

import re
from datetime import date

from .context import RunContext
from .shapes import as_list, finite_number


class NumberGuard:
    """Finds numbers in LLM text that no cited claim supports. Stateless: the rules are class constants."""

    # Only REAL source/claim IDs are removed before scanning for numbers. A broad "any CAPS-something" pattern would
    # let a model hide a figure as "EUR-2000000" or "FTE-500".
    _ID_TOKEN_RX = re.compile(
        r"\b(?:(?:V|T)-\d{4,}|V-AZ-\w+|TC-\d{4,}"
        r"|C-(?:VAC|TND|FIN)-[A-Za-z0-9_.\-]+|S-(?:VAC|TND)-[A-Za-z0-9_.\-]+"
        r"|A-(?:global|scenarios|roles|rules|analysis)\.[A-Za-z0-9_.\-]+)"
    )
    _DATE_RX = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
    _NUMBER_RX = re.compile(r"(?<![\d.,])[-+−]?\d+(?:[.,]\d+)*(?:\s?[kK]\b)?")
    _YEAR_RANGE = (2015, 2035)  # plausible "year" window around the data period (2026)
    _UNSAFE_MARKUP_RX = re.compile(r"\]\(|!\[|https?://|www\.|<\s*[a-zA-Z/!]")

    @classmethod
    def has_unsafe_markup(cls, text) -> bool:
        """Links, images and HTML in LLM text: the approval UI renders Markdown, so these are refused."""
        return isinstance(text, str) and bool(cls._UNSAFE_MARKUP_RX.search(text))

    @classmethod
    def _strip_ids_and_dates(cls, text: str) -> str:
        """Remove real IDs and real calendar dates (a 4-2-2 digit pattern that is not a date stays visible)."""

        def date_repl(match):
            try:
                parsed = date.fromisoformat(match.group(0))
            except ValueError:
                return match.group(0)
            return " " if 2000 <= parsed.year <= 2100 else match.group(0)

        return cls._DATE_RX.sub(date_repl, cls._ID_TOKEN_RX.sub(" ", text))

    @staticmethod
    def _split_token(token: str) -> tuple[float, float, str]:
        """(sign, multiplier, bare digits) of a number token such as '-1,234.5' or '85k'."""
        t = token.replace("−", "-").strip()
        mult = 1000.0 if t[-1:] in "kK" else 1.0
        t = t.rstrip("kK ").strip()
        sign = -1.0 if t.startswith("-") else 1.0
        return sign, mult, t.lstrip("+-")

    @classmethod
    def _parse_number(cls, token: str) -> float | None:
        """English number formatting first: '1,234.5' -> 1234.5, '85,000' -> 85000, '12.5' -> 12.5."""
        sign, mult, t = cls._split_token(token)
        if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", t):  # 85,000 / 1,234.5 (English)
            t = t.replace(",", "")
        elif re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+", t):  # 1.234,5 (Dutch fallback: unambiguous because of the comma)
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", ".")  # 12,5 (Dutch decimal comma, harmless fallback)
        try:
            return sign * float(t) * mult
        except ValueError:
            return None

    @classmethod
    def _dutch_reading(cls, token: str) -> float | None:
        """The Dutch reading of an ambiguous token ('85.000' = 85000): only used as an extra way to match a claim."""
        sign, mult, t = cls._split_token(token)
        if re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
            return sign * float(t.replace(".", "")) * mult
        return None

    @staticmethod
    def allowed_numbers(claims: list[dict], extra: list[float] = ()) -> list[float]:
        """Numbers a text may quote: the values of these claims (+ extra). Anything non-numeric is ignored."""
        candidates = list(extra)
        for c in as_list(claims):
            if not isinstance(c, dict):
                continue
            inputs = c.get("inputs")
            candidates += [
                c.get("value"),
                c.get("n"),
                *as_list(c.get("ci95")),
                *(inputs.values() if isinstance(inputs, dict) else ()),
            ]
        return [v for v in map(finite_number, candidates) if v is not None]

    @staticmethod
    def global_allowed_numbers(ctx: RunContext) -> list[float]:
        """Configuration values that may be quoted, but only in context (see ungrounded_numbers: contextual)."""
        rules = ctx.assumptions["rules"]
        return [float(v) for v in rules.values()] + [float(ctx.min_trend_n), 95.0]

    @staticmethod
    def _number_matches(x: float, value: float, signed: bool) -> bool:
        """Rounded match; an explicit +/- sign in the text must agree with the sign of the value."""
        for cand in (value, value * 100 if 0 < abs(value) <= 1 else None):  # fractions may be quoted as %
            if cand is None:
                continue
            a, b = (x, cand) if signed else (abs(x), abs(cand))
            if abs(a - b) <= max(0.051, abs(b) * 0.005) or a == round(b):
                return True
        return False

    @classmethod
    def ungrounded_numbers(cls, text: str, allowed: list[float], contextual: list[float] = ()) -> list[str]:
        """
        Return number tokens in text that do not match any allowed value (rounding tolerated).

        `contextual` values (configuration such as thresholds and the 95% interval) are only accepted in their
        natural phrasing: directly followed by '%' or after a comparison sign. A headcount such as
        "Hire 95 extra consultants" therefore stays flagged even though 95 is a configuration value.
        """
        if not isinstance(text, str):  # null -> no text; a number or list from the LLM is still checked as text
            text = str(text) if text else ""
        cleaned = cls._strip_ids_and_dates(text)
        bad = []
        for match in cls._NUMBER_RX.finditer(cleaned):
            token = match.group(0)
            x = cls._parse_number(token)
            if x is None:
                continue
            # A year is a plain 4-digit number in a plausible window; '1.950' or '2000' are amounts, not years.
            if re.fullmatch(r"\d{4}", token.strip()) and cls._YEAR_RANGE[0] <= x <= cls._YEAR_RANGE[1]:
                continue
            signed = token.strip()[:1] in ("+", "-", "−")
            readings = [x] + [d for d in [cls._dutch_reading(token)] if d is not None and d != x]
            if any(cls._number_matches(r, v, signed) for r in readings for v in allowed):
                continue
            if contextual and any(cls._number_matches(r, v, signed) for r in readings for v in contextual):
                after = cleaned[match.end() : match.end() + 3].lstrip()
                before = cleaned[max(0, match.start() - 4) : match.start()]
                if after.startswith("%") or re.search(r"(?:≥|≤|>=|<=|<|>)\s*$", before):
                    continue
            bad.append(token.strip())
        return bad


# Function-style names used by validation.py, the package exports and the tests.
has_unsafe_markup = NumberGuard.has_unsafe_markup
allowed_numbers = NumberGuard.allowed_numbers
global_allowed_numbers = NumberGuard.global_allowed_numbers
ungrounded_numbers = NumberGuard.ungrounded_numbers
