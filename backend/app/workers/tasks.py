"""Background jobs. Each task opens its own DB session and is safe to re-run."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.config import settings
from app.core.database import session_scope
from app.core.logging import get_logger
from app.models import BrokerConnection, Holding, MutualFundScheme, User
from app.services import portfolio as P
from app.services.brokers import BrokerError
from app.services.market.service import MarketDataService
from app.services.notifications import daily_summary, notify, run_alert_rules
from app.services.orders import process_resting_paper_orders
from app.services.sync import adapter_for, ensure_token, sync_connection
from app.workers.celery_app import celery_app

log = get_logger("worker")


@celery_app.task(name="app.workers.tasks.sync_all_brokers", bind=True, max_retries=3)
def sync_all_brokers(self):
    if settings.APP_MODE != "connected":
        return {"skipped": "demo mode"}
    done, failed = 0, 0
    with session_scope() as db:
        for conn in db.scalars(select(BrokerConnection).where(BrokerConnection.status.in_(["connected", "error"]))).all():
            user = db.get(User, conn.user_id)
            try:
                sync_connection(db, conn, user)
                done += 1
            except BrokerError as exc:
                failed += 1
                log.warning("sync_failed", connection=conn.id, error=str(exc))
    return {"synced": done, "failed": failed}


@celery_app.task(name="app.workers.tasks.sync_connection_task")
def sync_connection_task(connection_id: str):
    with session_scope() as db:
        conn = db.get(BrokerConnection, connection_id)
        if not conn:
            return {"error": "not found"}
        user = db.get(User, conn.user_id)
        try:
            return sync_connection(db, conn, user)
        except BrokerError as exc:
            return {"error": str(exc)}


@celery_app.task(name="app.workers.tasks.daily_close")
def daily_close():
    count = 0
    with session_scope() as db:
        for user in db.scalars(select(User).where(User.is_active == True)).all():  # noqa: E712
            market = MarketDataService(db)
            holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
            if not holdings:
                continue
            P.snapshot_today(db, user, holdings)
            perf = P.performance_series(db, user, "1Y")
            report = P.health_report(db, user, holdings, perf)
            P.record_health_score(db, user, report["score"], {"factors": report["factors"]})
            count += 1
    return {"users": count}


@celery_app.task(name="app.workers.tasks.evaluate_alerts")
def evaluate_alerts():
    created = 0
    with session_scope() as db:
        for user in db.scalars(select(User).where(User.is_active == True)).all():  # noqa: E712
            created += len(run_alert_rules(db, user, MarketDataService(db)))
    return {"notifications": created}


@celery_app.task(name="app.workers.tasks.send_daily_summaries")
def send_daily_summaries():
    n = 0
    with session_scope() as db:
        for user in db.scalars(select(User).where(User.is_active == True)).all():  # noqa: E712
            if (user.preferences or {}).get("alerts", {}).get("daily_summary", True):
                if daily_summary(db, user, MarketDataService(db)):
                    n += 1
    return {"sent": n}


@celery_app.task(name="app.workers.tasks.send_weekly_summaries")
def send_weekly_summaries():
    n = 0
    with session_scope() as db:
        for user in db.scalars(select(User).where(User.is_active == True)).all():  # noqa: E712
            if not (user.preferences or {}).get("alerts", {}).get("weekly_summary", True):
                continue
            perf = P.performance_series(db, user, "1W")
            if not perf["series"]:
                continue
            comp = perf["comparison"] or {}
            p = (comp.get("portfolio") or {}).get("return_pct")
            nifty = ((comp.get("benchmarks") or {}).get("NIFTY 50") or {}).get("return_pct")
            body = f"This week: portfolio {p if p is not None else 'n/a'}% vs NIFTY 50 {nifty if nifty is not None else 'n/a'}%. Period P&L ₹{perf['period_pnl']:,.0f}."
            if notify(db, user.id, "system", "Weekly investment summary", body, "info", {"period_pnl": perf["period_pnl"]}, dedupe_hours=24 * 6):
                n += 1
    return {"sent": n}


@celery_app.task(name="app.workers.tasks.refresh_broker_tokens")
def refresh_broker_tokens():
    refreshed, expired = 0, 0
    with session_scope() as db:
        soon = datetime.now(UTC) + timedelta(hours=2)
        for conn in db.scalars(select(BrokerConnection).where(BrokerConnection.status == "connected")).all():
            if conn.token_expires_at and conn.token_expires_at.replace(tzinfo=UTC) < soon:
                try:
                    adapter = adapter_for(conn)
                    conn.token_expires_at = None
                    ensure_token(db, conn, adapter)
                    refreshed += 1
                except BrokerError as exc:
                    conn.status = "expired"
                    conn.last_error = str(exc)
                    expired += 1
                    notify(db, conn.user_id, "broker", f"{conn.broker.title()} connection expired", "Reconnect from Broker Integrations to resume syncing.", "warning")
    return {"refreshed": refreshed, "expired": expired}


@celery_app.task(name="app.workers.tasks.refresh_mf_navs")
def refresh_mf_navs():
    if settings.APP_MODE != "connected":
        return {"skipped": "demo mode"}
    n = 0
    with session_scope() as db:
        market = MarketDataService(db)
        for scheme in db.scalars(select(MutualFundScheme)).all():
            if market.refresh_mf_nav(scheme):
                n += 1
    return {"refreshed": n}


@celery_app.task(name="app.workers.tasks.process_paper_orders")
def process_paper_orders():
    filled = 0
    with session_scope() as db:
        for user in db.scalars(select(User).where(User.is_active == True)).all():  # noqa: E712
            filled += process_resting_paper_orders(db, user, MarketDataService(db))
    return {"filled": filled}
