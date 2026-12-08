"""
Coercion helpers for values whose type we do not control: LLM output and tool arguments.

LLM output can be valid JSON and still have the wrong shape (a string where an object belongs, null instead of
text, "false" as a string, an object inside a list of IDs). These helpers turn such values into the shape the
code expects, so one bad answer is rejected visibly instead of crashing a run. They are the only place where this
logic lives; agent_output.py builds the per-agent contracts on top of them.
"""

from __future__ import annotations

import json
import math


def as_list(value) -> list:
    """null, "" and 0 become [], a single item becomes a one-item list: never iterate a value that may be a string."""
    if not value:
        return []
    return list(value) if isinstance(value, (list, tuple)) else [value]


def as_bool(value) -> bool:
    """LLMs sometimes return "false" as a string, and bool("false") is True."""
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "yes", "ja")  # "ja" (Dutch yes) kept as a harmless alias


def as_text(value) -> str:
    """null becomes "", a list is joined with spaces, an object becomes JSON, anything else a string."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        return " ".join(t for t in map(as_text, value) if t)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, default=str)
    return str(value)


def as_int(value, default: int = 0) -> int:
    """An integer from a number or a numeric string; `default` for anything else (also NaN and Infinity)."""
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError:
            return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    try:
        return int(value)
    except (ValueError, OverflowError):  # json.loads accepts NaN and Infinity
        return default


def finite_number(value) -> float | None:
    """value as a float if it is a real, finite number; None for bools, text, NaN, infinity, etc."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:  # an int too large for a float
        return None
    return number if math.isfinite(number) else None


def dict_list(value) -> list[dict]:
    """A single object becomes a one-item list; items that are not objects are dropped."""
    return [v for v in as_list(value) if isinstance(v, dict)]


def text_list(value) -> list[str]:
    """A list of non-empty texts."""
    return [t for t in map(as_text, as_list(value)) if t]


def id_list(value) -> list[str]:
    """Only real, non-empty strings: numbers, objects and empty strings inside the list are dropped."""
    return [v for v in as_list(value) if isinstance(v, str) and v.strip()]


def ref_list(value) -> list[str]:
    """
    References (claim IDs, source IDs). Everything becomes a string, so a wrong reference stays visible and the
    post-check rejects it as unknown, instead of being dropped silently and the rest accepted.
    """
    out = []
    for item in as_list(value):
        text = item.strip() if isinstance(item, str) else as_text(item).strip()
        if text:
            out.append(text)
    return out


def opt_id(value) -> str | None:
    """A non-empty string, else None."""
    return value if isinstance(value, str) and value.strip() else None


def ident(value) -> str:
    """An identifier (agent, action, dataset, role): a string or nothing. A list or object is NOT coerced, so a
    wrong-shaped identifier never turns into a valid-looking one."""
    return value.strip() if isinstance(value, str) else ""


def as_raw_text(value) -> str | None:
    """A wrong-shaped value kept visible as JSON text, so it can be scored as a wrong answer. None stays None."""
    if value is None or isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, default=str)
