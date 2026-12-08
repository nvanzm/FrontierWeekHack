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


class RoleFinancials:
    """Margin scenarios for one role. Uses deterministic classification only, so the parallel branch is reproducible."""

    def __init__(self, ctx: RunContext, role_id: str):
        self.ctx = ctx
        self.role_id = role_id
        self.assumptions = ctx.assumptions
        self.analysis = ctx.analysis
        self.role_a = ctx.assumptions["roles"][role_id]
        self.warnings: list[str] = []

    def compute(self) -> dict:
        salary = self._salary()
        rate_context = self._rate_context()
        label = self.ctx.taxonomy.label(self.role_id)
        scenarios, claims = self._scenarios(salary, label)
        return {
            "role_id": self.role_id,
            "label": label,
            "salary": salary,
            "rate_eur_h": self.role_a["rate_eur_h"],
            "rate_context": rate_context,
            "scenarios": scenarios,
            "claims": claims,
            "warnings": self.warnings,
            "assumption_label": "indicative/assumption",
        }

    def _matching_records(self, kind: str, field: str) -> list[dict]:
        """Included records of this role (deterministic classification) that carry the given field."""
        return [
            rec
            for rec in self.ctx.unique(kind)[0]
            if record_weight(rec, self.assumptions) > 0
            and rec.get(field)
            and self.ctx.det_classification(rec)["role"] == self.role_id
        ]

    def _salary(self) -> dict:
        role_id, min_n = self.role_id, int(self.analysis["min_salary_n"])
        recs = self._matching_records("vacancies", "salary_min")
        salaries = [(r["salary_min"] + r["salary_max"]) / 2 for r in recs]
        if len(salaries) >= min_n:
            return {
                "value": round(statistics.median(salaries)),
                "source": f"vacancies (median, n={len(salaries)})",
                "source_ids": [f"S-VAC-salary.{role_id}"] + sorted(r["id"] for r in recs)[:3],
                "n": len(salaries),
                "stat_id": f"S-VAC-salary.{role_id}",
            }
        if salaries:
            self.warnings.append(
                f"Only {len(salaries)} salaries in vacancies (< {self.analysis['min_salary_n']}); assumption used."
            )
        return {
            "value": self.role_a["salary_eur_year"],
            "source": "assumption",
            "source_ids": [f"A-roles.{role_id}.salary_eur_year"],
            "n": len(salaries),
            "stat_id": None,
        }

    def _rate_context(self) -> dict | None:
        role_id = self.role_id
        recs = self._matching_records("tenders", "max_rate_eur_h")
        rates = [r["max_rate_eur_h"] for r in recs]
        if len(rates) < int(self.analysis["min_rate_n"]):
            return None
        rate_context = {
            "median_max_rate_eur_h": round(statistics.median(rates), 1),
            "n": len(rates),
            "stat_id": f"S-TND-rate.{role_id}",
            "source_ids": [f"S-TND-rate.{role_id}"] + sorted(r["id"] for r in recs)[:3],
            "note": "Maximum rate from public contract-staff tenders; a ceiling, not an achieved rate.",
        }
        if self.role_a["rate_eur_h"] > rate_context["median_max_rate_eur_h"]:
            self.warnings.append(
                f"Assumed rate (€{self.role_a['rate_eur_h']}) is above the median maximum rate in "
                f"contract-staff tenders (€{fmt_num(rate_context['median_max_rate_eur_h'])})."
            )
        return rate_context

    def _scenarios(self, salary: dict, label: str) -> tuple[list[dict], list[dict]]:
        g = self.assumptions["global"]
        scenarios, claims = [], []
        for name, sc in self.assumptions["scenarios"].items():
            rate = round(self.role_a["rate_eur_h"] * sc["rate_factor"], 2)
            util = round(min(max(g["utilisation"] + sc["utilisation_delta"], 0.3), 0.98), 3)
            result = estimate_margin(rate, salary["value"], g["overhead_pct"], util, g["hours_per_year"])
            inputs = {
                "rate_eur_h": rate,
                "salary_eur_year": salary["value"],
                "overhead_pct": g["overhead_pct"],
                "utilisation": util,
                "hours_per_year": g["hours_per_year"],
            }
            scenarios.append({"scenario": name, **inputs, **result})
            claims.extend(self._scenario_claims(name, label, salary, inputs, result))
        return scenarios, claims

    def _scenario_claims(self, name: str, label: str, salary: dict, inputs: dict, result: dict) -> list[dict]:
        role_id = self.role_id
        src = [
            f"A-roles.{role_id}.rate_eur_h",
            f"A-scenarios.{name}.rate_factor",
            f"A-scenarios.{name}.utilisation_delta",
            "A-global.utilisation",
            "A-global.overhead_pct",
            "A-global.hours_per_year",
        ] + salary["source_ids"]
        derived = {"tool": "estimate_margin", "call_id": self.ctx.current_call_id()}
        claims = [
            make_claim(
                f"C-FIN-{role_id}-margin_pct-{name}",
                "financial",
                role_id,
                "margin_pct",
                result["margin_pct"],
                f"{label}: indicative margin {fmt_num(result['margin_pct'])}% in scenario '{name}' "
                f"(rate €{fmt_num(inputs['rate_eur_h'], 2)}/h, "
                f"utilisation {fmt_num(round(inputs['utilisation'] * 100, 1))}%, "
                f"salary €{fmt_num(salary['value'])}; {salary['source']}).",
                src,
                derived,
                label="indicative/assumption",
                inputs=inputs,
            )
        ]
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
        return claims


def financial_for_role(ctx: RunContext, role_id: str) -> dict:
    """Scenarios for one role. Uses deterministic classification only, so the parallel branch is reproducible."""
    return RoleFinancials(ctx, role_id).compute()
