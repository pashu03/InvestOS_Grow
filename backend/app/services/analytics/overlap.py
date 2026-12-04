"""Mutual fund holdings overlap analysis."""
from __future__ import annotations

from itertools import combinations


def pairwise_overlap(fund_a: dict[str, float], fund_b: dict[str, float]) -> float:
    """Overlap in percent: sum of min weights of common constituents.

    Weights are in percent of the fund (0..100). 100 means identical portfolios.
    """
    common = set(fund_a) & set(fund_b)
    return round(sum(min(fund_a[c], fund_b[c]) for c in common), 2)


def overlap_matrix(funds: dict[str, dict[str, float]]) -> dict:
    """funds: {fund_name: {constituent_isin: weight_pct}}."""
    names = list(funds)
    pairs = []
    for a, b in combinations(names, 2):
        pairs.append({"fund_a": a, "fund_b": b, "overlap_pct": pairwise_overlap(funds[a], funds[b])})
    pairs.sort(key=lambda p: p["overlap_pct"], reverse=True)
    return {"funds": names, "pairs": pairs}


def look_through_exposure(
    fund_values: dict[str, float],
    funds: dict[str, dict[str, float]],
    names: dict[str, str] | None = None,
) -> list[dict]:
    """Effective rupee exposure to each underlying stock across all funds held.

    fund_values: {fund_name: rupee value held}
    funds:       {fund_name: {constituent_isin: weight_pct}}
    """
    exposure: dict[str, float] = {}
    for fund, value in fund_values.items():
        for isin, w in funds.get(fund, {}).items():
            exposure[isin] = exposure.get(isin, 0.0) + value * w / 100.0
    total = sum(fund_values.values())
    rows = [
        {
            "isin": isin,
            "name": (names or {}).get(isin, isin),
            "value": round(v, 2),
            "pct_of_mf": round(v / total * 100.0, 2) if total else 0.0,
        }
        for isin, v in exposure.items()
    ]
    rows.sort(key=lambda r: r["value"], reverse=True)
    return rows


def overlap_penalty(pairs: list[dict]) -> float:
    """Average overlap of the worst three pairs, 0..100, used by the health score."""
    if not pairs:
        return 0.0
    worst = sorted((p["overlap_pct"] for p in pairs), reverse=True)[:3]
    return round(sum(worst) / len(worst), 2)
