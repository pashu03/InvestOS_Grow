"""Broker synchronisation: holdings, orders/trades -> ledger, margins.

Idempotent: every imported trade gets a dedupe hash (user + broker trade id,
or a content hash for statement imports), so re-running never duplicates.
"""
from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.crypto import decrypt_json, decrypt_text, encrypt_text
from app.core.logging import get_logger
from app.models import BrokerConnection, Holding, Instrument, Transaction, User
from app.services import portfolio as P
from app.services.brokers import BrokerAdapter, BrokerAuthError, BrokerError, get_adapter_class
from app.services.brokers.importers.csv_importer import ImportedTransaction
from app.services.market.service import MarketDataService

log = get_logger("sync")


def dedupe_hash(user_id: str, parts: list) -> str:
    return hashlib.sha256("|".join(str(p) for p in [user_id, *parts]).encode()).hexdigest()


def adapter_for(conn: BrokerConnection) -> BrokerAdapter:
    cls = get_adapter_class(conn.broker)
    creds = decrypt_json(conn.credentials_enc) if conn.credentials_enc else {}
    token = decrypt_text(conn.access_token_enc) if conn.access_token_enc else None
    return cls(creds, token)


def ensure_token(db: Session, conn: BrokerConnection, adapter: BrokerAdapter) -> None:
    now = datetime.now(UTC)
    if adapter.access_token and conn.token_expires_at and conn.token_expires_at.replace(tzinfo=UTC) > now + timedelta(minutes=10):
        return
    token, expires = adapter.authenticate()
    conn.access_token_enc = encrypt_text(token)
    conn.token_expires_at = expires
    conn.status = "connected"
    db.flush()


def get_or_create_instrument(db: Session, symbol: str, exchange: str, isin: str | None, name: str | None = None, instrument_type: str = "EQ") -> Instrument:
    inst = None
    if isin:
        inst = db.scalar(select(Instrument).where(Instrument.isin == isin, Instrument.instrument_type == instrument_type))
    if inst is None:
        inst = db.scalar(select(Instrument).where(Instrument.exchange == exchange, Instrument.symbol == symbol))
    if inst is None:
        inst = Instrument(
            symbol=symbol, exchange=exchange, isin=isin, name=name or symbol, instrument_type=instrument_type,
            asset_class="mutual_fund" if instrument_type == "MF" else "etf" if instrument_type == "ETF" else "equity", groww_symbol=f"{exchange}-{symbol}" if exchange in ("NSE", "BSE") else None,
        )
        db.add(inst)
        db.flush()
    return inst


def sync_connection(db: Session, conn: BrokerConnection, user: User) -> dict:
    """Full sync for a connection. Returns stats dict; raises BrokerError on hard failure."""
    stats = {"holdings": 0, "orders": 0, "trades_imported": 0, "trades_skipped": 0, "errors": []}
    adapter = adapter_for(conn)
    try:
        ensure_token(db, conn, adapter)
        # --- holdings (authoritative for equity) ---
        norm = adapter.get_holdings()
        existing = {h.instrument_id: h for h in db.scalars(select(Holding).where(Holding.user_id == user.id, Holding.is_demo == False, Holding.source == "broker")).all()}  # noqa: E712
        seen = set()
        for nh in norm:
            inst = get_or_create_instrument(db, nh.symbol, nh.exchange, nh.isin)
            h = existing.get(inst.id) or db.scalar(select(Holding).where(Holding.user_id == user.id, Holding.instrument_id == inst.id, Holding.is_demo == False))  # noqa: E712
            if h is None:
                h = Holding(user_id=user.id, instrument_id=inst.id, is_demo=False)
                db.add(h)
            h.broker_connection_id = conn.id
            h.source = "broker"
            h.quantity = nh.quantity
            h.average_price = nh.average_price
            h.invested_amount = round(nh.quantity * nh.average_price, 2)
            h.last_synced_at = datetime.now(UTC)
            h.meta = {"raw": nh.raw}
            seen.add(inst.id)
            stats["holdings"] += 1
        for iid, h in existing.items():
            if iid not in seen:
                db.delete(h)  # sold out entirely
        db.flush()  # session has autoflush=False; make new holdings visible to later queries
        # --- orders & trades -> ledger ---
        try:
            orders = adapter.get_orders()
            stats["orders"] = len(orders)
            for o in orders:
                if o.status not in ("EXECUTED", "COMPLETED", "DELIVERY_AWAITED") or o.filled_quantity <= 0:
                    continue
                try:
                    trades = adapter.get_trades_for_order(o.broker_order_id)
                except BrokerError:
                    trades = []
                if not trades and o.average_fill_price:
                    # Synthesise a trade from the order fill
                    from app.services.brokers.base import NormalizedTrade

                    trades = [NormalizedTrade(f"order-{o.broker_order_id}", o.broker_order_id, o.symbol, o.exchange, None, o.side, o.filled_quantity, o.average_fill_price, o.created_at or datetime.now(UTC))]
                for t in trades:
                    inst = get_or_create_instrument(db, t.symbol, t.exchange, t.isin)
                    h = dedupe_hash(user.id, ["groww-trade", t.broker_trade_id])
                    if db.scalar(select(Transaction.id).where(Transaction.user_id == user.id, Transaction.dedupe_hash == h)):
                        stats["trades_skipped"] += 1
                        continue
                    db.add(
                        Transaction(
                            user_id=user.id, instrument_id=inst.id, txn_type="buy" if t.side == "BUY" else "sell", quantity=t.quantity, price=t.price,
                            amount=round(t.quantity * t.price, 2), trade_date=t.traded_at.date(), source="broker", external_id=t.broker_trade_id, dedupe_hash=h, is_demo=False,
                        )
                    )
                    stats["trades_imported"] += 1
        except BrokerError as exc:
            stats["errors"].append(f"orders: {exc}")
        # --- margins ---
        try:
            m = adapter.get_margins()
            conn.sync_stats = {**conn.sync_stats, "available_cash": m.available_cash, "used_margin": m.used_margin, "collateral": m.collateral}
        except BrokerError as exc:
            stats["errors"].append(f"margins: {exc}")
        # --- prices ---
        market = MarketDataService(db, adapter)
        P.refresh_holding_prices(db, user, market, live=True)
        conn.last_sync_at = datetime.now(UTC)
        conn.last_sync_status = "ok" if not stats["errors"] else "partial"
        conn.last_error = "; ".join(stats["errors"]) or None
        conn.status = "connected"
        conn.sync_stats = {**conn.sync_stats, **{k: v for k, v in stats.items() if k != "errors"}}
        conn.capabilities = adapter.capabilities.as_dict()
        holdings = db.scalars(select(Holding).where(Holding.user_id == user.id, Holding.is_demo == False)).all()  # noqa: E712
        P.snapshot_today(db, user, holdings)
        db.commit()
        return stats
    except BrokerAuthError as exc:
        conn.status = "expired"
        conn.last_sync_status = "auth_failed"
        conn.last_error = str(exc)
        db.commit()
        raise
    except BrokerError as exc:
        conn.status = "error"
        conn.last_sync_status = "failed"
        conn.last_error = str(exc)
        db.commit()
        raise


def import_transactions(db: Session, user: User, rows: list[ImportedTransaction], source: str, is_demo: bool, instrument_type: str = "EQ", exchange: str = "NSE") -> dict:
    imported = skipped = 0
    unresolved: list[str] = []
    for r in rows:
        inst = None
        if r.isin:
            inst = db.scalar(select(Instrument).where(Instrument.isin == r.isin))
        if inst is None:
            inst = db.scalar(select(Instrument).where(Instrument.symbol == r.symbol.upper()))
        if inst is None:
            inst = db.scalar(select(Instrument).where(Instrument.name.ilike(f"%{r.symbol[:25]}%")))
        if inst is None:
            inst = get_or_create_instrument(db, r.symbol.upper()[:40], exchange if instrument_type != "MF" else "MF", r.isin, name=r.symbol, instrument_type=instrument_type)
            unresolved.append(r.symbol)
        h = dedupe_hash(user.id, [source, inst.id, r.txn_type, f"{r.quantity:.4f}", f"{r.price:.4f}", r.trade_date.isoformat()])
        if db.scalar(select(Transaction.id).where(Transaction.user_id == user.id, Transaction.dedupe_hash == h)):
            skipped += 1
            continue
        db.add(
            Transaction(
                user_id=user.id, instrument_id=inst.id, txn_type=r.txn_type, quantity=r.quantity, price=r.price, amount=r.amount, fees=r.fees,
                trade_date=r.trade_date, source=source, dedupe_hash=h, is_demo=is_demo,
            )
        )
        imported += 1
    db.flush()
    P.rebuild_holdings_from_transactions(db, user.id, is_demo, source="import")
    P.rebuild_snapshots(db, user)
    db.commit()
    return {"imported": imported, "skipped_duplicates": skipped, "new_instruments": sorted(set(unresolved))}
