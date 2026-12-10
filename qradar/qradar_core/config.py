"""Paths, constants and access to the JSON data files every run needs (taxonomy, assumptions)."""

from __future__ import annotations

import copy
import json
import threading
from pathlib import Path

QRADAR_DIR = Path(__file__).resolve().parents[1]  # the scenario root: the folder that holds qradar_core/
DATA_DIR = QRADAR_DIR / "data"
CACHE_DIR = DATA_DIR / "cache"
DATASETS = ("vacancies", "tenders")
DATASET_PREFIX = {"vacancies": "VAC", "tenders": "TND"}
DATASET_LABEL = {"vacancies": "vacancies", "tenders": "contract-staff tenders"}
KNOWN_SOURCES = ("auto", "mock", "cache", "adzuna", "tenderned")
DATA_MODES = ("mock", "cache", "live")
ALLOWED_ACTIONS = ("hire", "upskill", "monitor", "no_advice")
SALARY_BOUNDS = (20000, 300000)  # EUR/yr; values outside are rejected as implausible
RATE_BOUNDS = (30, 300)  # EUR/h


class JsonStore:
    """Reads the JSON files in a data folder once and keeps them (thread-safe)."""

    def __init__(self, directory: Path):
        self._directory = directory
        self._cache: dict[str, dict] = {}
        self._lock = threading.Lock()

    def load(self, name: str) -> dict:
        with self._lock:
            if name not in self._cache:
                with open(self._directory / name, encoding="utf-8") as f:
                    self._cache[name] = json.load(f)
            return self._cache[name]


class Assumptions:
    """The assumptions file: private editable copies and the flat map of numeric assumptions by source ID."""

    def __init__(self, store: JsonStore):
        self._store = store

    def load(self) -> dict:
        """A private, editable copy of assumptions.json (the dashboard sliders edit this copy)."""
        return copy.deepcopy(self._store.load("assumptions.json"))

    @staticmethod
    def flatten(assumptions: dict) -> dict[str, float]:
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


_DATA = JsonStore(DATA_DIR)
_ASSUMPTIONS = Assumptions(_DATA)
load_json = _DATA.load
load_assumptions = _ASSUMPTIONS.load
flatten_assumptions = Assumptions.flatten
