"""
Step 1 — data source feasibility check (Q-Radar).

Tests per source whether usable Dutch IT data comes back. Without --live NO external call is made:
the script only checks configuration and the offline fallback dataset.

Usage:
    python check_sources.py                       # dry run (no network)
    python check_sources.py --live                # calls Adzuna with YOUR keys from .env (costs quota)
    python check_sources.py --live --tenderned-url "<url from the official TenderNed documentation>"

Writes data/source_check.json. Everything marked "niet geverifieerd" must be checked by a human
(API terms, coverage, rate limits) before the source is used in a demo or pitch.
"""

import argparse
import json
import os
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv


def _find_repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / ".env").exists():
            return parent
    return Path(__file__).resolve().parents[2]


load_dotenv(_find_repo_root() / ".env")
import tools as T  # noqa: E402

TEST_QUERIES = ["data engineer", "java developer", "ai engineer"]


def check_mock() -> dict:
    out = {}
    for name in ("mock_vacancies.json", "mock_tenders.json"):
        records = T.load_json(name)["records"]
        out[name] = {"records": len(records), "with_salary": sum(1 for r in records if r.get("salary_min")),
                     "date_range": [min(r["posted"] for r in records), max(r["posted"] for r in records)]}
    return {"source": "mock (synthetisch)", "status": "OK", "detail": out,
            "note": "Offline-fallback; fictieve data, alleen voor demo en evaluatie."}


def check_adzuna(live: bool) -> dict:
    app_id, app_key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
    base = {"source": "Adzuna API (NL)", "terms": "NIET GEVERIFIEERD — lees de Adzuna API-voorwaarden zelf na"}
    if not (app_id and app_key):
        return {**base, "status": "NIET GETEST", "detail": "Geen ADZUNA_APP_ID/ADZUNA_APP_KEY in .env."}
    if not live:
        return {**base, "status": "KLAAR VOOR TEST", "detail": "Sleutels gevonden; draai met --live om te testen."}
    results = {}
    for query in TEST_QUERIES:
        try:
            records, total = T._adzuna_search(query, "Nederland", 50, 1)
        except Exception as exc:
            results[query] = {"error": f"{type(exc).__name__}: {exc}"}
            continue
        dates = sorted(r["posted"] for r in records if r.get("posted"))
        results[query] = {
            "total_available": total, "returned": len(records),
            "with_real_salary": sum(1 for r in records if r.get("salary_min")),
            "date_range": [dates[0], dates[-1]] if dates else None,
            "median_description_chars": int(statistics.median([len(r["description"]) for r in records]))
            if records else 0,
            "sample_titles": [r["title"] for r in records[:5]],
        }
    usable = [q for q, r in results.items() if r.get("returned", 0) >= 20]
    status = "OK" if len(usable) == len(TEST_QUERIES) else ("DEELS" if usable else "MISLUKT")
    return {**base, "status": status, "detail": results,
            "note": "Beoordeel zelf: is er genoeg historie voor trends (datumbereik), zijn salarissen echt of "
                    "voorspeld, en is de beschrijving lang genoeg voor skills?"}


def check_tenderned(live: bool, url: str | None) -> dict:
    base = {"source": "TenderNed (publieke aanbestedingen)",
            "terms": "NIET GEVERIFIEERD — toegang, API-voorwaarden en CPV-filter zelf controleren"}
    url = url or os.getenv("TENDERNED_API_URL")
    if not url:
        return {**base, "status": "NIET GETEST",
                "detail": "Geen TENDERNED_API_URL. Zoek de officiële open-data/API-documentatie van TenderNed op, "
                          "controleer de voorwaarden en vul de URL in .env in. Tot die tijd: mock-inhuuropdrachten."}
    if not live:
        return {**base, "status": "KLAAR VOOR TEST", "detail": f"URL ingesteld ({url}); draai met --live."}
    import requests

    try:
        resp = requests.get(url, timeout=15, headers={"Accept": "application/json"})
        return {**base, "status": "BEREIKBAAR" if resp.ok else "MISLUKT",
                "detail": {"http_status": resp.status_code, "content_type": resp.headers.get("content-type"),
                           "bytes": len(resp.content)},
                "note": "Alleen bereikbaarheid getest; de koppeling naar records (velden, CPV 72*) moet nog gebouwd "
                        "worden in tools._search_live."}
    except Exception as exc:
        return {**base, "status": "MISLUKT", "detail": f"{type(exc).__name__}: {exc}"}


def main():
    T.ensure_utf8_console()
    parser = argparse.ArgumentParser(description="Q-Radar data source feasibility check")
    parser.add_argument("--live", action="store_true", help="make real external calls (uses your API keys)")
    parser.add_argument("--tenderned-url", default=None)
    args = parser.parse_args()

    checks = [check_mock(), check_adzuna(args.live), check_tenderned(args.live, args.tenderned_url),
              {"source": "CBS / UWV", "status": "BUITEN MVP",
               "detail": "Alleen macro-context (krapte-indicatoren), geen kerninput. Niet geïmplementeerd."},
              {"source": "Openbare inhuurplatforms", "status": "BUITEN MVP",
               "detail": "Alleen met toegestane API of open dataset; geen scraping. Niet geïmplementeerd."},
              {"source": "Interne Qualogy-data", "status": "NIET GEBRUIKT",
               "detail": "Niet aangenomen; aannames in data/assumptions.json zijn gelabelde placeholders."}]
    print(f"=== Q-Radar bronnencheck ({'LIVE' if args.live else 'droog, geen netwerk'}) ===")
    for c in checks:
        print(f"\n[{c['status']}] {c['source']}")
        detail = c["detail"] if isinstance(c["detail"], str) else json.dumps(c["detail"], ensure_ascii=False, indent=2)
        print("  " + detail.replace("\n", "\n  "))
        for key in ("terms", "note"):
            if c.get(key):
                print(f"  {key}: {c[key]}")
    out = T.DATA_DIR / "source_check.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "live": args.live,
                   "checks": checks}, f, ensure_ascii=False, indent=1)
    print(f"\nResultaat opgeslagen in {out}")
    if not args.live:
        print("Let op: dit was een droge run. Pas met --live wordt een externe API aangeroepen.")
    sys.exit(0)


if __name__ == "__main__":
    main()
