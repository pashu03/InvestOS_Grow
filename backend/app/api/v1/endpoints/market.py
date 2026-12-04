from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import or_, select

from app.api.deps import DB, CurrentUser, Market
from app.models import CorporateAction, Instrument, MutualFundScheme, PriceBar
from app.services import portfolio as P
from app.services.market.service import start_for_range

router = APIRouter(prefix="/market", tags=["market"])


def _inst_out(i: Instrument) -> dict:
    return {"id": i.id, "symbol": i.symbol, "name": i.name, "exchange": i.exchange, "isin": i.isin, "instrument_type": i.instrument_type, "asset_class": i.asset_class, "sector": i.sector, "industry": i.industry, "market_cap": i.market_cap_category}


@router.get("/indices")
def indices(user: CurrentUser, market: Market):
    return {"items": market.indices(live=not P.is_demo_for(user)), "is_demo": P.is_demo_for(user)}


@router.get("/search")
def search(q: str = Query(min_length=1, max_length=40), user: CurrentUser = None, db: DB = None, limit: int = 15):
    like = f"%{q}%"
    rows = db.scalars(select(Instrument).where(Instrument.instrument_type != "INDEX", or_(Instrument.symbol.ilike(like), Instrument.name.ilike(like), Instrument.isin.ilike(like))).order_by(Instrument.symbol).limit(limit)).all()
    return {"items": [_inst_out(i) for i in rows]}


@router.get("/instruments/{symbol}")
def instrument(symbol: str, user: CurrentUser, db: DB, market: Market):
    inst = db.scalar(select(Instrument).where(Instrument.symbol == symbol.upper(), Instrument.instrument_type != "INDEX"))
    if not inst:
        raise HTTPException(status_code=404, detail="Instrument not found")
    q = market.quote(inst, live=not P.is_demo_for(user))
    scheme = db.scalar(select(MutualFundScheme).where(MutualFundScheme.instrument_id == inst.id)) if inst.instrument_type == "MF" else None
    actions = db.scalars(select(CorporateAction).where(CorporateAction.instrument_id == inst.id).order_by(CorporateAction.ex_date.desc()).limit(10)).all()
    return {
        "instrument": _inst_out(inst),
        "quote": q,
        "fundamentals": {k: v for k, v in (inst.meta or {}).items() if k != "is_demo"},
        "is_demo_fundamentals": bool((inst.meta or {}).get("is_demo")),
        "scheme": {"scheme_code": scheme.scheme_code, "amc": scheme.amc, "category": scheme.category, "nav": scheme.nav, "nav_date": scheme.nav_date.isoformat() if scheme.nav_date else None, "expense_ratio": scheme.expense_ratio, "aum_crore": scheme.aum_crore, "risk_label": scheme.risk_label, "benchmark": scheme.benchmark, "constituents": [{"name": c.constituent_name, "weight_pct": c.weight_pct, "sector": c.sector} for c in scheme.constituents]} if scheme else None,
        "corporate_actions": [{"type": a.action_type, "ex_date": a.ex_date.isoformat(), "details": a.details} for a in actions],
    }


@router.get("/instruments/{symbol}/history")
def history(symbol: str, user: CurrentUser, db: DB, market: Market, range: str = "1Y", start: date | None = None, end: date | None = None):
    inst = db.scalar(select(Instrument).where(Instrument.symbol == symbol.upper()))
    if not inst:
        raise HTTPException(status_code=404, detail="Instrument not found")
    end = end or date.today()
    start = start or start_for_range(range, end)
    bars = market.history(inst, start, end)
    return {"symbol": inst.symbol, "range": range, "bars": bars, "indicators": _indicators(bars), "source": "demo" if P.is_demo_for(user) else "eod/groww"}


def _indicators(bars: list[dict]) -> dict:
    closes = [b["close"] for b in bars]
    n = len(closes)
    if n < 15:
        return {}
    import numpy as np

    c = np.asarray(closes, dtype=float)

    def sma(w):
        if n < w:
            return []
        s = np.convolve(c, np.ones(w) / w, mode="valid")
        return [None] * (w - 1) + [round(float(x), 2) for x in s]

    def ema(w):
        k = 2 / (w + 1)
        out = [c[0]]
        for x in c[1:]:
            out.append(x * k + out[-1] * (1 - k))
        return [round(float(x), 2) for x in out]

    delta = np.diff(c)
    gain = np.where(delta > 0, delta, 0.0)
    loss = np.where(delta < 0, -delta, 0.0)
    rsi = [None] * 14
    ag, al = gain[:14].mean(), loss[:14].mean()
    for i in range(14, len(delta)):
        ag = (ag * 13 + gain[i]) / 14
        al = (al * 13 + loss[i]) / 14
        rs = ag / al if al else 0
        rsi.append(round(100 - 100 / (1 + rs), 2) if al else 100.0)
    rsi.append(None) if len(rsi) < n else None
    e12, e26 = np.array(ema(12)), np.array(ema(26))
    macd = e12 - e26
    signal = ema(9) if False else None
    k = 2 / 10
    sig = [macd[0]]
    for x in macd[1:]:
        sig.append(x * k + sig[-1] * (1 - k))
    return {
        "sma_20": sma(20), "sma_50": sma(50), "sma_200": sma(200), "ema_20": ema(20),
        "rsi_14": rsi[:n], "macd": [round(float(x), 3) for x in macd], "macd_signal": [round(float(x), 3) for x in sig],
        "bollinger": _bollinger(c),
    }


def _bollinger(c, w: int = 20):
    import numpy as np

    if len(c) < w:
        return None
    upper, lower = [None] * (w - 1), [None] * (w - 1)
    for i in range(w - 1, len(c)):
        win = c[i - w + 1 : i + 1]
        m, s = win.mean(), win.std()
        upper.append(round(float(m + 2 * s), 2))
        lower.append(round(float(m - 2 * s), 2))
    return {"upper": upper, "lower": lower}


@router.get("/screener")
def screener(user: CurrentUser, db: DB, market: Market, sector: str | None = None, market_cap: str | None = None, min_pe: float | None = None, max_pe: float | None = None, min_roe: float | None = None, max_de: float | None = None, min_div_yield: float | None = None, sort: str = "market_cap", limit: int = 50):
    q = select(Instrument).where(Instrument.instrument_type == "EQ")
    if sector:
        q = q.where(Instrument.sector == sector)
    if market_cap:
        q = q.where(Instrument.market_cap_category == market_cap)
    rows = []
    for i in db.scalars(q).all():
        f = i.meta or {}
        if min_pe is not None and (f.get("pe") is None or f["pe"] < min_pe):
            continue
        if max_pe is not None and (f.get("pe") is None or f["pe"] > max_pe):
            continue
        if min_roe is not None and (f.get("roe") is None or f["roe"] < min_roe):
            continue
        if max_de is not None and (f.get("debt_to_equity") is not None and f["debt_to_equity"] > max_de):
            continue
        if min_div_yield is not None and (f.get("dividend_yield") is None or f["dividend_yield"] < min_div_yield):
            continue
        quote = market.quote(i)
        rows.append({**_inst_out(i), "last_price": quote.get("last_price"), "day_change_pct": quote.get("day_change_pct"), "pe": f.get("pe"), "pb": f.get("pb"), "roe": f.get("roe"), "debt_to_equity": f.get("debt_to_equity"), "dividend_yield": f.get("dividend_yield"), "market_cap_crore": f.get("market_cap"), "beta": f.get("beta")})
    key = {"market_cap": "market_cap_crore", "pe": "pe", "roe": "roe", "day_change": "day_change_pct", "div_yield": "dividend_yield"}.get(sort, "market_cap_crore")
    rows.sort(key=lambda r: (r.get(key) is None, -(r.get(key) or 0)))
    sectors = sorted({i.sector for i in db.scalars(select(Instrument).where(Instrument.instrument_type == "EQ")).all() if i.sector})
    return {"items": rows[:limit], "sectors": sectors, "is_demo": P.is_demo_for(user)}


@router.get("/sectors/heatmap")
def sector_heatmap(user: CurrentUser, db: DB, market: Market):
    buckets: dict[str, list] = {}
    for i in db.scalars(select(Instrument).where(Instrument.instrument_type == "EQ")).all():
        q = market.quote(i)
        buckets.setdefault(i.sector or "Other", []).append({"symbol": i.symbol, "name": i.name, "change_pct": q.get("day_change_pct") or 0.0, "market_cap": (i.meta or {}).get("market_cap") or 1})
    out = []
    for sec, items in buckets.items():
        w = sum(x["market_cap"] for x in items) or 1
        out.append({"sector": sec, "change_pct": round(sum(x["change_pct"] * x["market_cap"] for x in items) / w, 2), "market_cap": w, "stocks": sorted(items, key=lambda x: x["market_cap"], reverse=True)})
    out.sort(key=lambda s: s["change_pct"], reverse=True)
    return {"sectors": out, "is_demo": P.is_demo_for(user)}


@router.get("/calendar")
def calendar(user: CurrentUser, db: DB, days: int = 60):
    today = date.today()
    acts = db.scalars(select(CorporateAction).where(CorporateAction.ex_date >= today - timedelta(days=7), CorporateAction.ex_date <= today + timedelta(days=days)).order_by(CorporateAction.ex_date)).all()
    # Illustrative earnings calendar: quarter-end + ~30 days for each large cap
    earnings = []
    q_end = date(today.year, ((today.month - 1) // 3) * 3 + 1, 1) - timedelta(days=1)
    for i in db.scalars(select(Instrument).where(Instrument.instrument_type == "EQ", Instrument.market_cap_category == "large")).all()[:12]:
        d = q_end + timedelta(days=20 + (sum(ord(c) for c in i.symbol) % 25))
        if today - timedelta(days=7) <= d <= today + timedelta(days=days):
            earnings.append({"symbol": i.symbol, "name": i.name, "date": d.isoformat(), "event": "Quarterly results (indicative)"})
    return {"corporate_actions": [{"symbol": a.instrument.symbol, "name": a.instrument.name, "type": a.action_type, "ex_date": a.ex_date.isoformat(), "details": a.details} for a in acts], "earnings": sorted(earnings, key=lambda e: e["date"]), "is_demo": P.is_demo_for(user)}


@router.get("/mf/search")
def mf_search(q: str, user: CurrentUser, market: Market):
    return {"items": market.search_mf(q)}
