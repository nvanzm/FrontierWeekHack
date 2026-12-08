"""Indicative margin scenarios from assumptions + salary evidence. Never proof of feasibility."""

from __future__ import annotations

import statistics

from .context import RunContext
from .formatting import fmt_num
from .hygiene import record_weight
from .stats import make_claim


def estimate_margin(
    rate: float, salary: float, overhead_pct: float, utilisation: float, hours_per_year: float = 1720
) -> dict:
    """Pure margin calculation for one consultant (EUR per year)."""
    revenue = rate * hours_per_year * utilisation
    cost = salary * (1 + overhead_pct)
    margin = revenue - cost
    return {
        "revenue_eur_year": round(revenue),
        "cost_eur_year": round(cost),
        "margin_eur_year": round(margin),
        "margin_pct": round(margin / revenue * 100, 1) if revenue else None,
    }


def base_scenario(financial: dict | None) -> dict | None:
    """The base scenario of one role's financial result (as in the report), or None."""
    return next((s for s in (financial or {}).get("scenarios", []) if s["scenario"] == "base"), None)


def financial_for_role(ctx: RunContext, role_id: str) -> dict:
    """Scenarios for one role. Uses deterministic classification only, so the parallel branch is reproducible."""
    a, an, tax = ctx.assumptions, ctx.analysis, ctx.taxonomy
    g, role_a = a["global"], a["roles"][role_id]
    warnings = []

    salaries, salary_ids = [], []
    for rec in ctx.unique("vacancies")[0]:
        if record_weight(rec, a) > 0 and rec.get("salary_min") and ctx.det_classification(rec)["role"] == role_id:
            salaries.append((rec["salary_min"] + rec["salary_max"]) / 2)
            salary_ids.append(rec["id"])
    if len(salaries) >= int(an["min_salary_n"]):
        salary = {
            "value": round(statistics.median(salaries)),
            "source": f"vacancies (median, n={len(salaries)})",
            "source_ids": [f"S-VAC-salary.{role_id}"] + sorted(salary_ids)[:3],
            "n": len(salaries),
            "stat_id": f"S-VAC-salary.{role_id}",
        }
    else:
        salary = {
            "value": role_a["salary_eur_year"],
            "source": "assumption",
            "source_ids": [f"A-roles.{role_id}.salary_eur_year"],
            "n": len(salaries),
            "stat_id": None,
        }
        if salaries:
            warnings.append(
                f"Only {len(salaries)} salaries in vacancies (< {an['min_salary_n']}); assumption used."
            )

    rates, rate_ids = [], []
    for rec in ctx.unique("tenders")[0]:
        if record_weight(rec, a) > 0 and rec.get("max_rate_eur_h") and ctx.det_classification(rec)["role"] == role_id:
            rates.append(rec["max_rate_eur_h"])
            rate_ids.append(rec["id"])
    rate_context = None
    if len(rates) >= int(an["min_rate_n"]):
        rate_context = {
            "median_max_rate_eur_h": round(statistics.median(rates), 1),
            "n": len(rates),
            "stat_id": f"S-TND-rate.{role_id}",
            "source_ids": [f"S-TND-rate.{role_id}"] + sorted(rate_ids)[:3],
            "note": "Maximum rate from public contract-staff tenders; a ceiling, not an achieved rate.",
        }
        if role_a["rate_eur_h"] > rate_context["median_max_rate_eur_h"]:
            warnings.append(
                f"Assumed rate (€{role_a['rate_eur_h']}) is above the median maximum rate in "
                f"contract-staff tenders (€{fmt_num(rate_context['median_max_rate_eur_h'])})."
            )

    scenarios, claims = [], []
    label = tax.label(role_id)
    for name, sc in a["scenarios"].items():
        rate = round(role_a["rate_eur_h"] * sc["rate_factor"], 2)
        util = round(min(max(g["utilisation"] + sc["utilisation_delta"], 0.3), 0.98), 3)
        result = estimate_margin(rate, salary["value"], g["overhead_pct"], util, g["hours_per_year"])
        inputs = {
            "rate_eur_h": rate,
            "salary_eur_year": salary["value"],
            "overhead_pct": g["overhead_pct"],
            "utilisation": util,
            "hours_per_year": g["hours_per_year"],
        }
        src = [
            f"A-roles.{role_id}.rate_eur_h",
            f"A-scenarios.{name}.rate_factor",
            f"A-scenarios.{name}.utilisation_delta",
            "A-global.utilisation",
            "A-global.overhead_pct",
            "A-global.hours_per_year",
        ] + salary["source_ids"]
        scenarios.append({"scenario": name, **inputs, **result})
        derived = {"tool": "estimate_margin", "call_id": ctx.current_call_id()}
        claims.append(
            make_claim(
                f"C-FIN-{role_id}-margin_pct-{name}",
                "financial",
                role_id,
                "margin_pct",
                result["margin_pct"],
                f"{label}: indicative margin {fmt_num(result['margin_pct'])}% in scenario '{name}' "
                f"(rate €{fmt_num(rate, 2)}/h, utilisation {fmt_num(round(util * 100, 1))}%, "
                f"salary €{fmt_num(salary['value'])}; {salary['source']}).",
                src,
                derived,
                label="indicative/assumption",
                inputs=inputs,
            )
        )
        if name == "base":
            claims.append(
                make_claim(
                    f"C-FIN-{role_id}-margin_eur-base",
                    "financial",
                    role_id,
                    "margin_eur_year",
                    result["margin_eur_year"],
                    f"{label}: indicative margin €{fmt_num(result['margin_eur_year'])} per consultant "
                    "per year (base scenario).",
                    src,
                    derived,
                    label="indicative/assumption",
                    inputs=inputs,
                )
            )
    return {
        "role_id": role_id,
        "label": label,
        "salary": salary,
        "rate_eur_h": role_a["rate_eur_h"],
        "rate_context": rate_context,
        "scenarios": scenarios,
        "claims": claims,
        "warnings": warnings,
        "assumption_label": "indicative/assumption",
    }
