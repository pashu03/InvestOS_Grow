"""Return metrics: absolute, CAGR, XIRR (money-weighted) and TWR (time-weighted)."""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class CashFlow:
    when: date
    amount: float  # negative = money invested (outflow from investor), positive = money received


def absolute_return(invested: float, current_value: float) -> tuple[float, float]:
    """Return (absolute_pnl, pct). pct is 0 when nothing was invested."""
    pnl = current_value - invested
    pct = (pnl / invested * 100.0) if invested else 0.0
    return round(pnl, 2), round(pct, 2)


def cagr(start_value: float, end_value: float, years: float) -> float | None:
    """Compound annual growth rate in percent. None when undefined."""
    if start_value <= 0 or end_value <= 0 or years <= 0:
        return None
    if years < 1:
        # CAGR annualised for < 1 year is misleading; callers should show absolute instead.
        return None
    return round(((end_value / start_value) ** (1.0 / years) - 1.0) * 100.0, 2)


def _xnpv(rate: float, flows: list[CashFlow], t0: date) -> float:
    total = 0.0
    for cf in flows:
        days = (cf.when - t0).days
        total += cf.amount / ((1.0 + rate) ** (days / 365.0))
    return total


def _xnpv_derivative(rate: float, flows: list[CashFlow], t0: date) -> float:
    total = 0.0
    for cf in flows:
        t = (cf.when - t0).days / 365.0
        total += -t * cf.amount / ((1.0 + rate) ** (t + 1.0))
    return total


def xirr(flows: list[CashFlow], guess: float = 0.1) -> float | None:
    """Annualised money-weighted return in percent.

    Newton-Raphson with a bisection fallback so the result is stable for the
    irregular SIP-style cash flows typical of retail portfolios. Returns None
    when the flows cannot define a rate (all same sign, single flow, etc.).
    """
    flows = sorted((f for f in flows if abs(f.amount) > 1e-9), key=lambda f: f.when)
    if len(flows) < 2:
        return None
    if all(f.amount >= 0 for f in flows) or all(f.amount <= 0 for f in flows):
        return None
    t0 = flows[0].when
    if (flows[-1].when - t0).days == 0:
        return None

    rate = guess
    for _ in range(100):
        f = _xnpv(rate, flows, t0)
        d = _xnpv_derivative(rate, flows, t0)
        if abs(d) < 1e-12:
            break
        new_rate = rate - f / d
        if new_rate <= -0.9999:
            break
        if abs(new_rate - rate) < 1e-9:
            rate = new_rate
            if -0.9999 < rate < 100:
                return round(rate * 100.0, 2)
            break
        rate = new_rate

    # Bisection fallback on a wide bracket.
    lo, hi = -0.9999, 10.0
    f_lo = _xnpv(lo, flows, t0)
    f_hi = _xnpv(hi, flows, t0)
    if f_lo * f_hi > 0:
        return None
    for _ in range(300):
        mid = (lo + hi) / 2.0
        f_mid = _xnpv(mid, flows, t0)
        if abs(f_mid) < 1e-7:
            return round(mid * 100.0, 2)
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return round(((lo + hi) / 2.0) * 100.0, 2)


def time_weighted_return(values: list[float], cash_flows: list[float]) -> float | None:
    """Time-weighted return in percent over the whole period.

    `values[i]` is the portfolio value at the end of period i and `cash_flows[i]`
    the net external flow that happened during period i (deposits positive).
    Flows are assumed to arrive at the start of the period.
    """
    if len(values) < 2 or len(values) != len(cash_flows):
        return None
    growth = 1.0
    for i in range(1, len(values)):
        start = values[i - 1] + cash_flows[i]
        if start <= 0:
            continue
        growth *= values[i] / start
    return round((growth - 1.0) * 100.0, 2)


def annualise(total_return_pct: float, days: int) -> float | None:
    if days <= 0:
        return None
    if days < 365:
        return None
    factor = 1.0 + total_return_pct / 100.0
    if factor <= 0:
        return None
    return round((math.pow(factor, 365.0 / days) - 1.0) * 100.0, 2)


def holding_period_years(start: date, end: date) -> float:
    return max(0.0, (end - start).days / 365.0)
