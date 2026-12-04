"""Benchmark comparison helpers."""
from __future__ import annotations

from app.services.analytics.returns import annualise


def rebase(series: list[float], base: float = 100.0) -> list[float]:
    if not series or series[0] <= 0:
        return [base for _ in series]
    return [round(v / series[0] * base, 4) for v in series]


def period_return_pct(series: list[float]) -> float | None:
    if len(series) < 2 or series[0] <= 0:
        return None
    return round((series[-1] / series[0] - 1.0) * 100.0, 2)


def compare(portfolio: list[float], benchmarks: dict[str, list[float]], days: int) -> dict:
    p_ret = period_return_pct(portfolio)
    out = {
        "portfolio": {"return_pct": p_ret, "annualised_pct": annualise(p_ret, days) if p_ret is not None else None},
        "benchmarks": {},
    }
    for name, series in benchmarks.items():
        b_ret = period_return_pct(series)
        out["benchmarks"][name] = {
            "return_pct": b_ret,
            "annualised_pct": annualise(b_ret, days) if b_ret is not None else None,
            "alpha_pct": round(p_ret - b_ret, 2) if p_ret is not None and b_ret is not None else None,
        }
    return out


def tracking_summary(portfolio: list[float], benchmark: list[float]) -> dict:
    """Up/down capture ratios versus a benchmark using daily returns."""
    n = min(len(portfolio), len(benchmark))
    if n < 3:
        return {"up_capture": None, "down_capture": None}
    p = portfolio[-n:]
    b = benchmark[-n:]
    up_p = up_b = down_p = down_b = 0.0
    for i in range(1, n):
        if b[i - 1] <= 0 or p[i - 1] <= 0:
            continue
        rb = b[i] / b[i - 1] - 1.0
        rp = p[i] / p[i - 1] - 1.0
        if rb > 0:
            up_p += rp
            up_b += rb
        elif rb < 0:
            down_p += rp
            down_b += rb
    return {
        "up_capture": round(up_p / up_b * 100.0, 1) if up_b else None,
        "down_capture": round(down_p / down_b * 100.0, 1) if down_b else None,
    }
