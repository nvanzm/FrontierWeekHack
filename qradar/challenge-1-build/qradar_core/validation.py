"""Layer-1 validation (deterministic) of claims and of the Strategy Agent's recommendations."""

from __future__ import annotations

import re
from collections import Counter

from .config import ALLOWED_ACTIONS, DATASET_LABEL, DATASETS, flatten_assumptions
from .context import RunContext
from .dedupe import dedupe_records
from .financial import financial_for_role
from .formatting import fmt_nl
from .numguard import (
    allowed_numbers,
    global_allowed_numbers,
    has_unsafe_markup,
    ungrounded_numbers,
)
from .shapes import as_list, finite_number
from .stats import build_claims, demand_stats
from .telemetry import set_attrs, span

_DIRECTIVE_RX = re.compile(r"\b(werf|werven|schoon\w*|bijscholen|aannemen|aan te nemen|neem\s+\w+\s+aan)\b", re.I)


_DOWN_RX = re.compile(r"\b(daal\w*|daling|afname|afnemen|krimp\w*)\b", re.I)


_UP_RX = re.compile(r"\b(steeg|stegen|stijg\w*|stijging|toename|toegenomen)\b", re.I)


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


def validate_layer1(ctx: RunContext, claims: list[dict], statements: list[dict] | None = None) -> dict:
    """Deterministic checks: sources exist, numbers match a re-computation, samples, duplicates, injections."""
    claims, statements = as_list(claims), as_list(statements)  # a single dict counts as a list of one
    with span("qradar.validation.layer1", **{"qradar.claims": len(claims)}) as sp:
        an, n_min = ctx.analysis, ctx.min_trend_n
        issues, needs = [], []
        checks = Counter()

        def add(code, severity, message, **kw):
            issues.append({"code": code, "severity": severity, "message": message, **kw})

        stats, expected, registry = recompute_expected(ctx, claims)
        claim_index = {}
        for i, c in enumerate(claims):
            checks["claims_checked"] += 1
            if not isinstance(c, dict):
                add("claim_invalid", "error", f"Claim #{i + 1} is geen claim-object.")
                continue
            cid = c.get("claim_id", "?")
            if not isinstance(cid, str):
                add("claim_invalid", "error", f"Claim #{i + 1} heeft geen geldig claim-ID.")
                continue
            claim_index[cid] = c
            if c.get("dataset") not in ("vacancies", "tenders", "financial"):
                add(
                    "mixed_datasets",
                    "error",
                    f"Claim {cid} combineert of mist een dataset; vacatures en inhuuropdrachten moeten apart blijven.",
                    claim_id=cid,
                )
                continue
            sources = as_list(c.get("source_ids"))
            if not sources:
                add("claim_no_source", "error", f"Claim {cid} heeft geen bron-ID.", claim_id=cid)
                continue
            missing = [s for s in sources if not registry.exists(s)]
            if missing:
                add(
                    "unknown_source",
                    "error",
                    f"Claim {cid} verwijst naar onbekende bron(nen): {missing}.",
                    claim_id=cid,
                )
                continue
            exp = expected.get(cid)
            if exp is None:
                add("claim_unknown", "error", f"Claim {cid} is niet reproduceerbaar met de tools.", claim_id=cid)
                continue
            if not same_value(c.get("value"), exp.get("value")):
                add(
                    "claim_value_mismatch",
                    "error",
                    f"Claim {cid}: waarde {c.get('value')} wijkt af van herberekening {exp.get('value')} "
                    f"({exp['derived_by']['tool']}).",
                    claim_id=cid,
                    expected=exp.get("value"),
                    got=c.get("value"),
                )
                continue
            fin_label = c.get("label")
            if c["dataset"] == "financial" and not (isinstance(fin_label, str) and "indicatief" in fin_label):
                add(
                    "financial_label_missing",
                    "error",
                    f"Financiële claim {cid} mist het label 'indicatief'.",
                    claim_id=cid,
                )
                continue
            if c.get("metric") == "growth_pct" and c.get("value") is not None:
                row = next(
                    (r for r in stats.get(c["dataset"], {}).get("roles", []) if r["role_id"] == c.get("subject")), None
                )
                if row is None or row["n_eff"] < n_min:
                    add(
                        "sample_too_small",
                        "error",
                        f"Claim {cid} toont een trend onder de minimale steekproef ({n_min}).",
                        claim_id=cid,
                    )
                    continue
            checks["claims_valid"] += 1

        allowed_global = global_allowed_numbers(ctx)
        for i, st in enumerate(statements):
            label = f"Interpretatie {i + 1}"
            if not isinstance(st, dict):
                add(
                    "statement_invalid",
                    "error",
                    f"{label} is geen object met tekst en claim-verwijzingen.",
                    statement=i,
                )
                continue
            refs = as_list(st.get("claim_refs"))
            if not refs:
                add("statement_no_source", "error", f"{label} verwijst naar geen enkele claim.", statement=i)
                continue
            unknown = [r for r in refs if not isinstance(r, str) or r not in claim_index]
            if unknown:
                add(
                    "statement_unknown_claim",
                    "error",
                    f"{label} verwijst naar onbekende claim(s) {unknown}.",
                    statement=i,
                )
                continue
            if has_unsafe_markup(st.get("text", "")):
                add("unsafe_markup", "error", f"{label} bevat een link, afbeelding of HTML.", statement=i)
                continue
            bad = ungrounded_numbers(
                st.get("text", ""), allowed_numbers([claim_index[r] for r in refs]), contextual=allowed_global
            )
            if bad:
                add("ungrounded_number", "error", f"{label} bevat getallen zonder bron: {bad}.", statement=i)
                continue
            checks["statements_valid"] += 1

        for kind, st in stats.items():
            dl = DATASET_LABEL[kind]
            unique, _, conflicts = ctx.unique(kind)
            residual = dedupe_records(unique, float(an["dedupe_title_similarity"]), int(an["dedupe_max_days"]))[1]
            if residual:
                add("residual_duplicates", "error", f"{len(residual)} duplicaten over na ontdubbeling ({dl}).")
            if conflicts:
                add(
                    "data_conflict",
                    "warning",
                    f"{len(conflicts)} tegenstrijdige duplicaten in {dl} ({', '.join(c['field'] for c in conflicts)}); "
                    "het oudste record is aangehouden.",
                    ids=[c["id"] for c in conflicts],
                )
            if st["n_included"] and st["n_unclassified"] / st["n_included"] > 0.05:
                add(
                    "low_classification_coverage",
                    "warning",
                    f"{st['n_unclassified']} van {st['n_included']} {dl} niet geclassificeerd.",
                )
            if st["n_included"] == 0 and ctx.store[kind]:
                add("no_usable_data", "warning", f"Geen bruikbare {dl} na filtering.")
            insufficient = []
            for r in st["roles"]:
                depth = research_depth(ctx, kind, r["role_id"])
                more_available = not depth["exhausted"] and depth["pages"] < int(an["max_pages"])
                if more_available:
                    # Too small a sample, or incomplete coverage: the vraag-index compares roles and is only
                    # fair when every role is fully retrieved (or retrieved up to the page limit).
                    small = r["n_eff"] < n_min
                    needs.append(
                        {
                            "dataset": kind,
                            "role_id": r["role_id"],
                            "query": r["label"],
                            "next_page": depth["pages"] + 1,
                            "n_eff": r["n_eff"],
                            "priority": 1 if small else 2,
                            "reason": (
                                f"steekproef te klein (gewogen n={fmt_nl(r['n_eff'])} < {n_min})"
                                if small
                                else "dekking onvolledig: bron niet uitgeput, vraag-index anders onderschat"
                            ),
                        }
                    )
                elif r["n_eff"] < n_min and r["n"] > 0:
                    insufficient.append(f"{r['label']} (n={fmt_nl(r['n_eff'])})")
            if insufficient:
                add(
                    "insufficient_data",
                    "info",
                    f"Onvoldoende data in {dl} (bron uitgeput of max. pagina's): " + ", ".join(insufficient) + ".",
                )
            truncated = [
                r["label"]
                for r in st["roles"]
                if r["n"] > 0
                and (d := research_depth(ctx, kind, r["role_id"]))["pages"] >= int(an["max_pages"])
                and not d["exhausted"]
            ]
            if truncated:
                add(
                    "truncated_retrieval",
                    "warning",
                    f"Ophalen afgekapt na {an['max_pages']} pagina's voor "
                    f"{', '.join(truncated)} ({dl}): vraag-index mogelijk onderschat.",
                )

        errors = [i for i in issues if i["severity"] == "error"]
        result = {
            "pass": not errors and not needs,
            "issues": issues,
            "needs_more_research": needs,
            "checks": dict(checks),
            "n_errors": len(errors),
        }
        set_attrs(
            sp,
            **{
                "qradar.validation.pass": result["pass"],
                "qradar.validation.errors": len(errors),
                "qradar.validation.needs_more_research": len(needs),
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


def validate_advice(ctx: RunContext, advice: dict, claims: list[dict]) -> dict:
    """Every recommendation must reference valid claims and sources; numbers must match those claims."""
    with span("qradar.validation.advice") as sp:
        if not isinstance(advice, dict):  # e.g. a bare list of recommendations
            advice = {"recommendations": advice}
        claims = as_list(claims)
        claim_index = {c["claim_id"]: c for c in claims if isinstance(c, dict) and isinstance(c.get("claim_id"), str)}
        _, _, registry = recompute_expected(ctx, claims)
        rules = ctx.assumptions["rules"]
        allowed_global = global_allowed_numbers(ctx)
        recommendations = as_list(advice.get("recommendations"))
        issues, valid, seen_keys = [], [], set()
        if not recommendations:
            # An empty answer must not count as "checked and fine": the caller retries or falls back.
            issues.append(
                {
                    "code": "no_recommendations",
                    "severity": "error",
                    "message": "Het antwoord bevat geen enkel advies.",
                    "recommendation": "-",
                }
            )
        for n, rec in enumerate(recommendations, start=1):
            if not isinstance(rec, dict):
                issues.append(
                    {
                        "code": "advice_invalid",
                        "severity": "error",
                        "message": f"Advies #{n}: geen object met actie, tekst en claim-verwijzingen.",
                        "recommendation": f"#{n}",
                    }
                )
                continue
            rid = rec.get("id", "?")
            problems = []
            action, role, to_role = rec.get("action"), rec.get("role_id"), rec.get("to_role_id")
            refs = as_list(rec.get("claim_refs"))
            sources = as_list(rec.get("source_ids"))
            text = rec.get("text")
            if action not in ALLOWED_ACTIONS:
                problems.append(("invalid_action", f"actie '{action}' is niet toegestaan"))
            raw_text = text
            if not isinstance(text, str):
                text = ""
            if not text.strip() and action != "geen_advies":  # 'geen_advies' gets a default text in the report
                problems.append(("advice_no_text", "geen tekst"))
            elif len(text) > 600:
                problems.append(("advice_too_long", "tekst is langer dan 600 tekens"))
            if n > 10:
                problems.append(("too_many_recommendations", "meer dan 10 adviezen; alleen de eerste 10 tellen"))
            if has_unsafe_markup(text):
                problems.append(("unsafe_markup", "de tekst bevat een link, afbeelding of HTML"))
            if role is not None and not (isinstance(role, str) and role in ctx.taxonomy.roles):
                problems.append(("unknown_role", f"role_id {role!r} staat niet in de taxonomie"))
            if to_role is not None and (
                action != "schoon_bij" or not isinstance(to_role, str) or to_role not in ctx.taxonomy.roles
            ):
                problems.append(
                    (
                        "unknown_role",
                        f"to_role_id {to_role!r} is alleen toegestaan bij 'schoon_bij' en moet in de taxonomie staan",
                    )
                )
            key = (action, role if isinstance(role, str) else None, to_role if isinstance(to_role, str) else None)
            if action != "geen_advies" and key in seen_keys:  # only VALID ones register a key
                problems.append(("duplicate_recommendation", "dubbel advies voor dezelfde actie en rol"))
            if action in ("monitor", "geen_advies") and _DIRECTIVE_RX.search(text):
                problems.append(
                    ("action_text_mismatch", f"de tekst adviseert werven of bijscholen, maar de actie is '{action}'")
                )
            if action == "geen_advies" and not refs:
                # 'no advice' needs no source and no role, and may not contain any number either
                if sources or role is not None:
                    problems.append(("advice_invalid", "'geen_advies' zonder claims mag geen bronnen of rol hebben"))
                bad = ungrounded_numbers(raw_text, [], contextual=[])
                if bad:
                    problems.append(("ungrounded_number", f"getallen zonder bron: {bad}"))
                if problems:
                    issues.extend(
                        {"code": code, "severity": "error", "message": f"Advies {rid}: {msg}.", "recommendation": rid}
                        for code, msg in problems
                    )
                else:
                    valid.append(rec)
                    seen_keys.add(key)
                continue
            if not refs:
                problems.append(("advice_no_claim", "geen claim-verwijzing"))
            unknown = [r for r in refs if not isinstance(r, str) or r not in claim_index]
            if unknown:
                problems.append(("advice_unknown_claim", f"onbekende of niet-gevalideerde claims {unknown}"))
            if not sources:
                problems.append(("advice_no_source", "geen bron-ID"))
            bad_src = [s for s in sources if not registry.exists(s)]
            if bad_src:
                problems.append(("unknown_source", f"onbekende bronnen {bad_src}"))
            ref_claims = [claim_index[r] for r in refs if isinstance(r, str) and r in claim_index]
            claim_sources = {s for c in ref_claims for s in as_list(c.get("source_ids")) if isinstance(s, str)}
            foreign = [s for s in sources if isinstance(s, str) and registry.exists(s) and s not in claim_sources]
            if foreign:
                problems.append(
                    ("source_not_from_claims", f"bronnen die niet bij de aangehaalde claims horen: {foreign[:3]}")
                )
            if isinstance(role, str) and ref_claims and role not in {c.get("subject") for c in ref_claims}:
                problems.append(("role_not_in_claims", f"de aangehaalde claims gaan niet over {role}"))
            bad_numbers = ungrounded_numbers(raw_text, allowed_numbers(ref_claims), contextual=allowed_global)
            if bad_numbers:
                problems.append(("ungrounded_number", f"getallen zonder bron: {bad_numbers}"))
            growth_values = [
                v
                for c in ref_claims
                if c.get("metric") == "growth_pct" and (v := finite_number(c.get("value"))) is not None
            ]
            if _DOWN_RX.search(text) and not any(v < 0 for v in growth_values):
                problems.append(("direction_mismatch", "de tekst meldt een daling zonder dalende groeiclaim"))
            if _UP_RX.search(text) and not any(v > 0 for v in growth_values):
                problems.append(("direction_mismatch", "de tekst meldt een stijging zonder stijgende groeiclaim"))

            if action == "werf":
                g = _growth_of(ref_claims, role)
                if g is None or g < rules["growth_hire_pct"]:
                    problems.append(
                        (
                            "advice_not_supported",
                            f"'werf' vereist een gevalideerde groeiclaim ≥ {rules['growth_hire_pct']}% voor {role}",
                        )
                    )
            if action == "schoon_bij":
                g_from, g_to = _growth_of(ref_claims, role), _growth_of(ref_claims, rec.get("to_role_id"))
                if (
                    g_from is None
                    or g_to is None
                    or g_from > rules["growth_decline_pct"]
                    or g_to < rules["growth_hire_pct"]
                ):
                    problems.append(
                        (
                            "advice_not_supported",
                            "'schoon_bij' vereist een dalende bronrol en een "
                            "groeiende doelrol, beide met gevalideerde groeiclaims",
                        )
                    )
            if problems:
                for code, msg in problems:
                    issues.append(
                        {"code": code, "severity": "error", "message": f"Advies {rid}: {msg}.", "recommendation": rid}
                    )
            else:
                valid.append(rec)
                seen_keys.add(key)
        ref_all = [
            claim_index[r]
            for rec in valid
            for r in as_list(rec.get("claim_refs"))
            if isinstance(r, str) and r in claim_index
        ]
        bad_rationale = ungrounded_numbers(
            advice.get("rationale", ""), allowed_numbers(ref_all), contextual=allowed_global
        )
        if has_unsafe_markup(advice.get("rationale", "")):
            issues.append(
                {
                    "code": "unsafe_markup",
                    "severity": "error",
                    "message": "Onderbouwing bevat een link, afbeelding of HTML.",
                    "recommendation": "rationale",
                }
            )
        if bad_rationale:
            issues.append(
                {
                    "code": "ungrounded_number",
                    "severity": "error",
                    "message": f"Onderbouwing bevat getallen zonder bron: {bad_rationale}.",
                    "recommendation": "rationale",
                }
            )
        result = {
            "pass": not issues,
            "issues": issues,
            "valid_ids": [r.get("id") for r in valid],
            "n_recommendations": len(recommendations),
            "n_valid": len(valid),
        }
        set_attrs(sp, **{"qradar.advice.pass": result["pass"], "qradar.advice.valid": len(valid)})
        return result
