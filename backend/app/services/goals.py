"""Goal projections (deterministic compounding)."""
from __future__ import annotations

from datetime import date

from app.models import Goal


def months_between(a: date, b: date) -> int:
    return max(0, (b.year - a.year) * 12 + (b.month - a.month))


def future_value(current: float, monthly: float, annual_rate_pct: float, months: int) -> float:
    r = annual_rate_pct / 100.0 / 12.0
    if months <= 0:
        return current
    if r == 0:
        return current + monthly * months
    return current * (1 + r) ** months + monthly * (((1 + r) ** months - 1) / r)


def required_monthly(target: float, current: float, annual_rate_pct: float, months: int) -> float:
    r = annual_rate_pct / 100.0 / 12.0
    if months <= 0:
        return max(0.0, target - current)
    fv_current = current * (1 + r) ** months
    gap = target - fv_current
    if gap <= 0:
        return 0.0
    if r == 0:
        return gap / months
    return gap / (((1 + r) ** months - 1) / r)


def project_goal(g: Goal, today: date | None = None) -> dict:
    today = today or date.today()
    months = months_between(today, g.target_date)
    fv = future_value(g.current_amount, g.monthly_contribution, g.expected_return_pct, months)
    need = required_monthly(g.target_amount, g.current_amount, g.expected_return_pct, months)
    progress = min(100.0, g.current_amount / g.target_amount * 100.0) if g.target_amount else 0.0
    path = []
    step = max(1, months // 24) if months else 1
    for m in range(0, months + 1, step):
        path.append({"month": m, "value": round(future_value(g.current_amount, g.monthly_contribution, g.expected_return_pct, m), 2)})
    on_track = fv >= g.target_amount
    scenarios = {
        "pessimistic": round(future_value(g.current_amount, g.monthly_contribution, max(0.0, g.expected_return_pct - 4), months), 2),
        "expected": round(fv, 2),
        "optimistic": round(future_value(g.current_amount, g.monthly_contribution, g.expected_return_pct + 3, months), 2),
    }
    return {
        "id": g.id,
        "name": g.name,
        "goal_type": g.goal_type,
        "target_amount": g.target_amount,
        "target_date": g.target_date.isoformat(),
        "current_amount": g.current_amount,
        "monthly_contribution": g.monthly_contribution,
        "expected_return_pct": g.expected_return_pct,
        "priority": g.priority,
        "status": g.status,
        "notes": g.notes,
        "months_remaining": months,
        "progress_pct": round(progress, 1),
        "projected_value": round(fv, 2),
        "projected_shortfall": round(max(0.0, g.target_amount - fv), 2),
        "required_monthly": round(need, 2),
        "on_track": on_track,
        "scenarios": scenarios,
        "path": path,
        "linked_instrument_ids": g.linked_instrument_ids or [],
    }
