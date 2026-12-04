"""Scenario and stress simulations.

Impact is estimated from each holding's beta (market scenarios), its sector
(sector scenarios) and duration-like sensitivity for debt (rate scenarios).
Results are *estimates* and are labelled as such by the API.
"""
from __future__ import annotations

from dataclasses import dataclass

DEFAULT_BETA = 1.0
RATE_SENSITIVITY = {  # approximate % value change per +1% rate move
    "debt": -3.5,
    "equity": -1.5,
    "etf": -1.5,
    "mutual_fund": -1.8,
    "gold": 0.5,
    "cash": 0.0,
}
RATE_SENSITIVE_SECTORS = {"Banking": -2.0, "Financial Services": -2.0, "Real Estate": -3.0, "Automobile": -1.5}


@dataclass(frozen=True)
class ScenarioPosition:
    symbol: str
    name: str
    value: float
    asset_class: str
    sector: str | None
    beta: float | None


PRESETS = {
    "market_crash_10": {"type": "market", "shock_pct": -10, "label": "Market falls 10%"},
    "market_crash_20": {"type": "market", "shock_pct": -20, "label": "Market falls 20%"},
    "market_crash_30": {"type": "market", "shock_pct": -30, "label": "Market falls 30% (2020-style)"},
    "market_rally_15": {"type": "market", "shock_pct": 15, "label": "Market rallies 15%"},
    "rate_hike_100": {"type": "rates", "shock_bps": 100, "label": "Interest rates +100 bps"},
    "rate_cut_50": {"type": "rates", "shock_bps": -50, "label": "Interest rates -50 bps"},
    "it_sector_down_25": {"type": "sector", "sector": "Information Technology", "shock_pct": -25, "label": "IT sector falls 25%"},
    "banking_down_20": {"type": "sector", "sector": "Banking", "shock_pct": -20, "label": "Banking falls 20%"},
}


def run_scenario(positions: list[ScenarioPosition], scenario: dict) -> dict:
    total = sum(p.value for p in positions)
    rows = []
    for p in positions:
        pct = 0.0
        kind = scenario.get("type")
        if kind == "market":
            b = p.beta if p.beta is not None else (0.0 if p.asset_class in ("cash", "debt") else DEFAULT_BETA)
            pct = scenario["shock_pct"] * b
        elif kind == "sector":
            if (p.sector or "") == scenario.get("sector"):
                pct = scenario["shock_pct"]
            else:
                # spill-over: 15% of the shock to the rest of the equity book
                pct = scenario["shock_pct"] * 0.15 if p.asset_class in ("equity", "etf", "mutual_fund") else 0.0
        elif kind == "rates":
            per_pct = RATE_SENSITIVITY.get(p.asset_class, -1.0)
            if p.sector in RATE_SENSITIVE_SECTORS:
                per_pct = RATE_SENSITIVE_SECTORS[p.sector]
            pct = per_pct * (scenario["shock_bps"] / 100.0)
        elif kind == "custom":
            pct = scenario.get("shock_pct", 0.0) * (p.beta if p.beta is not None else DEFAULT_BETA)
        impact = p.value * pct / 100.0
        rows.append(
            {
                "symbol": p.symbol,
                "name": p.name,
                "value": round(p.value, 2),
                "impact_pct": round(pct, 2),
                "impact_value": round(impact, 2),
                "value_after": round(p.value + impact, 2),
            }
        )
    rows.sort(key=lambda r: r["impact_value"])
    total_impact = sum(r["impact_value"] for r in rows)
    return {
        "label": scenario.get("label", "Custom scenario"),
        "portfolio_value": round(total, 2),
        "estimated_impact": round(total_impact, 2),
        "estimated_impact_pct": round(total_impact / total * 100.0, 2) if total else 0.0,
        "value_after": round(total + total_impact, 2),
        "positions": rows,
        "disclaimer": "Estimate based on historical betas and sector sensitivities; actual outcomes will differ.",
    }
