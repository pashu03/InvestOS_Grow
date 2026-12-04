from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.api.deps import DB, CurrentUser, Market
from app.models import Holding, Instrument, MutualFundScheme, PriceBar, SIP
from app.services import portfolio as P

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


def _holdings(db, user, market):
    return [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]


@router.get("/summary")
def summary(user: CurrentUser, db: DB, market: Market):
    s = P.portfolio_summary(db, user, market)
    db.commit()
    return s


@router.get("/holdings")
def holdings(user: CurrentUser, db: DB, market: Market, asset_class: str | None = None, sort: str = "current_value", order: str = "desc"):
    rows = P.holding_rows(_holdings(db, user, market))
    if asset_class:
        rows = [r for r in rows if r["asset_class"] == asset_class]
    if sort in rows[0] if rows else False:
        rows.sort(key=lambda r: (r.get(sort) is None, r.get(sort)), reverse=(order == "desc"))
    db.commit()
    return {"items": rows, "count": len(rows), "is_demo": P.is_demo_for(user)}


@router.get("/holdings/{holding_id}")
def holding_detail(holding_id: str, user: CurrentUser, db: DB, market: Market):
    h = db.get(Holding, holding_id)
    if not h or h.user_id != user.id:
        raise HTTPException(status_code=404, detail="Holding not found")
    rows = P.holding_rows([h])
    row = rows[0] if rows else None
    from app.models import Transaction

    txns = db.scalars(select(Transaction).where(Transaction.user_id == user.id, Transaction.instrument_id == h.instrument_id, Transaction.is_demo == h.is_demo).order_by(Transaction.trade_date.desc())).all()
    return {
        "holding": row,
        "instrument": {"id": h.instrument.id, "symbol": h.instrument.symbol, "name": h.instrument.name, "sector": h.instrument.sector, "industry": h.instrument.industry, "meta": h.instrument.meta},
        "transactions": [{"id": t.id, "date": t.trade_date.isoformat(), "type": t.txn_type, "quantity": t.quantity, "price": t.price, "amount": t.amount, "fees": t.fees, "source": t.source} for t in txns],
        "history": market.history(h.instrument, date.today().replace(year=date.today().year - 1)),
    }


@router.get("/performance")
def performance(user: CurrentUser, db: DB, range: str = Query("1Y", pattern="^(1D|1W|1M|3M|6M|1Y|3Y|ALL|CUSTOM)$"), start: date | None = None, end: date | None = None):
    if range == "CUSTOM" and not start:
        raise HTTPException(status_code=422, detail="start is required for CUSTOM range")
    return P.performance_series(db, user, range if range != "CUSTOM" else "ALL", start, end)


@router.get("/allocation")
def allocation(user: CurrentUser, db: DB, market: Market):
    return P.allocation_report(_holdings(db, user, market))


@router.get("/movers")
def movers(user: CurrentUser, db: DB, market: Market, n: int = 5):
    return P.top_movers(P.holding_rows(_holdings(db, user, market)), n)


@router.get("/upcoming")
def upcoming(user: CurrentUser, db: DB, market: Market, days: int = 45):
    return P.upcoming_events(db, user, _holdings(db, user, market), days)


@router.get("/dividends")
def dividends(user: CurrentUser, db: DB):
    return P.dividend_report(db, user)


@router.get("/tax")
def tax(user: CurrentUser, db: DB, market: Market):
    return P.tax_report(db, user, _holdings(db, user, market))


@router.get("/overlap")
def overlap(user: CurrentUser, db: DB, market: Market):
    return P.mf_overlap_report(db, _holdings(db, user, market))


@router.get("/mutual-funds")
def mutual_funds(user: CurrentUser, db: DB, market: Market):
    holdings = [h for h in _holdings(db, user, market) if h.instrument.instrument_type == "MF"]
    is_demo = P.is_demo_for(user)
    sips = db.scalars(select(SIP).where(SIP.user_id == user.id, SIP.is_demo == is_demo).order_by(SIP.next_date)).all()
    out = []
    for h in holdings:
        scheme = db.scalar(select(MutualFundScheme).where(MutualFundScheme.instrument_id == h.instrument_id))
        if scheme and not is_demo:
            market.refresh_mf_nav(scheme)
        row = P.holding_rows([h])[0]
        row.update(
            {
                "scheme_code": scheme.scheme_code if scheme else None, "amc": scheme.amc if scheme else None, "category": scheme.category if scheme else None,
                "nav": scheme.nav if scheme else h.current_price, "nav_date": scheme.nav_date.isoformat() if scheme and scheme.nav_date else None,
                "expense_ratio": scheme.expense_ratio if scheme else None, "aum_crore": scheme.aum_crore if scheme else None, "risk_label": scheme.risk_label if scheme else None,
                "benchmark": scheme.benchmark if scheme else None, "top_holdings": [{"name": c.constituent_name, "weight_pct": c.weight_pct, "sector": c.sector} for c in sorted(scheme.constituents, key=lambda c: c.weight_pct, reverse=True)[:10]] if scheme else [],
            }
        )
        out.append(row)
    db.commit()
    return {
        "funds": out,
        "sips": [{"id": s.id, "instrument_id": s.instrument_id, "name": s.instrument.name, "symbol": s.instrument.symbol, "amount": s.amount, "frequency": s.frequency, "day_of_month": s.day_of_month, "next_date": s.next_date.isoformat(), "status": s.status} for s in sips],
        "monthly_sip_total": round(sum(s.amount for s in sips if s.status == "active"), 2),
    }


@router.get("/snapshot-rebuild")
def snapshot_rebuild(user: CurrentUser, db: DB):
    n = P.rebuild_snapshots(db, user)
    db.commit()
    return {"rebuilt_days": n}
