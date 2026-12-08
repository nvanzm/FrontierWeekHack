"""pandas demand statistics (vacancies and tenders are always separate) and the claims built from them."""

from __future__ import annotations

import math
from collections import Counter

from .config import DATASET_LABEL, DATASET_PREFIX
from .context import RunContext
from .formatting import fmt_num
from .hygiene import record_weight


def _growth(recent: float, older: float, t_recent: float, t_older: float):
    """Change in share between the two halves of the window, with an approximate 95% CI (log ratio)."""
    rr = (recent / t_recent) / (older / t_older)
    se = math.sqrt(max(1 / recent - 1 / t_recent + 1 / older - 1 / t_older, 0.0))
    lo, hi = math.exp(math.log(rr) - 1.96 * se), math.exp(math.log(rr) + 1.96 * se)
    return round((rr - 1) * 100, 1), round((lo - 1) * 100, 1), round((hi - 1) * 100, 1)


def demand_stats(ctx: RunContext, kind: str) -> dict:
    """Compute demand statistics for one dataset. Pure function of the run store (+ assumptions)."""
    import pandas as pd

    a, an, tax = ctx.assumptions, ctx.analysis, ctx.taxonomy
    n_min, min_half = int(an["min_trend_n"]), float(an["min_half_n"])
    prefix = DATASET_PREFIX[kind]
    unique, dups, conflicts = ctx.unique(kind)
    excluded, methods = Counter(), Counter()
    rows, skill_rows, unclassified, sources = [], [], [], Counter()
    for rec in unique:
        flags = rec["flags"]
        if flags.get("injection_suspected"):
            excluded["prompt-injection"] += 1
            continue
        if flags.get("bad_date"):
            excluded["no date"] += 1
            continue
        weight = record_weight(rec, a)
        if weight <= 0:
            excluded["evergreen"] += 1
            continue
        cls = ctx.classification(rec)
        methods[cls["method"]] += 1
        sources[rec["source"]] += 1
        if cls["role"] is None:
            unclassified.append(rec["id"])
            continue
        rows.append({"id": rec["id"], "role": cls["role"], "posted": rec["posted"], "w": weight})
        for skill in cls["skills_counted"]:
            skill_rows.append({"id": rec["id"], "skill": skill, "posted": rec["posted"], "w": weight})

    total = len(ctx.store[kind])
    base = {
        "dataset": kind,
        "dataset_label": DATASET_LABEL[kind],
        "min_trend_n": n_min,
        "n_input": total,
        "n_unique": len(unique),
        "n_duplicates": len(dups),
        "duplicate_ratio_pct": round(len(dups) / total * 100, 1) if total else 0.0,
        "n_conflicts": len(conflicts),
        "conflicts": conflicts,
        "excluded": dict(excluded),
        "n_included": len(rows) + len(unclassified),
        "n_classified": len(rows),
        "n_unclassified": len(unclassified),
        "unclassified_ids": unclassified[:20],
        "classification_methods": dict(methods),
        "data_sources": dict(sources),
        "ingest_flags": dict(ctx.ingest_stats[kind]),
    }
    df = pd.DataFrame(rows, columns=["id", "role", "posted", "w"])
    if df.empty:
        return {
            **base,
            "window": None,
            "total_weight": 0.0,
            "roles": [],
            "skills": [],
            "growth": {"t_older": 0, "t_recent": 0},
            "bias_notes": ["No usable data: insufficient data."],
        }

    df["posted"] = pd.to_datetime(df["posted"])
    start, end = df["posted"].min(), df["posted"].max()
    mid = start + (end - start) / 2
    df["recent"] = df["posted"] > mid
    t_all = float(df["w"].sum())
    t_old = float(df.loc[~df["recent"], "w"].sum())
    t_rec = float(df.loc[df["recent"], "w"].sum())

    def describe(group: pd.DataFrame, stat_id: str, max_eff: float):
        n_eff = round(float(group["w"].sum()), 1)
        older = float(group.loc[~group["recent"], "w"].sum())
        recent = float(group.loc[group["recent"], "w"].sum())
        share = n_eff / t_all if t_all else 0.0
        row = {
            "stat_id": stat_id,
            "n": int(len(group)),
            "n_eff": n_eff,
            "share_pct": round(share * 100, 1),
            "ci95_pp": round(1.96 * math.sqrt(share * (1 - share) / t_all) * 100, 1) if t_all else None,
            "demand_index": round(n_eff / max_eff * 100, 1) if max_eff else 0.0,
            "n_older": round(older, 1),
            "n_recent": round(recent, 1),
            "growth_pct": None,
            "growth_ci95": None,
            "growth_significant": None,
            "growth_status": "insufficient data",
            "sample_ids": sorted(group["id"].tolist())[:5],
        }
        if n_eff >= n_min and older >= min_half and recent >= min_half and t_old > 0 and t_rec > 0:
            g, lo, hi = _growth(recent, older, t_rec, t_old)
            row.update(
                growth_pct=g, growth_ci95=[lo, hi], growth_significant=bool(lo > 0 or hi < 0), growth_status="ok"
            )
        row["uncertainty"] = "high" if n_eff < n_min else ("medium" if n_eff < 2 * n_min else "low")
        return row

    max_role = float(df.groupby("role")["w"].sum().max())
    roles_out = []
    for rid, role in tax.roles.items():
        group = df[df["role"] == rid]
        row = describe(group, f"S-{prefix}-role.{rid}", max_role)
        roles_out.append({"role_id": rid, "label": role["label"], **row})
    roles_out.sort(key=lambda r: -r["n_eff"])

    skills_out = []
    sdf = pd.DataFrame(skill_rows, columns=["id", "skill", "posted", "w"])
    if not sdf.empty:
        sdf["posted"] = pd.to_datetime(sdf["posted"])
        sdf["recent"] = sdf["posted"] > mid
        max_skill = float(sdf.groupby("skill")["w"].sum().max())
        for sid, group in sdf.groupby("skill"):
            row = describe(group, f"S-{prefix}-skill.{sid}", max_skill)
            row["share_pct"] = round(float(group["w"].sum()) / t_all * 100, 1)  # % of records mentioning skill
            row["ci95_pp"] = None
            skills_out.append({"skill_id": sid, "label": tax.skill_label(sid), **row})
        skills_out.sort(key=lambda s: (-s["n_eff"], s["skill_id"]))

    ing = ctx.ingest_stats[kind]
    dl = DATASET_LABEL[kind]
    notes = [
        f"{len(dups)} duplicates removed (duplicate ratio {fmt_num(base['duplicate_ratio_pct'])}%); "
        "reposts by recruiters under a different company name are not always recognised.",
        "Growth = change in share between the first and second half of the period (not absolute growth); "
        f"only shown for weighted n ≥ {n_min}.",
        f"{len(unclassified)} {dl} could not be classified and are not counted.",
    ]
    if kind == "vacancies":
        notes = [
            "Vacancies ≠ market demand: one vacancy can mean several positions or no real demand at all."
        ] + notes
        notes.append(
            f"{excluded.get('evergreen', 0)} evergreen vacancies excluded; recruiter vacancies count "
            f"for {fmt_num(a['global']['recruiter_weight'])}; skill listings with more than "
            f"{an['max_skills_per_record']} skills do not count towards skills."
        )
    else:
        notes.append("Contract-staff tenders in this source are public procurements only; private contract staffing is missing.")
    if ing.get("injection_suspected"):
        notes.append(f"{ing['injection_suspected']} record(s) with suspected instructions (prompt injection) excluded.")
    if ing.get("records_with_pii"):
        notes.append(f"Personal data removed from {ing['records_with_pii']} record(s) (GDPR).")

    return {
        **base,
        "window": {"start": start.date().isoformat(), "mid": mid.date().isoformat(), "end": end.date().isoformat()},
        "total_weight": round(t_all, 1),
        "roles": roles_out,
        "skills": skills_out,
        "growth": {
            "method": "change in share between period halves (log-ratio 95% CI)",
            "t_older": round(t_old, 1),
            "t_recent": round(t_rec, 1),
        },
        "bias_notes": notes,
    }


def make_claim(claim_id, dataset, subject, metric, value, text, source_ids, derived_by, status="ok", **extra) -> dict:
    return {
        "claim_id": claim_id,
        "dataset": dataset,
        "subject": subject,
        "metric": metric,
        "value": value,
        "status": status,
        "text": text,
        "source_ids": list(source_ids),
        "derived_by": derived_by,
        **extra,
    }


def build_claims(stats: dict, call_id: str | None = None) -> list[dict]:
    """Turn demand statistics into claims. Every claim carries source IDs (stat + sample records)."""
    kind = stats["dataset"]
    prefix, label_ds, n_min = DATASET_PREFIX[kind], DATASET_LABEL[kind], stats["min_trend_n"]
    derived = {"tool": "compute_demand_stats", "call_id": call_id}
    claims = []
    for r in stats["roles"]:
        if r["n"] == 0:
            continue
        rid, lbl = r["role_id"], r["label"]
        src = [r["stat_id"]] + r["sample_ids"][:3]
        claims.append(
            make_claim(
                f"C-{prefix}-{rid}-count",
                kind,
                rid,
                "n_eff",
                r["n_eff"],
                f"{lbl}: {fmt_num(r['n_eff'])} {label_ds} (weighted, after de-duplication; n={r['n']}).",
                src,
                derived,
                n=r["n"],
                uncertainty=r["uncertainty"],
            )
        )
        claims.append(
            make_claim(
                f"C-{prefix}-{rid}-index",
                kind,
                rid,
                "demand_index",
                r["demand_index"],
                f"{lbl}: demand index {fmt_num(r['demand_index'])} (100 = most in-demand role in {label_ds}).",
                src,
                derived,
                uncertainty=r["uncertainty"],
            )
        )
        if r["growth_status"] == "ok":
            lo, hi = r["growth_ci95"]
            sign = "+" if r["growth_pct"] > 0 else ""
            claims.append(
                make_claim(
                    f"C-{prefix}-{rid}-growth",
                    kind,
                    rid,
                    "growth_pct",
                    r["growth_pct"],
                    f"{lbl}: share of {label_ds} changed {sign}{fmt_num(r['growth_pct'])}% "
                    f"(95% CI {fmt_num(lo)}% to {fmt_num(hi)}%) between the two period halves.",
                    src,
                    derived,
                    ci95=[lo, hi],
                    significant=r["growth_significant"],
                    n=r["n"],
                )
            )
        else:
            claims.append(
                make_claim(
                    f"C-{prefix}-{rid}-growth",
                    kind,
                    rid,
                    "growth_pct",
                    None,
                    f"{lbl}: growth in {label_ds}: insufficient data (weighted n={fmt_num(r['n_eff'])}, minimum {n_min}).",
                    src,
                    derived,
                    status="insufficient data",
                    n=r["n"],
                )
            )
    for s in stats["skills"][:10]:
        claims.append(
            make_claim(
                f"C-{prefix}-skill.{s['skill_id']}-count",
                kind,
                s["skill_id"],
                "n_eff",
                s["n_eff"],
                f"Skill {s['label']}: mentioned in {fmt_num(s['n_eff'])} {label_ds} (weighted).",
                [s["stat_id"]] + s["sample_ids"][:2],
                derived,
                n=s["n"],
            )
        )
    return claims
