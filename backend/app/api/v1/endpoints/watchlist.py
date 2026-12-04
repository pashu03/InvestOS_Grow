from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DB, CurrentUser, Market, audit
from app.models import Instrument, PriceAlert, Watchlist, WatchlistItem

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


class WatchlistIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class ItemIn(BaseModel):
    instrument_id: str
    target_price: float | None = None
    notes: str | None = Field(default=None, max_length=300)


class AlertIn(BaseModel):
    instrument_id: str
    condition: str = Field(pattern="^(above|below)$")
    threshold: float = Field(gt=0)
    note: str | None = Field(default=None, max_length=200)


def _default(db, user) -> Watchlist:
    wl = db.scalar(select(Watchlist).where(Watchlist.user_id == user.id).order_by(Watchlist.is_default.desc(), Watchlist.created_at))
    if wl is None:
        wl = Watchlist(user_id=user.id, name="My Watchlist", is_default=True)
        db.add(wl)
        db.commit()
    return wl


@router.get("")
def list_watchlists(user: CurrentUser, db: DB, market: Market):
    _default(db, user)
    out = []
    for wl in db.scalars(select(Watchlist).where(Watchlist.user_id == user.id).order_by(Watchlist.created_at)).all():
        items = []
        for it in wl.items:
            q = market.quote(it.instrument)
            items.append({"id": it.id, "instrument_id": it.instrument_id, "symbol": it.instrument.symbol, "name": it.instrument.name, "exchange": it.instrument.exchange, "asset_class": it.instrument.asset_class, "sector": it.instrument.sector, "last_price": q.get("last_price"), "day_change": q.get("day_change"), "day_change_pct": q.get("day_change_pct"), "week_52_high": q.get("week_52_high"), "week_52_low": q.get("week_52_low"), "target_price": it.target_price, "notes": it.notes, "source": q.get("source")})
        out.append({"id": wl.id, "name": wl.name, "is_default": wl.is_default, "items": items})
    return {"watchlists": out}


@router.post("", status_code=201)
def create_watchlist(body: WatchlistIn, user: CurrentUser, db: DB):
    wl = Watchlist(user_id=user.id, name=body.name)
    db.add(wl)
    db.commit()
    return {"id": wl.id, "name": wl.name}


@router.delete("/{watchlist_id}", status_code=204)
def delete_watchlist(watchlist_id: str, user: CurrentUser, db: DB):
    wl = db.get(Watchlist, watchlist_id)
    if not wl or wl.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(wl)
    db.commit()


@router.post("/{watchlist_id}/items", status_code=201)
def add_item(watchlist_id: str, body: ItemIn, user: CurrentUser, db: DB):
    wl = db.get(Watchlist, watchlist_id)
    if not wl or wl.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    if not db.get(Instrument, body.instrument_id):
        raise HTTPException(status_code=404, detail="Instrument not found")
    if db.scalar(select(WatchlistItem).where(WatchlistItem.watchlist_id == wl.id, WatchlistItem.instrument_id == body.instrument_id)):
        raise HTTPException(status_code=409, detail="Already in watchlist")
    it = WatchlistItem(watchlist_id=wl.id, instrument_id=body.instrument_id, target_price=body.target_price, notes=body.notes)
    db.add(it)
    db.commit()
    return {"id": it.id}


@router.delete("/{watchlist_id}/items/{item_id}", status_code=204)
def remove_item(watchlist_id: str, item_id: str, user: CurrentUser, db: DB):
    it = db.get(WatchlistItem, item_id)
    if not it or it.watchlist.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(it)
    db.commit()


# ---- price alerts -------------------------------------------------------
@router.get("/alerts")
def list_alerts(user: CurrentUser, db: DB, market: Market):
    rows = db.scalars(select(PriceAlert).where(PriceAlert.user_id == user.id).order_by(PriceAlert.created_at.desc())).all()
    return {"items": [{"id": a.id, "instrument_id": a.instrument_id, "symbol": a.instrument.symbol, "name": a.instrument.name, "condition": a.condition, "threshold": a.threshold, "status": a.status, "note": a.note, "last_price": market.quote(a.instrument).get("last_price"), "triggered_at": a.triggered_at.isoformat() if a.triggered_at else None} for a in rows]}


@router.post("/alerts", status_code=201)
def create_alert(body: AlertIn, user: CurrentUser, request: Request, db: DB):
    if not db.get(Instrument, body.instrument_id):
        raise HTTPException(status_code=404, detail="Instrument not found")
    a = PriceAlert(user_id=user.id, instrument_id=body.instrument_id, condition=body.condition, threshold=body.threshold, note=body.note)
    db.add(a)
    audit(db, request, user.id, "alert.created", "alert", a.id)
    db.commit()
    return {"id": a.id}


@router.delete("/alerts/{alert_id}", status_code=204)
def delete_alert(alert_id: str, user: CurrentUser, db: DB):
    a = db.get(PriceAlert, alert_id)
    if not a or a.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(a)
    db.commit()
