from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.api.deps import DB, CurrentUser, Market, audit
from app.models import Instrument, Order
from app.services import orders as O
from app.services.analytics.charges import estimate_charges

router = APIRouter(prefix="/orders", tags=["orders"])


class PreviewIn(BaseModel):
    instrument_id: str
    side: str = Field(pattern="^(BUY|SELL)$")
    quantity: int = Field(gt=0, le=100000)
    order_type: str = Field(default="MARKET", pattern="^(MARKET|LIMIT|SL|SL_M)$")
    product: str = Field(default="CNC", pattern="^(CNC|MIS)$")
    price: float | None = Field(default=None, gt=0)
    trigger_price: float | None = Field(default=None, gt=0)


class PlaceIn(PreviewIn):
    preview_token: str
    confirm: bool = False
    idempotency_key: str | None = Field(default=None, max_length=64)


class ModifyIn(BaseModel):
    quantity: int | None = Field(default=None, gt=0)
    price: float | None = Field(default=None, gt=0)
    trigger_price: float | None = Field(default=None, gt=0)


def _out(o: Order) -> dict:
    return {
        "id": o.id, "mode": o.mode, "symbol": o.instrument.symbol, "name": o.instrument.name, "instrument_id": o.instrument_id, "side": o.side, "order_type": o.order_type, "product": o.product,
        "quantity": o.quantity, "price": o.price, "trigger_price": o.trigger_price, "status": o.status, "filled_quantity": o.filled_quantity, "average_fill_price": o.average_fill_price,
        "broker_order_id": o.broker_order_id, "reference_id": o.reference_id, "remark": o.remark, "charges": (o.preview or {}).get("charges"), "placed_at": o.placed_at.isoformat() if o.placed_at else None,
        "executed_at": o.executed_at.isoformat() if o.executed_at else None, "created_at": o.created_at.isoformat(),
    }


@router.get("/mode")
def mode(user: CurrentUser):
    from app.core.config import settings

    return {"trading_mode": user.trading_mode, "effective_mode": O.effective_mode(user), "paper_allowed": settings.ALLOW_PAPER_TRADING, "live_allowed": settings.ALLOW_LIVE_TRADING, "paper_cash": (user.preferences or {}).get("paper_cash", 2_00_000.0)}


@router.post("/preview")
def preview(body: PreviewIn, user: CurrentUser, db: DB, market: Market):
    inst = db.get(Instrument, body.instrument_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Instrument not found")
    try:
        return O.preview_order(db, user, market, inst, body.side, body.quantity, body.order_type, body.price, body.trigger_price, body.product)
    except O.OrderError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("", status_code=201)
def place(body: PlaceIn, user: CurrentUser, request: Request, db: DB, market: Market):
    inst = db.get(Instrument, body.instrument_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Instrument not found")
    try:
        o = O.place_order(db, user, market, inst, body.side, body.quantity, body.order_type, body.price, body.trigger_price, body.product, body.preview_token, body.confirm, body.idempotency_key)
    except O.OrderError as exc:
        audit(db, request, user.id, "order.rejected", "order", None, {"reason": str(exc), "symbol": inst.symbol})
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc))
    audit(db, request, user.id, f"order.placed_{o.mode}", "order", o.id, {"symbol": inst.symbol, "side": o.side, "qty": o.quantity, "status": o.status})
    db.commit()
    return _out(o)


@router.get("")
def list_orders(user: CurrentUser, db: DB, market: Market, page: int = 1, page_size: int = Query(50, le=200), mode: str | None = None, status: str | None = None):
    O.process_resting_paper_orders(db, user, market)
    q = select(Order).where(Order.user_id == user.id)
    if mode:
        q = q.where(Order.mode == mode)
    if status:
        q = q.where(Order.status == status)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = db.scalars(q.order_by(Order.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [_out(o) for o in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/{order_id}")
def get_order(order_id: str, user: CurrentUser, db: DB):
    o = db.get(Order, order_id)
    if not o or o.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    return _out(o)


@router.post("/{order_id}/cancel")
def cancel(order_id: str, user: CurrentUser, request: Request, db: DB):
    o = db.get(Order, order_id)
    if not o or o.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    try:
        o = O.cancel_order(db, user, o)
    except O.OrderError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    audit(db, request, user.id, "order.cancelled", "order", o.id)
    db.commit()
    return _out(o)


@router.patch("/{order_id}")
def modify(order_id: str, body: ModifyIn, user: CurrentUser, request: Request, db: DB):
    o = db.get(Order, order_id)
    if not o or o.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    try:
        o = O.modify_order(db, user, o, body.quantity, body.price, body.trigger_price)
    except O.OrderError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    audit(db, request, user.id, "order.modified", "order", o.id)
    db.commit()
    return _out(o)


@router.get("/charges/estimate")
def charges(side: str, quantity: int, price: float, exchange: str = "NSE"):
    return estimate_charges(side, quantity, price, exchange)


@router.post("/paper/reset")
def reset_paper(user: CurrentUser, request: Request, db: DB, cash: float = 2_00_000.0):
    prefs = dict(user.preferences or {})
    prefs["paper_cash"] = max(0.0, min(cash, 1e8))
    user.preferences = prefs
    audit(db, request, user.id, "order.paper_reset", meta={"cash": prefs["paper_cash"]})
    db.commit()
    return {"paper_cash": prefs["paper_cash"]}
