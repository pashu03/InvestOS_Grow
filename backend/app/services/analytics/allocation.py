"""Allocation, concentration and diversification metrics."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class Position:
    instrument_id: str
    symbol: str
    name: str
    asset_class: str
    sector: str | None
    market_cap: str | None
    value: float
    invested: float


def _pct_map(buckets: dict[str, float], total: float) -> list[dict]:
    rows = [
        {"label": k, "value": round(v, 2), "pct": round(v / total * 100.0, 2) if total else 0.0}
        for k, v in buckets.items()
    ]
    rows.sort(key=lambda r: r["value"], reverse=True)
    return rows


def allocation_by(positions: list[Position], key: str) -> list[dict]:
    buckets: dict[str, float] = defaultdict(float)
    for p in positions:
        label = getattr(p, key) or "Unclassified"
        buckets[label] += p.value
    total = sum(buckets.values())
    return _pct_map(buckets, total)


def herfindahl_index(positions: list[Position], key: str | None = None) -> float:
    """HHI on a 0..1 scale. 1 = everything in one bucket; 1/N = perfectly even."""
    total = sum(p.value for p in positions)
    if total <= 0:
        return 0.0
    if key is None:
        weights = [p.value / total for p in positions]
    else:
        buckets: dict[str, float] = defaultdict(float)
        for p in positions:
            buckets[getattr(p, key) or "Unclassified"] += p.value
        weights = [v / total for v in buckets.values()]
    return round(sum(w * w for w in weights), 4)


def effective_number(hhi: float) -> float:
    return round(1.0 / hhi, 2) if hhi > 0 else 0.0


def concentration(positions: list[Position], top_n: int = 5) -> dict:
    total = sum(p.value for p in positions)
    ranked = sorted(positions, key=lambda p: p.value, reverse=True)
    top = ranked[:top_n]
    top_pct = round(sum(p.value for p in top) / total * 100.0, 2) if total else 0.0
    largest = ranked[0] if ranked else None
    return {
        "top_n": top_n,
        "top_n_pct": top_pct,
        "largest_position": {
            "symbol": largest.symbol,
            "name": largest.name,
            "pct": round(largest.value / total * 100.0, 2) if total else 0.0,
        }
        if largest
        else None,
        "hhi_positions": herfindahl_index(positions),
        "hhi_sectors": herfindahl_index(positions, "sector"),
        "effective_positions": effective_number(herfindahl_index(positions)),
        "warnings": concentration_warnings(positions),
    }


def concentration_warnings(positions: list[Position], single_limit: float = 20.0, sector_limit: float = 35.0) -> list[dict]:
    total = sum(p.value for p in positions)
    if total <= 0:
        return []
    warnings: list[dict] = []
    for p in positions:
        pct = p.value / total * 100.0
        if pct > single_limit:
            warnings.append(
                {
                    "type": "single_position",
                    "label": p.symbol,
                    "pct": round(pct, 2),
                    "limit": single_limit,
                    "message": f"{p.symbol} is {pct:.1f}% of your portfolio (limit {single_limit:.0f}%).",
                }
            )
    for row in allocation_by(positions, "sector"):
        if row["pct"] > sector_limit and row["label"] != "Unclassified":
            warnings.append(
                {
                    "type": "sector",
                    "label": row["label"],
                    "pct": row["pct"],
                    "limit": sector_limit,
                    "message": f"{row['label']} sector is {row['pct']:.1f}% of your portfolio (limit {sector_limit:.0f}%).",
                }
            )
    return warnings


def diversification_score(positions: list[Position]) -> dict:
    """0..100 where 100 is well diversified across positions, sectors and asset classes."""
    if not positions:
        return {"score": 0, "components": {}}
    eff_pos = effective_number(herfindahl_index(positions))
    eff_sec = effective_number(herfindahl_index(positions, "sector"))
    eff_cls = effective_number(herfindahl_index(positions, "asset_class"))
    # Diminishing returns: 15 effective positions, 6 effective sectors, 3 asset classes ~ full marks
    pos_score = min(1.0, eff_pos / 15.0)
    sec_score = min(1.0, eff_sec / 6.0)
    cls_score = min(1.0, eff_cls / 3.0)
    score = round((pos_score * 0.45 + sec_score * 0.35 + cls_score * 0.20) * 100.0, 1)
    return {
        "score": score,
        "components": {
            "effective_positions": eff_pos,
            "effective_sectors": eff_sec,
            "effective_asset_classes": eff_cls,
        },
    }
