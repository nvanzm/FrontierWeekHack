"""Layer-1 validation (deterministic) of claims and of the Strategy Agent's recommendations."""

from __future__ import annotations

import re
from collections import Counter

from .config import ALLOWED_ACTIONS, DATASET_LABEL, DATASETS, flatten_assumptions
from .context import RunContext
from .dedupe import dedupe_records
from .financial import financial_for_role
from .formatting import fmt_num
from .numguard import (
    allowed_numbers,
    global_allowed_numbers,
    has_unsafe_markup,
    ungrounded_numbers,
)
from .shapes import as_list, finite_number
from .stats import build_claims, demand_stats
from .telemetry import set_attrs, span

# Text that tells the reader to hire or upskill. The Dutch terms are kept on purpose (a model may still answer in
# Dutch, and the check must not be bypassed that way); the English terms are the primary ones.
_DIRECTIVE_RX = re.compile(
    r"\b(hires?|hired|hiring|recruit\w*|upskill\w*|reskill\w*|retrain\w*"
    r"|werf|werven|schoon\w*|bijscholen|aannemen|aan te nemen|neem\s+\w+\s+aan)\b",
    re.I,
)


# Direction words (English first; the Dutch words are kept so a Dutch answer is still checked).
_DOWN_RX = re.compile(
    r"\b(fell|fall|falls|falling|fallen|declin\w*|decreas\w*|drop|drops|dropped|dropping|shrink\w*|shrunk"
    r"|daal\w*|daling|afname|afnemen|krimp\w*)\b",
    re.I,
)


_UP_RX = re.compile(
    r"\b(rose|rise|rises|rising|risen|increas\w*|steeg|stegen|stijg\w*|stijging|toename|toegenomen)\b", re.I
)


class SourceRegistry:
    def __init__(self, ctx: RunContext, stats_by_kind: dict, financial_by_role: dict):
        self.records = set(ctx.store["vacancies"]) | set(ctx.store["tenders"])
        self.stats = set()
        for st in stats_by_kind.values():
            self.stats.update(r["stat_id"] for r in st["roles"])
            self.stats.update(s["stat_id"] for s in st["skills"])
        for fin in financial_by_role.values():
            if fin["salary"].get("stat_id"):
                self.stats.add(fin["salary"]["stat_id"])
            if fin.get("rate_context"):
                self.stats.add(fin["rate_context"]["stat_id"])
        self.assumptions = set(flatten_assumptions(ctx.assumptions))

    def exists(self, source_id: str) -> bool:
        if not isinstance(source_id, str):  # a dict or int in an ID list is unknown (and unhashable)
            return False
        return source_id in self.records or source_id in self.stats or source_id in self.assumptions


def same_value(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    try:
        return abs(float(a) - float(b)) <= 1e-6
    except (TypeError, ValueError, OverflowError):  # e.g. a list or text where a number belongs
        return False


def research_depth(ctx: RunContext, kind: str, role_id: str) -> dict:
    entries = [e for e in ctx.search_log if e["dataset"] == kind and e["role_id"] == role_id]
    pages = max((e["page"] for e in entries), default=0)
    exhausted = any(e["n_returned"] < e["n_requested"] for e in entries)
    return {"pages": pages, "exhausted": exhausted}


def recompute_expected(ctx: RunContext, claims: list[dict]):
    """Re-run the deterministic tools to obtain expected claim values and the source registry."""
    stats = {k: demand_stats(ctx, k) for k in DATASETS}
    expected = {}
    for st in stats.values():
        for c in build_claims(st):
            expected[c["claim_id"]] = c
    fin_roles = sorted(
        {
            c["subject"]
            for c in claims
            if isinstance(c, dict) and c.get("dataset") == "financial" and isinstance(c.get("subject"), str)
        }
    )
    fin = {r: financial_for_role(ctx, r) for r in fin_roles if r in ctx.taxonomy.roles}
    for f in fin.values():
        for c in f["claims"]:
            expected[c["claim_id"]] = c
    return stats, expected, SourceRegistry(ctx, stats, fin)


def _issue(code: str, severity: str, message: str, **extra) -> dict:
    return {"code": code, "severity": severity, "message": message, **extra}


class Layer1Validator:
    """Deterministic checks: sources exist, numbers match a re-computation, samples, duplicates, injections."""

    CLAIM_DATASETS = ("vacancies", "tenders", "financial")

    def __init__(self, ctx: RunContext, claims: list[dict], statements: list[dict]):
        self.ctx = ctx
        self.claims = claims
        self.statements = statements
        self.analysis = ctx.analysis
        self.n_min = ctx.min_trend_n
        self.issues: list[dict] = []
        self.needs: list[dict] = []
        self.checks: Counter = Counter()
        self.claim_index: dict = {}
        self.stats, self.expected, self.registry = recompute_expected(ctx, claims)

    def run(self) -> dict:
        self._check_claims()
        self._check_statements()
        for kind, st in self.stats.items():
            self._check_dataset(kind, st)
        errors = [i for i in self.issues if i["severity"] == "error"]
        return {
            "pass": not errors and not self.needs,
            "issues": self.issues,
            "needs_more_research": self.needs,
            "checks": dict(self.checks),
            "n_errors": len(errors),
        }

    # -- claims ---------------------------------------------------------------------------------------------------

    def _check_claims(self) -> None:
        for i, c in enumerate(self.claims):
            self.checks["claims_checked"] += 1
            issue = self._claim_issue(i, c)
            if issue:
                self.issues.append(issue)
            else:
                self.checks["claims_valid"] += 1

    def _claim_issue(self, i: int, c) -> dict | None:
        """The first problem found for one claim (later checks assume the earlier ones passed), or None."""
        if not isinstance(c, dict):
            return _issue("claim_invalid", "error", f"Claim #{i + 1} is not a claim object.")
        cid = c.get("claim_id", "?")
        if not isinstance(cid, str):
            return _issue("claim_invalid", "error", f"Claim #{i + 1} has no valid claim ID.")
        self.claim_index[cid] = c
        for check in (
            self._dataset_issue,
            self._source_issue,
            self._reproduction_issue,
            self._label_issue,
            self._sample_issue,
        ):
            issue = check(cid, c)
            if issue:
                return issue
        return None

    def _dataset_issue(self, cid: str, c: dict) -> dict | None:
        if c.get("dataset") in self.CLAIM_DATASETS:
            return None
        return _issue(
            "mixed_datasets",
            "error",
            f"Claim {cid} combines or lacks a dataset; vacancies and tenders must stay separate.",
            claim_id=cid,
        )

    def _source_issue(self, cid: str, c: dict) -> dict | None:
        sources = as_list(c.get("source_ids"))
        if not sources:
            return _issue("claim_no_source", "error", f"Claim {cid} has no source ID.", claim_id=cid)
        missing = [s for s in sources if not self.registry.exists(s)]
        if missing:
            return _issue(
                "unknown_source", "error", f"Claim {cid} refers to unknown source(s): {missing}.", claim_id=cid
            )
        return None

    def _reproduction_issue(self, cid: str, c: dict) -> dict | None:
        exp = self.expected.get(cid)
        if exp is None:
            return _issue("claim_unknown", "error", f"Claim {cid} cannot be reproduced with the tools.", claim_id=cid)
        if same_value(c.get("value"), exp.get("value")):
            return None
        return _issue(
            "claim_value_mismatch",
            "error",
            f"Claim {cid}: value {c.get('value')} differs from the re-computation {exp.get('value')} "
            f"({exp['derived_by']['tool']}).",
            claim_id=cid,
            expected=exp.get("value"),
            got=c.get("value"),
        )

    def _label_issue(self, cid: str, c: dict) -> dict | None:
        label = c.get("label")
        if c["dataset"] == "financial" and not (isinstance(label, str) and "indicative" in label):
            return _issue(
                "financial_label_missing", "error", f"Financial claim {cid} lacks the label 'indicative'.", claim_id=cid
            )
        return None

    def _sample_issue(self, cid: str, c: dict) -> dict | None:
        if c.get("metric") != "growth_pct" or c.get("value") is None:
            return None
        roles = self.stats.get(c["dataset"], {}).get("roles", [])
        row = next((r for r in roles if r["role_id"] == c.get("subject")), None)
        if row is None or row["n_eff"] < self.n_min:
            return _issue(
                "sample_too_small",
                "error",
                f"Claim {cid} shows a trend below the minimum sample ({self.n_min}).",
                claim_id=cid,
            )
        return None

    # -- statements -----------------------------------------------------------------------------------------------

    def _check_statements(self) -> None:
        allowed_global = global_allowed_numbers(self.ctx)
        for i, st in enumerate(self.statements):
            issue = self._statement_issue(i, st, allowed_global)
            if issue:
                self.issues.append(issue)
            else:
                self.checks["statements_valid"] += 1

    def _statement_issue(self, i: int, st, allowed_global) -> dict | None:
        label = f"Interpretation {i + 1}"
        if not isinstance(st, dict):
            return _issue(
                "statement_invalid", "error", f"{label} is not an object with text and claim references.", statement=i
            )
        refs = as_list(st.get("claim_refs"))
        if not refs:
            return _issue("statement_no_source", "error", f"{label} refers to no claim at all.", statement=i)
        unknown = [r for r in refs if not isinstance(r, str) or r not in self.claim_index]
        if unknown:
            return _issue(
                "statement_unknown_claim", "error", f"{label} refers to unknown claim(s) {unknown}.", statement=i
            )
        if has_unsafe_markup(st.get("text", "")):
            return _issue("unsafe_markup", "error", f"{label} contains a link, image or HTML.", statement=i)
        bad = ungrounded_numbers(
            st.get("text", ""), allowed_numbers([self.claim_index[r] for r in refs]), contextual=allowed_global
        )
        if bad:
            return _issue(
                "ungrounded_number", "error", f"{label} contains numbers without a source: {bad}.", statement=i
            )
        return None

    # -- per dataset ----------------------------------------------------------------------------------------------

    def _check_dataset(self, kind: str, st: dict) -> None:
        dl = DATASET_LABEL[kind]
        self._check_duplicates(kind, dl)
        self._check_coverage(kind, st, dl)
        self._check_roles(kind, st, dl)
        self._check_truncated(kind, st, dl)

    def _check_duplicates(self, kind: str, dl: str) -> None:
        unique, _, conflicts = self.ctx.unique(kind)
        an = self.analysis
        residual = dedupe_records(unique, float(an["dedupe_title_similarity"]), int(an["dedupe_max_days"]))[1]
        if residual:
            self.issues.append(
                _issue("residual_duplicates", "error", f"{len(residual)} duplicates left after de-duplication ({dl}).")
            )
        if conflicts:
            self.issues.append(
                _issue(
                    "data_conflict",
                    "warning",
                    f"{len(conflicts)} conflicting duplicates in {dl} ({', '.join(c['field'] for c in conflicts)}); "
                    "the oldest record was kept.",
                    ids=[c["id"] for c in conflicts],
                )
            )

    def _check_coverage(self, kind: str, st: dict, dl: str) -> None:
        if st["n_included"] and st["n_unclassified"] / st["n_included"] > 0.05:
            self.issues.append(
                _issue(
                    "low_classification_coverage",
                    "warning",
                    f"{st['n_unclassified']} of {st['n_included']} {dl} not classified.",
                )
            )
        if st["n_included"] == 0 and self.ctx.store[kind]:
            self.issues.append(_issue("no_usable_data", "warning", f"No usable {dl} after filtering."))

    def _check_roles(self, kind: str, st: dict, dl: str) -> None:
        max_pages = int(self.analysis["max_pages"])
        insufficient = []
        for r in st["roles"]:
            depth = research_depth(self.ctx, kind, r["role_id"])
            if not depth["exhausted"] and depth["pages"] < max_pages:
                self.needs.append(self._need(kind, r, depth))
            elif r["n_eff"] < self.n_min and r["n"] > 0:
                insufficient.append(f"{r['label']} (n={fmt_num(r['n_eff'])})")
        if insufficient:
            self.issues.append(
                _issue(
                    "insufficient_data",
                    "info",
                    f"Insufficient data in {dl} (source exhausted or max. pages): " + ", ".join(insufficient) + ".",
                )
            )

    def _need(self, kind: str, r: dict, depth: dict) -> dict:
        """A follow-up research request. A too-small sample or incomplete coverage both matter: the demand index
        compares roles and is only fair when every role is fully retrieved (or retrieved up to the page limit)."""
        small = r["n_eff"] < self.n_min
        reason = (
            f"sample too small (weighted n={fmt_num(r['n_eff'])} < {self.n_min})"
            if small
            else "coverage incomplete: source not exhausted, demand index would otherwise be underestimated"
        )
        return {
            "dataset": kind,
            "role_id": r["role_id"],
            "query": r["label"],
            "next_page": depth["pages"] + 1,
            "n_eff": r["n_eff"],
            "priority": 1 if small else 2,
            "reason": reason,
        }

    def _check_truncated(self, kind: str, st: dict, dl: str) -> None:
        max_pages = int(self.analysis["max_pages"])
        truncated = []
        for r in st["roles"]:
            if r["n"] > 0:
                d = research_depth(self.ctx, kind, r["role_id"])
                if d["pages"] >= max_pages and not d["exhausted"]:
                    truncated.append(r["label"])
        if truncated:
            self.issues.append(
                _issue(
                    "truncated_retrieval",
                    "warning",
                    f"Retrieval truncated after {self.analysis['max_pages']} pages for "
                    f"{', '.join(truncated)} ({dl}): demand index possibly underestimated.",
                )
            )


def validate_layer1(ctx: RunContext, claims: list[dict], statements: list[dict] | None = None) -> dict:
    """Deterministic checks: sources exist, numbers match a re-computation, samples, duplicates, injections."""
    claims, statements = as_list(claims), as_list(statements)  # a single dict counts as a list of one
    with span("qradar.validation.layer1", **{"qradar.claims": len(claims)}) as sp:
        result = Layer1Validator(ctx, claims, statements).run()
        set_attrs(
            sp,
            **{
                "qradar.validation.pass": result["pass"],
                "qradar.validation.errors": result["n_errors"],
                "qradar.validation.needs_more_research": len(result["needs_more_research"]),
            },
        )
        return result


def _growth_of(claims: list[dict], role_id) -> float | None:
    """The vacancy growth (in %) that the cited claims state for a role, if it is a real number."""
    for c in claims:
        if c.get("metric") == "growth_pct" and c.get("dataset") == "vacancies" and c.get("subject") == role_id:
            value = c.get("value")
            return value if finite_number(value) is not None else None
    return None


class RecommendationCheck:
    """All rules for one recommendation; each rule method appends (code, message) problems in a fixed order."""

    def __init__(self, checker: AdviceChecker, n: int, rec: dict):
        self.checker = checker
        self.ctx = checker.ctx
        self.n = n
        self.rec = rec
        self.rid = rec.get("id", "?")
        self.problems: list[tuple[str, str]] = []
        self.action, self.role, self.to_role = rec.get("action"), rec.get("role_id"), rec.get("to_role_id")
        self.refs = as_list(rec.get("claim_refs"))
        self.sources = as_list(rec.get("source_ids"))
        self.raw_text = rec.get("text")
        self.text = self.raw_text if isinstance(self.raw_text, str) else ""
        self.key = (
            self.action,
            self.role if isinstance(self.role, str) else None,
            self.to_role if isinstance(self.to_role, str) else None,
        )
        self.ref_claims: list[dict] = []

    def _add(self, code: str, message: str) -> None:
        self.problems.append((code, message))

    def run(self) -> list[tuple[str, str]]:
        self._check_basics()
        if self.action == "no_advice" and not self.refs:
            self._check_bare_no_advice()
        else:
            self._check_references()
            self._check_numbers_and_direction()
            self._check_action_support()
        return self.problems

    # -- rules that apply to every recommendation -------------------------------------------------------------------

    def _check_basics(self) -> None:
        self._check_action_and_text()
        if self.n > 10:
            self._add("too_many_recommendations", "more than 10 recommendations; only the first 10 count")
        if has_unsafe_markup(self.text):
            self._add("unsafe_markup", "the text contains a link, image or HTML")
        self._check_roles()
        if self.action != "no_advice" and self.key in self.checker.seen_keys:  # only VALID ones register a key
            self._add("duplicate_recommendation", "duplicate recommendation for the same action and role")
        if self.action in ("monitor", "no_advice") and _DIRECTIVE_RX.search(self.text):
            self._add(
                "action_text_mismatch", f"the text advises hiring or upskilling, but the action is '{self.action}'"
            )

    def _check_action_and_text(self) -> None:
        if self.action not in ALLOWED_ACTIONS:
            self._add("invalid_action", f"action '{self.action}' is not allowed")
        if not self.text.strip() and self.action != "no_advice":  # 'no_advice' gets a default text in the report
            self._add("advice_no_text", "no text")
        elif len(self.text) > 600:
            self._add("advice_too_long", "text is longer than 600 characters")

    def _check_roles(self) -> None:
        roles = self.ctx.taxonomy.roles
        role, to_role = self.role, self.to_role
        if role is not None and not (isinstance(role, str) and role in roles):
            self._add("unknown_role", f"role_id {role!r} is not in the taxonomy")
        if to_role is not None and (self.action != "upskill" or not isinstance(to_role, str) or to_role not in roles):
            self._add(
                "unknown_role", f"to_role_id {to_role!r} is only allowed with 'upskill' and must be in the taxonomy"
            )

    # -- 'no_advice' without claims ---------------------------------------------------------------------------------

    def _check_bare_no_advice(self) -> None:
        # 'no advice' needs no source and no role, and may not contain any number either
        if self.sources or self.role is not None:
            self._add("advice_invalid", "'no_advice' without claims may not have sources or a role")
        bad = ungrounded_numbers(self.raw_text, [], contextual=[])
        if bad:
            self._add("ungrounded_number", f"numbers without a source: {bad}")

    # -- claim and source references --------------------------------------------------------------------------------

    def _check_references(self) -> None:
        index, registry = self.checker.claim_index, self.checker.registry
        if not self.refs:
            self._add("advice_no_claim", "no claim reference")
        unknown = [r for r in self.refs if not isinstance(r, str) or r not in index]
        if unknown:
            self._add("advice_unknown_claim", f"unknown or unvalidated claims {unknown}")
        if not self.sources:
            self._add("advice_no_source", "no source ID")
        bad_src = [s for s in self.sources if not registry.exists(s)]
        if bad_src:
            self._add("unknown_source", f"unknown sources {bad_src}")
        self.ref_claims = [index[r] for r in self.refs if isinstance(r, str) and r in index]
        claim_sources = {s for c in self.ref_claims for s in as_list(c.get("source_ids")) if isinstance(s, str)}
        foreign = [s for s in self.sources if isinstance(s, str) and registry.exists(s) and s not in claim_sources]
        if foreign:
            self._add("source_not_from_claims", f"sources that do not belong to the cited claims: {foreign[:3]}")
        if (
            isinstance(self.role, str)
            and self.ref_claims
            and self.role not in {c.get("subject") for c in self.ref_claims}
        ):
            self._add("role_not_in_claims", f"the cited claims are not about {self.role}")

    # -- numbers and direction words ---------------------------------------------------------------------------------

    def _check_numbers_and_direction(self) -> None:
        bad_numbers = ungrounded_numbers(
            self.raw_text, allowed_numbers(self.ref_claims), contextual=self.checker.allowed_global
        )
        if bad_numbers:
            self._add("ungrounded_number", f"numbers without a source: {bad_numbers}")
        growth_values = [
            v
            for c in self.ref_claims
            if c.get("metric") == "growth_pct" and (v := finite_number(c.get("value"))) is not None
        ]
        if _DOWN_RX.search(self.text) and not any(v < 0 for v in growth_values):
            self._add("direction_mismatch", "the text reports a decline without a declining growth claim")
        if _UP_RX.search(self.text) and not any(v > 0 for v in growth_values):
            self._add("direction_mismatch", "the text reports a rise without a rising growth claim")

    # -- the action must be supported by the growth claims -----------------------------------------------------------

    def _check_action_support(self) -> None:
        rules = self.checker.rules
        if self.action == "hire":
            g = _growth_of(self.ref_claims, self.role)
            if g is None or g < rules["growth_hire_pct"]:
                self._add(
                    "advice_not_supported",
                    f"'hire' requires a validated growth claim ≥ {rules['growth_hire_pct']}% for {self.role}",
                )
        if self.action == "upskill":
            g_from, g_to = _growth_of(self.ref_claims, self.role), _growth_of(self.ref_claims, self.to_role)
            if (
                g_from is None
                or g_to is None
                or g_from > rules["growth_decline_pct"]
                or g_to < rules["growth_hire_pct"]
            ):
                self._add(
                    "advice_not_supported",
                    "'upskill' requires a declining source role and a "
                    "growing target role, both with validated growth claims",
                )


class AdviceChecker:
    """Every recommendation must reference valid claims and sources; numbers must match those claims."""

    def __init__(self, ctx: RunContext, advice: dict, claims: list[dict]):
        self.ctx = ctx
        self.advice = advice
        self.claim_index = {
            c["claim_id"]: c for c in claims if isinstance(c, dict) and isinstance(c.get("claim_id"), str)
        }
        self.registry = recompute_expected(ctx, claims)[2]
        self.rules = ctx.assumptions["rules"]
        self.allowed_global = global_allowed_numbers(ctx)
        self.recommendations = as_list(advice.get("recommendations"))
        self.issues: list[dict] = []
        self.valid: list[dict] = []
        self.seen_keys: set = set()

    def run(self) -> dict:
        if not self.recommendations:
            # An empty answer must not count as "checked and fine": the caller retries or falls back.
            self.issues.append(
                _issue(
                    "no_recommendations",
                    "error",
                    "The answer contains no recommendation at all.",
                    recommendation="-",
                )
            )
        for n, rec in enumerate(self.recommendations, start=1):
            self._check_recommendation(n, rec)
        self._check_rationale()
        return {
            "pass": not self.issues,
            "issues": self.issues,
            "valid_ids": [r.get("id") for r in self.valid],
            "n_recommendations": len(self.recommendations),
            "n_valid": len(self.valid),
        }

    def _check_recommendation(self, n: int, rec) -> None:
        if not isinstance(rec, dict):
            self.issues.append(
                _issue(
                    "advice_invalid",
                    "error",
                    f"Recommendation #{n}: not an object with action, text and claim references.",
                    recommendation=f"#{n}",
                )
            )
            return
        check = RecommendationCheck(self, n, rec)
        problems = check.run()
        if problems:
            self.issues.extend(
                _issue(code, "error", f"Recommendation {check.rid}: {msg}.", recommendation=check.rid)
                for code, msg in problems
            )
        else:
            self.valid.append(rec)
            self.seen_keys.add(check.key)

    def _check_rationale(self) -> None:
        rationale = self.advice.get("rationale", "")
        ref_all = [
            self.claim_index[r]
            for rec in self.valid
            for r in as_list(rec.get("claim_refs"))
            if isinstance(r, str) and r in self.claim_index
        ]
        bad_rationale = ungrounded_numbers(rationale, allowed_numbers(ref_all), contextual=self.allowed_global)
        if has_unsafe_markup(rationale):
            self.issues.append(
                _issue(
                    "unsafe_markup",
                    "error",
                    "The rationale contains a link, image or HTML.",
                    recommendation="rationale",
                )
            )
        if bad_rationale:
            self.issues.append(
                _issue(
                    "ungrounded_number",
                    "error",
                    f"The rationale contains numbers without a source: {bad_rationale}.",
                    recommendation="rationale",
                )
            )


def validate_advice(ctx: RunContext, advice: dict, claims: list[dict]) -> dict:
    """Every recommendation must reference valid claims and sources; numbers must match those claims."""
    with span("qradar.validation.advice") as sp:
        if not isinstance(advice, dict):  # e.g. a bare list of recommendations
            advice = {"recommendations": advice}
        result = AdviceChecker(ctx, advice, as_list(claims)).run()
        set_attrs(sp, **{"qradar.advice.pass": result["pass"], "qradar.advice.valid": result["n_valid"]})
        return result
