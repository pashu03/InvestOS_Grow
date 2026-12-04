"""Explainable portfolio health score (0-100).

Each factor produces a 0..100 sub-score plus a plain-language explanation.
Weights are configurable so users (or future admins) can tune what matters.
"""
from __future__ import annotations

from dataclasses import dataclass, field

DEFAULT_WEIGHTS = {
    "diversification": 0.20,
    "sector_concentration": 0.15,
    "asset_allocation": 0.15,
    "volatility": 0.15,
    "risk_adjusted": 0.10,
    "quality": 0.10,
    "mf_overlap": 0.05,
    "goal_alignment": 0.10,
}


@dataclass
class HealthInputs:
    diversification_score: float  # 0..100
    sector_hhi: float  # 0..1
    asset_allocation: dict[str, float]  # {asset_class: pct}
    volatility_pct: float | None
    sharpe: float | None
    quality_score: float | None  # 0..100 from fundamentals, None if unknown
    mf_overlap_penalty: float  # 0..100
    goal_alignment: float | None  # 0..100, None when no goals set
    target_equity_pct: float = 65.0
    weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def compute_health_score(inp: HealthInputs) -> dict:
    factors: list[dict] = []

    # 1. Diversification
    s = _clamp(inp.diversification_score)
    factors.append(
        {
            "key": "diversification",
            "label": "Diversification",
            "score": round(s, 1),
            "explanation": "Measures how evenly money is spread across positions, sectors and asset classes."
            + (" Good spread." if s >= 70 else " Concentrated in few holdings." if s < 45 else " Reasonable but could be broader."),
        }
    )

    # 2. Sector concentration: HHI 0.1 (10 even sectors) -> 100, HHI 0.5 -> ~25
    s = _clamp((1.0 - inp.sector_hhi) ** 2 * 125.0)
    factors.append(
        {
            "key": "sector_concentration",
            "label": "Sector concentration",
            "score": round(s, 1),
            "explanation": f"Sector Herfindahl index is {inp.sector_hhi:.2f}; lower is better. "
            + ("Well balanced across sectors." if s >= 70 else "Heavily tilted to a few sectors."),
        }
    )

    # 3. Asset allocation vs target equity share
    equity_pct = inp.asset_allocation.get("equity", 0.0) + inp.asset_allocation.get("etf", 0.0) + inp.asset_allocation.get("mutual_fund", 0.0) * 0.8
    gap = abs(equity_pct - inp.target_equity_pct)
    s = _clamp(100.0 - gap * 2.5)
    factors.append(
        {
            "key": "asset_allocation",
            "label": "Asset allocation",
            "score": round(s, 1),
            "explanation": f"Growth assets are ~{equity_pct:.0f}% against a {inp.target_equity_pct:.0f}% target. "
            + ("On target." if gap <= 8 else "Consider rebalancing towards your target mix."),
        }
    )

    # 4. Volatility: 12% -> 100, 35% -> ~0
    if inp.volatility_pct is None:
        s = 60.0
        expl = "Not enough history to measure volatility; neutral score applied."
    else:
        s = _clamp(100.0 - max(0.0, inp.volatility_pct - 12.0) * 4.3)
        expl = f"Annualised volatility is {inp.volatility_pct:.1f}%. " + (
            "Calm." if s >= 70 else "Expect sizeable swings." if s < 40 else "Moderate swings."
        )
    factors.append({"key": "volatility", "label": "Historical volatility", "score": round(s, 1), "explanation": expl})

    # 5. Risk-adjusted performance: Sharpe 1.5 -> 100, 0 -> 30, negative -> lower
    if inp.sharpe is None:
        s = 55.0
        expl = "Sharpe ratio unavailable (needs ~1 month of history)."
    else:
        s = _clamp(30.0 + inp.sharpe * 46.0)
        expl = f"Sharpe ratio {inp.sharpe:.2f}. " + ("Strong return per unit of risk." if s >= 70 else "Returns are not compensating for the risk taken." if s < 40 else "Adequate.")
    factors.append({"key": "risk_adjusted", "label": "Risk-adjusted performance", "score": round(s, 1), "explanation": expl})

    # 6. Quality
    s = _clamp(inp.quality_score if inp.quality_score is not None else 60.0)
    factors.append(
        {
            "key": "quality",
            "label": "Investment quality",
            "score": round(s, 1),
            "explanation": "Blend of profitability, leverage and valuation signals of the underlying companies."
            if inp.quality_score is not None
            else "Fundamentals unavailable for some holdings; neutral score applied.",
        }
    )

    # 7. MF overlap
    s = _clamp(100.0 - inp.mf_overlap_penalty * 1.2)
    factors.append(
        {
            "key": "mf_overlap",
            "label": "Mutual fund overlap",
            "score": round(s, 1),
            "explanation": f"Average overlap of most similar fund pairs is {inp.mf_overlap_penalty:.0f}%. "
            + ("Funds are complementary." if s >= 70 else "Several funds hold the same stocks."),
        }
    )

    # 8. Goal alignment
    if inp.goal_alignment is None:
        s = 50.0
        expl = "No financial goals defined yet. Add goals to improve this factor."
    else:
        s = _clamp(inp.goal_alignment)
        expl = "Weighted progress of your active goals versus their timelines."
    factors.append({"key": "goal_alignment", "label": "Goal alignment", "score": round(s, 1), "explanation": expl})

    weights = inp.weights
    total_w = sum(weights.get(f["key"], 0.0) for f in factors) or 1.0
    score = sum(f["score"] * weights.get(f["key"], 0.0) for f in factors) / total_w
    for f in factors:
        f["weight"] = round(weights.get(f["key"], 0.0) / total_w, 3)
        f["contribution"] = round(f["score"] * f["weight"], 2)

    improvements = sorted(
        (f for f in factors if f["score"] < 65), key=lambda f: (100 - f["score"]) * f["weight"], reverse=True
    )[:3]

    grade = "A" if score >= 80 else "B" if score >= 65 else "C" if score >= 50 else "D"
    return {
        "score": round(score, 1),
        "grade": grade,
        "factors": factors,
        "improvements": [
            {"key": f["key"], "label": f["label"], "score": f["score"], "explanation": f["explanation"]}
            for f in improvements
        ],
    }
