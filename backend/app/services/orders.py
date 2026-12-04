"""Order management: previews, risk checks, paper execution, gated live execution.

Safety model
------------
* `read_only`  : nothing can be placed.
* `paper`      : orders fill against the latest price into the paper ledger.
* `live`       : requires ALLOW_LIVE_TRADING=true on the server AND
                 user.trading_mode == "live" AND an explicit `confirm=True`
                 with a matching preview token. The AI assistant has no code
                 path into this module.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import BrokerConnection, Holding, Instrument, Order, Transaction, User
from app.services import portfolio as P
from app.services.analytics.charges import estimate_charges
from app.services.brokers import BrokerError, OrderRequest
from app.services.market.service import MarketDataService
from app.services.sync import adapter_for, dedupe_hash, ensure_token


class OrderError(Exception):
    pass


MAX_ORDER_VALUE = 10_00_000.0  # per order sanity limit
MAX_PORTFOLIO_PCT = 25.0  # single buy cannot take a position above this share


def effective_mode(user: User) -> str:
    """User's chosen mode capped by server permissions.

    With the INVESTOS_MODE master switch set, the server preset decides: `live` makes
    trading live for every user who has not explicitly chosen read-only; `demo` and
    `connected` give paper trading. A user's read-only choice is always honoured.
    """
    if settings.INVESTOS_MODE:
        if user.trading_mode == "read_only":
            return "read_only"
        return "live" if settings.INVESTOS_MODE == "live" else "paper"
    mode = user.trading_mode
    if mode == "live" and not settings.ALLOW_LIVE_TRADING:
        return "paper" if settings.ALLOW_PAPER_TRADING else "read_only"
    if mode == "paper" and not settings.ALLOW_PAPER_TRADING:
        return "read_only"
    return mode


def _preview_token(payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hmac.new(settings.SECRET_KEY.encode(), raw.encode(), hashlib.sha256).hexdigest()[:32]


def preview_order(db: Session, user: User, market: MarketDataService, inst: Instrument, side: str, quantity: int, order_type: str, price: float | None, trigger_price: float | None, product: str = "CNC") -> dict:
    mode = effective_mode(user)
    if mode == "read_only":
        raise OrderError("Trading is disabled in read-only mode. Switch to paper trading in Settings.")
    if quantity <= 0 or quantity != int(quantity):
        raise OrderError("Quantity must be a positive whole number.")
    if inst.instrument_type not in ("EQ", "ETF"):
        raise OrderError("Only exchange-traded instruments can be ordered here. Use SIPs for mutual funds.")
    if order_type in ("LIMIT", "SL") and not price:
        raise OrderError("Limit price is required for LIMIT / SL orders.")
    if order_type in ("SL", "SL_M") and not trigger_price:
        raise OrderError("Trigger price is required for stop-loss orders.")
    q = market.quote(inst, live=(mode == "live"))
    ltp = q.get("last_price") or 0.0
    ref_price = price if order_type in ("LIMIT", "SL") and price else ltp
    if ref_price <= 0:
        raise OrderError("No price available for this instrument right now.")
    value = ref_price * quantity
    charges = estimate_charges(side, quantity, ref_price, inst.exchange)
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str, blocking: bool = True):
        checks.append({"name": name, "ok": ok, "detail": detail, "blocking": blocking})

    is_demo = P.is_demo_for(user)
    holdings = {h.instrument_id: h for h in db.scalars(select(Holding).where(Holding.user_id == user.id, Holding.is_demo == (mode == "paper" and is_demo))).all()}
    cash = _cash_for_mode(db, user, mode)
    port_value = sum(h.current_value for h in holdings.values())
    check("order_value_limit", value <= MAX_ORDER_VALUE, f"Order value ₹{value:,.0f} vs limit ₹{MAX_ORDER_VALUE:,.0f}")
    if side == "BUY":
        check("sufficient_funds", charges["net_amount"] <= cash, f"Needs ₹{charges['net_amount']:,.0f}; available ₹{cash:,.0f}")
        new_pos = (holdings[inst.id].current_value if inst.id in holdings else 0.0) + value
        pct = new_pos / (port_value + value) * 100.0 if (port_value + value) else 0.0
        check("concentration", pct <= MAX_PORTFOLIO_PCT, f"Position would be {pct:.1f}% of portfolio (limit {MAX_PORTFOLIO_PCT:.0f}%)", blocking=False)
    else:
        held = holdings[inst.id].quantity if inst.id in holdings else 0
        check("sufficient_holdings", quantity <= held, f"Selling {quantity}; you hold {held:g}")
    if price and ltp:
        dev = abs(price - ltp) / ltp * 100.0
        check("price_sanity", dev <= 20.0, f"Limit price is {dev:.1f}% away from LTP ₹{ltp:,.2f}")
    # Duplicate guard: same instrument/side/qty within 2 minutes
    recent = db.scalar(
        select(Order).where(Order.user_id == user.id, Order.instrument_id == inst.id, Order.side == side, Order.quantity == quantity, Order.mode == mode, Order.created_at >= datetime.now(UTC).replace(microsecond=0) - __import__("datetime").timedelta(minutes=2))
    )
    check("duplicate_order", recent is None, "A similar order was placed in the last 2 minutes" if recent else "No recent duplicate", blocking=False)
    payload = {"user": user.id, "inst": inst.id, "side": side, "qty": quantity, "type": order_type, "price": price, "trigger": trigger_price, "mode": mode, "day": date.today().isoformat()}
    return {
        "mode": mode,
        "instrument": {"id": inst.id, "symbol": inst.symbol, "name": inst.name, "exchange": inst.exchange},
        "side": side,
        "quantity": quantity,
        "order_type": order_type,
        "product": product,
        "price": price,
        "trigger_price": trigger_price,
        "reference_price": ref_price,
        "ltp": ltp,
        "ltp_source": q.get("source"),
        "estimated_value": round(value, 2),
        "charges": charges,
        "available_cash": round(cash, 2),
        "checks": checks,
        "can_place": all(c["ok"] for c in checks if c["blocking"]),
        "preview_token": _preview_token(payload),
        "warning": "LIVE order: real money will be used." if mode == "live" else "Paper order: simulated fill, no real money.",
    }


def _cash_for_mode(db: Session, user: User, mode: str) -> float:
    pref = user.preferences or {}
    if mode == "paper":
        return float(pref.get("paper_cash", 2_00_000.0))
    return P._available_cash(db, user)


def place_order(db: Session, user: User, market: MarketDataService, inst: Instrument, side: str, quantity: int, order_type: str, price: float | None, trigger_price: float | None, product: str, preview_token: str, confirm: bool, idempotency_key: str | None = None) -> Order:
    prev = preview_order(db, user, market, inst, side, quantity, order_type, price, trigger_price, product)
    if not hmac.compare_digest(prev["preview_token"], preview_token or ""):
        raise OrderError("Preview expired or changed. Please review the order again.")
    if not prev["can_place"]:
        failed = [c["detail"] for c in prev["checks"] if c["blocking"] and not c["ok"]]
        raise OrderError("Order blocked: " + "; ".join(failed))
    if not confirm:
        raise OrderError("Explicit confirmation is required.")
    mode = prev["mode"]
    idem = idempotency_key or f"{preview_token}-{secrets.token_hex(4)}"
    existing = db.scalar(select(Order).where(Order.user_id == user.id, Order.idempotency_key == idem))
    if existing:
        return existing
    order = Order(
        user_id=user.id, instrument_id=inst.id, mode=mode, side=side, order_type=order_type, product=product, quantity=quantity, price=price, trigger_price=trigger_price,
        idempotency_key=idem, preview=prev, confirmed_by_user=True, placed_at=datetime.now(UTC), reference_id=f"IOS{secrets.token_hex(4).upper()}",
    )
    db.add(order)
    db.flush()
    if mode == "paper":
        _fill_paper(db, user, order, prev)
    else:
        _place_live(db, user, order)
    db.commit()
    return order


def _fill_paper(db: Session, user: User, order: Order, prev: dict) -> None:
    fill_px = prev["reference_price"]
    if order.order_type == "LIMIT" and order.price:
        ltp = prev["ltp"]
        marketable = (order.side == "BUY" and order.price >= ltp) or (order.side == "SELL" and order.price <= ltp)
        if not marketable:
            order.status = "OPEN"
            order.remark = "Paper limit order resting until price is reached."
            return
        fill_px = order.price
    if order.order_type in ("SL", "SL_M"):
        order.status = "TRIGGER_PENDING"
        order.remark = "Paper stop order waiting for trigger."
        return
    charges = estimate_charges(order.side, order.quantity, fill_px, order.instrument.exchange)
    order.status = "EXECUTED"
    order.filled_quantity = order.quantity
    order.average_fill_price = fill_px
    order.executed_at = datetime.now(UTC)
    order.remark = "Simulated fill at reference price."
    is_demo = P.is_demo_for(user)
    pref = dict(user.preferences or {})
    cash = float(pref.get("paper_cash", 2_00_000.0))
    pref["paper_cash"] = round(cash - charges["net_amount"] if order.side == "BUY" else cash + charges["net_amount"], 2)
    user.preferences = pref
    db.add(
        Transaction(
            user_id=user.id, instrument_id=order.instrument_id, txn_type="buy" if order.side == "BUY" else "sell", quantity=order.quantity, price=fill_px, amount=round(order.quantity * fill_px, 2),
            fees=charges["total"], trade_date=date.today(), source="paper", external_id=order.id, dedupe_hash=dedupe_hash(user.id, ["paper", order.id]), is_demo=is_demo, notes=f"Paper order {order.reference_id}",
        )
    )
    db.flush()
    P.rebuild_holdings_from_transactions(db, user.id, is_demo, source="paper")
    from app.services.market.service import MarketDataService

    P.refresh_holding_prices(db, user, MarketDataService(db), live=False)


def _place_live(db: Session, user: User, order: Order) -> None:
    if not settings.ALLOW_LIVE_TRADING:
        raise OrderError("Live trading is disabled on this server.")
    conn = db.scalar(select(BrokerConnection).where(BrokerConnection.user_id == user.id, BrokerConnection.status == "connected"))
    if conn is None:
        raise OrderError("No connected broker account.")
    adapter = adapter_for(conn)
    ensure_token(db, conn, adapter)
    try:
        res = adapter.place_order(
            OrderRequest(symbol=order.instrument.symbol, exchange=order.instrument.exchange, side=order.side, quantity=order.quantity, order_type=order.order_type, product=order.product, validity=order.validity, price=order.price, trigger_price=order.trigger_price, reference_id=order.reference_id)
        )
    except BrokerError as exc:
        order.status = "FAILED"
        order.remark = str(exc)
        return
    order.broker_connection_id = conn.id
    order.broker_order_id = res.broker_order_id
    order.status = res.status
    order.remark = res.remark


def cancel_order(db: Session, user: User, order: Order) -> Order:
    if order.status in ("EXECUTED", "COMPLETED", "CANCELLED", "FAILED", "REJECTED"):
        raise OrderError(f"Order is already {order.status.lower()}.")
    if order.mode == "paper":
        order.status = "CANCELLED"
        order.remark = "Cancelled by user (paper)."
    else:
        conn = db.get(BrokerConnection, order.broker_connection_id) if order.broker_connection_id else None
        if conn is None or not order.broker_order_id:
            raise OrderError("Broker order reference missing.")
        adapter = adapter_for(conn)
        ensure_token(db, conn, adapter)
        res = adapter.cancel_order(order.broker_order_id)
        order.status = res.get("order_status", "CANCELLATION_REQUESTED")
    db.commit()
    return order


def modify_order(db: Session, user: User, order: Order, quantity: int | None, price: float | None, trigger_price: float | None) -> Order:
    if order.status not in ("OPEN", "NEW", "ACKED", "TRIGGER_PENDING", "APPROVED"):
        raise OrderError(f"Order in status {order.status} cannot be modified.")
    if quantity:
        order.quantity = quantity
    if price is not None:
        order.price = price
    if trigger_price is not None:
        order.trigger_price = trigger_price
    if order.mode == "live":
        conn = db.get(BrokerConnection, order.broker_connection_id)
        adapter = adapter_for(conn)
        ensure_token(db, conn, adapter)
        res = adapter.modify_order(order.broker_order_id, order.quantity, order.order_type, order.price, order.trigger_price)
        order.status = res.get("order_status", "MODIFICATION_REQUESTED")
    order.remark = "Modified by user."
    db.commit()
    return order


def process_resting_paper_orders(db: Session, user: User, market: MarketDataService) -> int:
    """Fill resting paper LIMIT / SL orders whose conditions are now met."""
    filled = 0
    resting = db.scalars(select(Order).where(Order.user_id == user.id, Order.mode == "paper", Order.status.in_(["OPEN", "TRIGGER_PENDING"]))).all()
    for o in resting:
        q = market.quote(o.instrument)
        ltp = q.get("last_price") or 0
        if not ltp:
            continue
        hit = False
        if o.status == "OPEN" and o.price:
            hit = (o.side == "BUY" and ltp <= o.price) or (o.side == "SELL" and ltp >= o.price)
        elif o.status == "TRIGGER_PENDING" and o.trigger_price:
            hit = (o.side == "BUY" and ltp >= o.trigger_price) or (o.side == "SELL" and ltp <= o.trigger_price)
        if hit:
            prev = {"reference_price": o.price or ltp, "ltp": ltp}
            o.order_type = "MARKET"
            _fill_paper(db, user, o, prev)
            filled += 1
    if filled:
        db.commit()
    return filled
