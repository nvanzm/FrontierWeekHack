"""Paths, constants and the two data files every run needs: taxonomy and assumptions."""

from __future__ import annotations

import copy
import json
import threading
from pathlib import Path

BUILD_DIR = Path(__file__).resolve().parents[1]  # challenge-1-build/


DATA_DIR = BUILD_DIR / "data"


CACHE_DIR = DATA_DIR / "cache"


DATASETS = ("vacancies", "tenders")


DATASET_PREFIX = {"vacancies": "VAC", "tenders": "TND"}


DATASET_LABEL = {"vacancies": "vacancies", "tenders": "contract-staff tenders"}


KNOWN_SOURCES = ("auto", "mock", "cache", "adzuna", "tenderned")


DATA_MODES = ("mock", "cache", "live")


ALLOWED_ACTIONS = ("hire", "upskill", "monitor", "no_advice")


SALARY_BOUNDS = (20000, 300000)  # EUR/yr; values outside are rejected as implausible


RATE_BOUNDS = (30, 300)  # EUR/h


_JSON_CACHE: dict[str, dict] = {}


_JSON_LOCK = threading.Lock()


def load_json(name: str) -> dict:
    with _JSON_LOCK:
        if name not in _JSON_CACHE:
            with open(DATA_DIR / name, encoding="utf-8") as f:
                _JSON_CACHE[name] = json.load(f)
        return _JSON_CACHE[name]


def load_assumptions() -> dict:
    """A private, editable copy of assumptions.json (the dashboard sliders edit this copy)."""
    return copy.deepcopy(load_json("assumptions.json"))


def flatten_assumptions(assumptions: dict) -> dict[str, float]:
    """Map every numeric assumption to its source ID, e.g. A-roles.ai_engineer.rate_eur_h."""
    out: dict[str, float] = {}

    def walk(prefix: str, node):
        if isinstance(node, dict):
            for key, value in node.items():
                if not key.startswith("_"):
                    walk(f"{prefix}.{key}" if prefix else key, value)
        elif isinstance(node, (int, float)) and not isinstance(node, bool):
            out[f"A-{prefix}"] = node

    walk("", {k: v for k, v in assumptions.items() if k in ("global", "scenarios", "roles", "rules", "analysis")})
    return out
