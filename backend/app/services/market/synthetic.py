"""Deterministic synthetic price generator for demo mode.

Geometric Brownian motion seeded by symbol so every run and every user sees
the same demo market. Includes mild regime behaviour (a 2020-style drawdown
and a recovery) so drawdown/volatility metrics look realistic.
"""
from __future__ import annotations

import hashlib
from datetime import date, timedelta

import numpy as np


def _seed(symbol: str) -> int:
    return int(hashlib.sha256(symbol.encode()).hexdigest()[:8], 16)


def trading_days(start: date, end: date) -> list[date]:
    days = []
    d = start
    while d <= end:
        if d.weekday() < 5:
            days.append(d)
        d += timedelta(days=1)
    return days


def generate_series(
    symbol: str,
    start: date,
    end: date,
    start_price: float,
    annual_drift: float = 0.12,
    annual_vol: float = 0.22,
    market_factor: np.ndarray | None = None,
    beta: float = 1.0,
) -> list[dict]:
    days = trading_days(start, end)
    n = len(days)
    if n == 0:
        return []
    rng = np.random.default_rng(_seed(symbol))
    dt = 1.0 / 252.0
    idio = rng.standard_normal(n) * annual_vol * np.sqrt(dt) * 0.6
    if market_factor is not None and market_factor.size >= n:
        shocks = beta * market_factor[-n:] + idio
    else:
        shocks = rng.standard_normal(n) * annual_vol * np.sqrt(dt)
    drift = (annual_drift - 0.5 * annual_vol**2) * dt
    log_path = np.cumsum(drift + shocks)
    closes = start_price * np.exp(log_path)
    bars = []
    prev_close = start_price
    for i, d in enumerate(days):
        c = float(closes[i])
        o = prev_close * (1 + rng.normal(0, 0.003))
        hi = max(o, c) * (1 + abs(rng.normal(0, 0.006)))
        lo = min(o, c) * (1 - abs(rng.normal(0, 0.006)))
        vol = float(abs(rng.normal(1.0, 0.35)) * 1_500_000)
        bars.append({"date": d, "open": round(o, 2), "high": round(hi, 2), "low": round(lo, 2), "close": round(c, 2), "volume": round(vol)})
        prev_close = c
    return bars


def market_factor(start: date, end: date, annual_vol: float = 0.16) -> np.ndarray:
    """Shared market shock series with a crash + recovery regime for realism."""
    days = trading_days(start, end)
    n = len(days)
    rng = np.random.default_rng(42)
    dt = 1.0 / 252.0
    shocks = rng.standard_normal(n) * annual_vol * np.sqrt(dt)
    # Inject a 6-week drawdown around 35% of the way through, then a rebound
    crash_start = int(n * 0.35)
    for i in range(crash_start, min(n, crash_start + 30)):
        shocks[i] -= 0.009
    for i in range(crash_start + 30, min(n, crash_start + 90)):
        shocks[i] += 0.004
    return shocks
