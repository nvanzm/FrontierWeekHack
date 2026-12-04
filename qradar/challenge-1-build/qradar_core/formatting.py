"""Dutch number formatting shared by the agents, the report, the dashboard and the workflow."""

from __future__ import annotations


def fmt_nl(value, decimals: int = 1) -> str:
    """Dutch number formatting: 1234.5 -> '1.234,5'; 30.0 -> '30'."""
    if value is None:
        return "n.v.t."
    if float(value).is_integer():
        return f"{int(value):,}".replace(",", ".")
    text = f"{value:,.{decimals}f}"
    return text.replace(",", "§").replace(".", ",").replace("§", ".")


def fmt_growth(growth_pct, missing: str = "onvoldoende data") -> str:
    """'+55,5%' or '-34,2%'; `missing` when there is not enough data for a trend (growth_pct is None)."""
    if growth_pct is None:
        return missing
    return f"{'+' if growth_pct > 0 else ''}{fmt_nl(growth_pct)}%"
