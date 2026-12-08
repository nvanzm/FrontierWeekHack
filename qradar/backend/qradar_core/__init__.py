"""
qradar_core: the deterministic core of Q-Radar. No Azure, no LLM.

Everything a number in a report comes from lives here: data collection (with cache and offline fallback),
ingest hygiene, de-duplication, classification, demand statistics, margin scenarios, the number guard and the
validation. The agents (agents.py) only decide which tool to call and write text that must cite claims.

Layers, from the bottom up (a module only imports from the ones above it in this list):
    config, shapes, formatting, telemetry       constants, paths and tiny helpers
    taxonomy, hygiene, dedupe, classification   the data model rules
    context                                     RunContext: all state of one run
    providers, stats, financial                 data in, numbers out
    numguard, validation                        checks on claims and on LLM text
    toolbox                                     the tools the agents call, their registry and JSON schemas

This module exposes what the scripts and tests use (`import qradar_core as T`). Everything else is imported from
its own module, for example `from qradar_core.shapes import as_text`.
"""

from .classification import classify_record
from .config import DATA_DIR, DATASET_LABEL, DATASETS, SALARY_BOUNDS, load_assumptions, load_json
from .context import RunContext
from .dedupe import dedupe_records
from .financial import base_scenario, estimate_margin
from .formatting import fmt_growth, fmt_num
from .hygiene import ingest_record, record_weight, strip_pii
from .numguard import allowed_numbers, ungrounded_numbers
from .providers import adzuna_search
from .stats import build_claims, demand_stats
from .taxonomy import get_taxonomy
from .toolbox import TOOL_FUNCTIONS, TOOL_SCHEMAS, parse_dataset
from .validation import SourceRegistry, same_value, validate_advice, validate_layer1

__all__ = [
    "DATASETS",
    "DATASET_LABEL",
    "DATA_DIR",
    "SALARY_BOUNDS",
    "TOOL_FUNCTIONS",
    "TOOL_SCHEMAS",
    "RunContext",
    "SourceRegistry",
    "adzuna_search",
    "allowed_numbers",
    "base_scenario",
    "build_claims",
    "classify_record",
    "dedupe_records",
    "demand_stats",
    "estimate_margin",
    "fmt_growth",
    "fmt_num",
    "get_taxonomy",
    "ingest_record",
    "load_assumptions",
    "load_json",
    "parse_dataset",
    "record_weight",
    "same_value",
    "strip_pii",
    "ungrounded_numbers",
    "validate_advice",
    "validate_layer1",
]
