"""Risk statistics computed from daily value series."""
from __future__ import annotations

import math

import numpy as np

TRADING_DAYS = 252
RISK_FREE_RATE = 0.065  # India 10y G-sec approx; configurable by caller


def daily_returns(values: list[float]) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    if arr.size < 2:
        return np.array([])
    prev = arr[:-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(prev > 0, (arr[1:] - prev) / prev, 0.0)
    return r


def annualised_volatility(values: list[float]) -> float | None:
    r = daily_returns(values)
    if r.size < 5:
        return None
    return round(float(np.std(r, ddof=1) * math.sqrt(TRADING_DAYS) * 100.0), 2)


def max_drawdown(values: list[float]) -> dict:
    """Largest peak-to-trough decline in percent, with the indices where it happened."""
    arr = np.asarray(values, dtype=float)
    if arr.size < 2:
        return {"max_drawdown_pct": 0.0, "peak_index": 0, "trough_index": 0, "recovered": True}
    running_max = np.maximum.accumulate(arr)
    with np.errstate(divide="ignore", invalid="ignore"):
        dd = np.where(running_max > 0, (arr - running_max) / running_max, 0.0)
    trough = int(np.argmin(dd))
    peak = int(np.argmax(arr[: trough + 1])) if trough > 0 else 0
    recovered = bool(arr[-1] >= running_max[trough]) if trough < arr.size else True
    return {
        "max_drawdown_pct": round(float(dd[trough] * 100.0), 2),
        "peak_index": peak,
        "trough_index": trough,
        "recovered": recovered,
    }


def sharpe_ratio(values: list[float], risk_free_rate: float = RISK_FREE_RATE) -> float | None:
    r = daily_returns(values)
    if r.size < 20:
        return None
    excess = r - risk_free_rate / TRADING_DAYS
    sd = np.std(excess, ddof=1)
    if sd == 0:
        return None
    return round(float(np.mean(excess) / sd * math.sqrt(TRADING_DAYS)), 2)


def sortino_ratio(values: list[float], risk_free_rate: float = RISK_FREE_RATE) -> float | None:
    r = daily_returns(values)
    if r.size < 20:
        return None
    excess = r - risk_free_rate / TRADING_DAYS
    downside = excess[excess < 0]
    if downside.size == 0:
        return None
    dd = math.sqrt(float(np.mean(downside**2)))
    if dd == 0:
        return None
    return round(float(np.mean(excess) / dd * math.sqrt(TRADING_DAYS)), 2)


def beta(portfolio_values: list[float], benchmark_values: list[float]) -> float | None:
    rp = daily_returns(portfolio_values)
    rb = daily_returns(benchmark_values)
    n = min(rp.size, rb.size)
    if n < 20:
        return None
    rp, rb = rp[-n:], rb[-n:]
    var_b = np.var(rb, ddof=1)
    if var_b == 0:
        return None
    cov = np.cov(rp, rb, ddof=1)[0, 1]
    return round(float(cov / var_b), 2)


def value_at_risk(values: list[float], confidence: float = 0.95, horizon_days: int = 1) -> float | None:
    """Historical VaR in percent (positive number = potential loss)."""
    r = daily_returns(values)
    if r.size < 30:
        return None
    q = np.quantile(r, 1 - confidence)
    return round(float(-q * math.sqrt(horizon_days) * 100.0), 2)


def risk_summary(values: list[float], benchmark_values: list[float] | None = None) -> dict:
    out = {
        "volatility_pct": annualised_volatility(values),
        "sharpe": sharpe_ratio(values),
        "sortino": sortino_ratio(values),
        "var_95_pct": value_at_risk(values),
        **max_drawdown(values),
    }
    out["beta"] = beta(values, benchmark_values) if benchmark_values else None
    return out


def risk_level(volatility_pct: float | None, max_dd_pct: float | None) -> str:
    v = volatility_pct or 0.0
    d = abs(max_dd_pct or 0.0)
    score = v * 0.6 + d * 0.4
    if score < 10:
        return "low"
    if score < 18:
        return "moderate"
    if score < 28:
        return "high"
    return "very_high"
