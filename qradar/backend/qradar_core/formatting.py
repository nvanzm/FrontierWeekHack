"""English number formatting shared by the agents, the report, the dashboard and the workflow."""

from __future__ import annotations


def fmt_num(value, decimals: int = 1) -> str:
    """English number formatting: 1234.5 -> '1,234.5'; 30.0 -> '30'."""
    if value is None:
        return "n/a"
    if float(value).is_integer():
        return f"{int(value):,}"
    return f"{value:,.{decimals}f}"


def fmt_growth(growth_pct, missing: str = "insufficient data") -> str:
    """'+55.5%' or '-34.2%'; `missing` when there is not enough data for a trend (growth_pct is None)."""
    if growth_pct is None:
        return missing
    return f"{'+' if growth_pct > 0 else ''}{fmt_num(growth_pct)}%"
