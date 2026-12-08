"""Data providers with fallback live -> cache -> mock, so the demo works without a network."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from .config import CACHE_DIR, load_json
from .context import RunContext
from .taxonomy import keyword_regex


class SourceUnavailable(Exception):
    pass


def _mock_dataset(kind: str) -> list[dict]:
    return load_json("mock_vacancies.json" if kind == "vacancies" else "mock_tenders.json")["records"]


def _search_mock(ctx: RunContext, kind: str, query: str, region: str, n: int, page: int) -> tuple[list[dict], int]:
    tax = ctx.taxonomy
    q = (query or "").strip().lower()
    records = _mock_dataset(kind)
    role = tax.role_for_query(q)
    if kind == "tenders" and re.fullmatch(r"\d{8}(-\d)?", q):  # CPV code (prefix match)
        prefix = q[:8].rstrip("0")
        hits = [(0, r["id"], r) for r in records if (r.get("cpv") or "").startswith(prefix)]
    elif q in ("", "*", "alles", "all"):  # "alles" (Dutch) is kept as an alias
        hits = [(0, r["id"], r) for r in records]
    elif role:
        hits = [(-rank, r["id"], r) for r in records if (rank := tax.title_match_rank(r["title"], role))]
    else:
        rx = keyword_regex(q)
        hits = [
            (0, r["id"], r)
            for r in records
            if rx.search(r["title"].lower()) or rx.search((r.get("description") or "").lower())
        ]
    if region and region.strip().lower() not in ("nederland", "nl", "netherlands"):
        hits = [h for h in hits if region.strip().lower() in (h[2].get("location") or "").lower()]
    hits.sort(key=lambda h: (h[0], h[1]))  # relevance first, then a stable order
    start = (page - 1) * n
    return [copy.deepcopy(h[2]) for h in hits[start : start + n]], len(hits)


def _cache_file(kind: str, query: str, region: str, n: int, page: int) -> Path:
    key = json.dumps([kind, (query or "").lower().strip(), (region or "").lower().strip(), n, page])
    return CACHE_DIR / f"{kind}_{hashlib.sha1(key.encode()).hexdigest()[:16]}.json"


def _read_cache(path: Path) -> tuple[list[dict], int | None] | None:
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        payload = json.load(f)
    return payload["records"], payload.get("total_available")


def _write_cache(path: Path, records: list[dict], total: int | None, params: dict):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "params": params,
                "total_available": total,
                "records": records,
            },
            f,
            ensure_ascii=False,
            indent=1,
        )


def adzuna_search(query: str, region: str, n: int, page: int) -> tuple[list[dict], int | None]:
    """Adzuna job search for NL. NOT VERIFIED against a live account: field names follow the public docs."""
    app_id, app_key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
    if not (app_id and app_key):
        raise SourceUnavailable("no ADZUNA_APP_ID/ADZUNA_APP_KEY in .env")
    import requests

    params = {
        "app_id": app_id,
        "app_key": app_key,
        "what": query,
        "results_per_page": n,
        "content-type": "application/json",
    }
    if region and region.strip().lower() not in ("nederland", "nl", "netherlands"):
        params["where"] = region
    resp = requests.get(f"https://api.adzuna.com/v1/api/jobs/nl/search/{page}", params=params, timeout=15)
    resp.raise_for_status()
    body = resp.json()
    out = []
    for item in body.get("results", []):
        predicted = str(item.get("salary_is_predicted", "0")) == "1"  # predicted salaries are not evidence
        out.append(
            {
                "id": f"V-AZ-{item.get('id')}",
                "title": item.get("title", ""),
                "company": (item.get("company") or {}).get("display_name", ""),
                "location": (item.get("location") or {}).get("display_name", ""),
                "posted": (item.get("created") or "")[:10],
                "description": item.get("description", ""),
                "salary_min": None if predicted else item.get("salary_min"),
                "salary_max": None if predicted else item.get("salary_max"),
                "contract": item.get("contract_type"),
                "url": item.get("redirect_url"),
                "source": "adzuna",
                "synthetic": False,
            }
        )
    return out, body.get("count")


def _search_live(kind: str, query: str, region: str, n: int, page: int):
    if kind == "vacancies":
        records, total = adzuna_search(query, region, n, page)
        return records, total, "adzuna"
    raise SourceUnavailable(
        "TenderNed integration not implemented (API access and terms not verified; see check_sources.py)"
    )


def fetch(ctx: RunContext, kind: str, query: str, region: str, n: int, page: int, source: str):
    """Fetch with fallback live -> cache -> mock. Returns (records, data_source, warnings, total_available)."""
    if ctx.faults.get("empty_api"):
        return [], "fault-injection", ["Empty API response (simulated fault)."], 0
    chain = {"mock": ["mock"], "cache": ["cache", "mock"], "live": ["live", "cache", "mock"]}[ctx.data_mode]
    if source in ("adzuna", "tenderned"):
        chain = [s for s in chain if s == "live"]
    elif source in ("mock", "cache"):
        chain = [s for s in chain if s == source]
    if not chain:
        return [], "none", [f"Source '{source}' is not allowed in data mode '{ctx.data_mode}'."], None
    warnings = []
    cache_path = _cache_file(kind, query, region, n, page)
    for step in chain:
        try:
            if step == "mock":
                records, total = _search_mock(ctx, kind, query, region, n, page)
                return records, "mock", warnings, total
            if step == "cache":
                cached = _read_cache(cache_path)
                if cached is not None:
                    return cached[0], "cache", warnings, cached[1]
                warnings.append("No cache for this search query.")
            if step == "live":
                records, total, name = _search_live(kind, query, region, n, page)
                _write_cache(
                    cache_path,
                    records,
                    total,
                    {"kind": kind, "query": query, "region": region, "n": n, "page": page, "source": name},
                )
                return records, name, warnings, total
        except SourceUnavailable as exc:
            warnings.append(f"{step}: {exc}")
        except Exception as exc:
            warnings.append(f"{step} failed: {type(exc).__name__}: {exc}")
    return [], "none", warnings, None
