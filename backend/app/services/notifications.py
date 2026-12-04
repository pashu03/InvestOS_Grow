"""Notification creation + automated alert rules."""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BrokerConnection, Notification, PriceAlert, SIP, User
from app.services import portfolio as P
from app.services.market.service import MarketDataService


def notify(db: Session, user_id: str, category: str, title: str, body: str = "", severity: str = "info", data: dict | None = None, dedupe_hours: int | None = 20) -> Notification | None:
    if dedupe_hours:
        since = datetime.now(UTC) - timedelta(hours=dedupe_hours)
        dup = db.scalar(select(Notification).where(Notification.user_id == user_id, Notification.category == category, Notification.title == title, Notification.created_at >= since))
        if dup:
            return None
    n = Notification(user_id=user_id, category=category, title=title, body=body, severity=severity, data=data or {})
    db.add(n)
    db.flush()
    return n


def run_alert_rules(db: Session, user: User, market: MarketDataService) -> list[Notification]:
    """Evaluate all automated rules for one user. Called by the daily/intraday worker."""
    created: list[Notification] = []
    prefs = (user.preferences or {}).get("alerts", {})
    pnl_threshold = float(prefs.get("day_move_pct", 2.0))
    summary = P.portfolio_summary(db, user, market)
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]

    # Significant day move
    if abs(summary["day_pnl_pct"]) >= pnl_threshold and summary["current_value"] > 0:
        direction = "up" if summary["day_pnl"] > 0 else "down"
        n = notify(db, user.id, "pnl", f"Portfolio {direction} {abs(summary['day_pnl_pct']):.2f}% today", f"Today's P&L is ₹{summary['day_pnl']:,.0f}.", "success" if direction == "up" else "warning", {"day_pnl": summary["day_pnl"]})
        if n:
            created.append(n)

    # Concentration warnings
    for w in P.allocation_report(holdings)["concentration"]["warnings"]:
        n = notify(db, user.id, "concentration", f"{w['label']} concentration at {w['pct']:.1f}%", w["message"], "warning", w, dedupe_hours=72)
        if n:
            created.append(n)

    # SIP reminders (3 days ahead)
    is_demo = P.is_demo_for(user)
    soon = date.today() + timedelta(days=3)
    for s in db.scalars(select(SIP).where(SIP.user_id == user.id, SIP.is_demo == is_demo, SIP.status == "active", SIP.next_date <= soon, SIP.next_date >= date.today())).all():
        n = notify(db, user.id, "sip", f"SIP due {s.next_date.strftime('%d %b')}: {s.instrument.name}", f"₹{s.amount:,.0f} will be debited.", "info", {"sip_id": s.id}, dedupe_hours=48)
        if n:
            created.append(n)

    # Price alerts
    for a in db.scalars(select(PriceAlert).where(PriceAlert.user_id == user.id, PriceAlert.status == "active")).all():
        q = market.quote(a.instrument)
        ltp = q.get("last_price")
        if ltp is None:
            continue
        hit = (a.condition == "above" and ltp >= a.threshold) or (a.condition == "below" and ltp <= a.threshold)
        if hit:
            a.status = "triggered"
            a.triggered_at = datetime.now(UTC)
            n = notify(db, user.id, "alert", f"{a.instrument.symbol} {a.condition} ₹{a.threshold:,.2f}", f"Last price ₹{ltp:,.2f}. {a.note or ''}".strip(), "info", {"alert_id": a.id}, dedupe_hours=None)
            if n:
                created.append(n)

    # Broker token expiry
    for c in db.scalars(select(BrokerConnection).where(BrokerConnection.user_id == user.id)).all():
        if c.status == "expired":
            n = notify(db, user.id, "broker", f"{c.broker.title()} connection expired", "Reconnect from Broker Integrations to resume syncing.", "warning", {"connection_id": c.id})
            if n:
                created.append(n)
        elif c.token_expires_at and c.token_expires_at.replace(tzinfo=UTC) - datetime.now(UTC) < timedelta(hours=3):
            n = notify(db, user.id, "broker", f"{c.broker.title()} token expires soon", "We will try to refresh it automatically; TOTP connections refresh without action.", "info", {"connection_id": c.id})
            if n:
                created.append(n)
    db.commit()
    return created


def daily_summary(db: Session, user: User, market: MarketDataService) -> Notification | None:
    s = P.portfolio_summary(db, user, market)
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
    rows = P.holding_rows(holdings)
    movers = P.top_movers(rows, 3)
    gain = ", ".join(f"{r['symbol']} {r['day_change_pct']:+.1f}%" for r in movers["day_gainers"])
    lose = ", ".join(f"{r['symbol']} {r['day_change_pct']:+.1f}%" for r in movers["day_losers"])
    body = (
        f"Value ₹{s['current_value']:,.0f} ({s['day_pnl_pct']:+.2f}% today, ₹{s['day_pnl']:+,.0f}). "
        f"Overall return {s['unrealized_pnl_pct']:+.1f}%, XIRR {s['xirr_pct'] if s['xirr_pct'] is not None else 'n/a'}%. "
        f"Gainers: {gain}. Losers: {lose}."
    )
    return notify(db, user.id, "system", f"Daily summary - {date.today().strftime('%d %b')}", body, "info", {"summary": {k: v for k, v in s.items() if k != 'as_of'}}, dedupe_hours=20)
