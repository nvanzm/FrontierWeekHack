"""
Challenge 1: Build Agents — data source feasibility check.

Tests per source whether usable Dutch IT data comes back. Without --live NO external call is made:
the script only checks configuration and the offline fallback dataset.

Usage (from the qradar folder):
    python challenge-1-build/check_sources.py           # dry run (no network)
    python challenge-1-build/check_sources.py --live    # calls Adzuna with YOUR keys from .env (costs quota)
    python challenge-1-build/check_sources.py --live --tenderned-url "<url from the TenderNed documentation>"

Writes data/source_check.json. Everything marked "NOT VERIFIED" must be checked by a human
(API terms, coverage, rate limits) before the source is used in a demo or pitch.
"""

import argparse
import json
import os
import statistics
from datetime import datetime, timezone
from pathlib import Path

from qradar_core import env

env.load_environment()
import qradar_core as T


class SourceChecker:
    """Checks per source whether usable Dutch IT data comes back. Without `live` no external call is made."""

    TEST_QUERIES = ["data engineer", "java developer", "ai engineer"]

    def __init__(self, live: bool, tenderned_url: str | None = None):
        self._live = live
        self._tenderned_url = tenderned_url

    def check_all(self) -> list[dict]:
        return [self.check_mock(), self.check_adzuna(), self.check_tenderned(),
                {"source": "CBS / UWV", "status": "OUT OF MVP SCOPE",
                 "detail": "Macro context only (shortage indicators), not a core input. Not implemented."},
                {"source": "Public contract-staffing platforms", "status": "OUT OF MVP SCOPE",
                 "detail": "Only with a permitted API or open dataset; no scraping. Not implemented."},
                {"source": "Internal Qualogy data", "status": "NOT USED",
                 "detail": "Not assumed; the assumptions in data/assumptions.json are labelled placeholders."}]

    @staticmethod
    def check_mock() -> dict:
        out = {}
        for name in ("mock_vacancies.json", "mock_tenders.json"):
            records = T.load_json(name)["records"]
            out[name] = {"records": len(records), "with_salary": sum(1 for r in records if r.get("salary_min")),
                         "date_range": [min(r["posted"] for r in records), max(r["posted"] for r in records)]}
        return {"source": "mock (synthetic)", "status": "OK", "detail": out,
                "note": "Offline fallback; fictional data, only for demo and evaluation."}

    def check_adzuna(self) -> dict:
        app_id, app_key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
        base = {"source": "Adzuna API (NL)", "terms": "NOT VERIFIED — read the Adzuna API terms yourself"}
        if not (app_id and app_key):
            return {**base, "status": "NOT TESTED", "detail": "No ADZUNA_APP_ID/ADZUNA_APP_KEY in .env."}
        if not self._live:
            return {**base, "status": "READY TO TEST", "detail": "Keys found; run with --live to test."}
        results = {query: self._adzuna_query(query) for query in self.TEST_QUERIES}
        usable = [q for q, r in results.items() if r.get("returned", 0) >= 20]
        status = "OK" if len(usable) == len(self.TEST_QUERIES) else ("PARTIAL" if usable else "FAILED")
        return {**base, "status": status, "detail": results,
                "note": "Judge for yourself: is there enough history for trends (date range), are salaries real or "
                        "predicted, and is the description long enough for skills?"}

    @staticmethod
    def _adzuna_query(query: str) -> dict:
        try:
            records, total = T.adzuna_search(query, "Netherlands", 50, 1)
        except Exception as exc:
            return {"error": f"{type(exc).__name__}: {exc}"}
        dates = sorted(r["posted"] for r in records if r.get("posted"))
        return {
            "total_available": total, "returned": len(records),
            "with_real_salary": sum(1 for r in records if r.get("salary_min")),
            "date_range": [dates[0], dates[-1]] if dates else None,
            "median_description_chars": int(statistics.median([len(r["description"]) for r in records]))
            if records else 0,
            "sample_titles": [r["title"] for r in records[:5]],
        }

    def check_tenderned(self) -> dict:
        base = {"source": "TenderNed (public procurement)",
                "terms": "NOT VERIFIED — check access, API terms and the CPV filter yourself"}
        url = self._tenderned_url or os.getenv("TENDERNED_API_URL")
        if not url:
            return {**base, "status": "NOT TESTED",
                    "detail": "No TENDERNED_API_URL. Find the official TenderNed open-data/API documentation, "
                              "check the terms and put the URL in .env. Until then: mock tenders."}
        if not self._live:
            return {**base, "status": "READY TO TEST", "detail": f"URL set ({url}); run with --live."}
        import requests

        try:
            resp = requests.get(url, timeout=15, headers={"Accept": "application/json"})
            return {**base, "status": "REACHABLE" if resp.ok else "FAILED",
                    "detail": {"http_status": resp.status_code, "content_type": resp.headers.get("content-type"),
                               "bytes": len(resp.content)},
                    "note": "Only reachability tested; the mapping to records (fields, CPV 72*) still has to be built "
                            "in providers._search_live."}
        except Exception as exc:
            return {**base, "status": "FAILED", "detail": f"{type(exc).__name__}: {exc}"}


class SourceCheckCommand:
    """The command line: run the checks, print them and save data/source_check.json."""

    def __init__(self, args: argparse.Namespace):
        self._args = args

    @staticmethod
    def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
        parser = argparse.ArgumentParser(description="Q-Radar data source feasibility check")
        parser.add_argument("--live", action="store_true", help="make real external calls (uses your API keys)")
        parser.add_argument("--tenderned-url", default=None)
        return parser.parse_args(argv)

    def run(self) -> None:
        live = self._args.live
        checks = SourceChecker(live, self._args.tenderned_url).check_all()
        print(f"=== Q-Radar source check ({'LIVE' if live else 'dry run, no network'}) ===")
        for check in checks:
            self._print_check(check)
        out = self._save(checks)
        print(f"\nResult saved to {out}")
        if not live:
            print("Note: this was a dry run. An external API is only called with --live.")

    @staticmethod
    def _print_check(check: dict) -> None:
        print(f"\n[{check['status']}] {check['source']}")
        detail = check["detail"] if isinstance(check["detail"], str) else json.dumps(
            check["detail"], ensure_ascii=False, indent=2)
        print("  " + detail.replace("\n", "\n  "))
        for key in ("terms", "note"):
            if check.get(key):
                print(f"  {key}: {check[key]}")

    def _save(self, checks: list[dict]) -> Path:
        out = T.DATA_DIR / "source_check.json"
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                       "live": self._args.live, "checks": checks}, f, ensure_ascii=False, indent=1)
        return out


def main() -> None:
    env.ensure_utf8_console()
    SourceCheckCommand(SourceCheckCommand.parse_args()).run()


if __name__ == "__main__":
    main()
