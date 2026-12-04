"""Portfolio aggregation: holdings, summaries, performance, allocation, health.

All numbers come from `services.analytics`; this module only gathers inputs
from the database and shapes the output for the API.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    CorporateAction,
    Goal,
    HealthScoreHistory,
    Holding,
    Instrument,
    MutualFundScheme,
    PortfolioSnapshot,
    PriceBar,
    SIP,
    Transaction,
    User,
)
from app.services.analytics import allocation as alloc
from app.services.analytics import benchmark as bench
from app.services.analytics import overlap as ovl
from app.services.analytics import risk as riskm
from app.services.analytics.health import HealthInputs, compute_health_score
from app.services.analytics.returns import CashFlow, absolute_return, cagr, xirr
from app.services.analytics.scenario import PRESETS, ScenarioPosition, run_scenario
from app.services.analytics.tax import LotBook, estimate_tax, unrealised_tax_preview
from app.services.market.service import MarketDataService, start_for_range


def is_demo_for(user: User) -> bool:
    """Which dataset a user sees. The INVESTOS_MODE master switch, when set, decides for everyone."""
    if settings.INVESTOS_MODE:
        return settings.INVESTOS_MODE == "demo"
    return settings.APP_MODE == "demo" or user.data_mode == "demo"


# ---------------------------------------------------------------------------
# Holdings reconstruction
# ---------------------------------------------------------------------------
def rebuild_holdings_from_transactions(db: Session, user_id: str, is_demo: bool, source: str = "import") -> list[Holding]:
    """Recompute quantity / average cost per instrument from the transaction ledger (FIFO lots).

    Broker-synced equity holdings are left alone (they are authoritative); this
    rebuilds import/manual/demo/paper holdings only.
    """
    txns = db.scalars(
        select(Transaction)
        .where(Transaction.user_id == user_id, Transaction.is_demo == is_demo)
        .order_by(Transaction.trade_date, Transaction.created_at)
    ).all()
    book = LotBook()
    first_buy: dict[str, date] = {}
    for t in txns:
        sym = t.instrument_id
        if t.txn_type in ("buy", "sip"):
            book.buy(sym, t.quantity, t.price, t.trade_date)
            first_buy.setdefault(sym, t.trade_date)
        elif t.txn_type in ("sell", "redeem"):
            book.sell(sym, t.quantity, t.price, t.trade_date)
        elif t.txn_type in ("split", "bonus"):
            ratio = float((t.notes or "2").split(":")[0]) if t.notes else 2.0
            book.split(sym, ratio)
    existing = {h.instrument_id: h for h in db.scalars(select(Holding).where(Holding.user_id == user_id, Holding.is_demo == is_demo)).all()}
    kept: list[Holding] = []
    for inst_id, lots in book.lots.items():
        qty = sum(l.quantity for l in lots)
        if qty <= 1e-6:
            continue
        avg = book.average_cost(inst_id)
        h = existing.get(inst_id)
        if h is None:
            h = Holding(user_id=user_id, instrument_id=inst_id, is_demo=is_demo, source=source)
            db.add(h)
        elif h.source == "broker":
            kept.append(h)
            continue
        h.quantity = round(qty, 4)
        h.average_price = avg
        h.invested_amount = round(qty * avg, 2)
        h.first_buy_date = first_buy.get(inst_id)
        h.source = h.source or source
        kept.append(h)
    # Remove import-sourced holdings that are now flat
    for inst_id, h in existing.items():
        if h.source != "broker" and (inst_id not in book.lots or book.open_quantity(inst_id) <= 1e-6):
            db.delete(h)
    db.flush()
    return kept


def refresh_holding_prices(db: Session, user: User, market: MarketDataService, live: bool = False) -> list[Holding]:
    is_demo = is_demo_for(user)
    holdings = db.scalars(select(Holding).where(Holding.user_id == user.id, Holding.is_demo == is_demo)).all()
    insts = [h.instrument for h in holdings]
    prices = market.ltp_map(insts, live=live)
    for h in holdings:
        ltp, prev = prices.get(h.instrument_id, (h.current_price, h.previous_close))
        if ltp:
            h.current_price = ltp
            h.previous_close = prev or h.previous_close
    db.flush()
    return holdings


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
def _positions(holdings: list[Holding]) -> list[alloc.Position]:
    return [
        alloc.Position(
            instrument_id=h.instrument_id, symbol=h.instrument.symbol, name=h.instrument.name,
            asset_class=h.instrument.asset_class, sector=h.instrument.sector, market_cap=h.instrument.market_cap_category,
            value=h.current_value, invested=h.invested_amount,
        )
        for h in holdings
        if h.quantity > 0
    ]


def cash_flows(db: Session, user: User, until: date | None = None) -> list[CashFlow]:
    is_demo = is_demo_for(user)
    q = select(Transaction).where(Transaction.user_id == user.id, Transaction.is_demo == is_demo)
    if until:
        q = q.where(Transaction.trade_date <= until)
    flows = []
    for t in db.scalars(q).all():
        if t.txn_type in ("buy", "sip"):
            flows.append(CashFlow(t.trade_date, -(t.amount + t.fees)))
        elif t.txn_type in ("sell", "redeem", "dividend"):
            flows.append(CashFlow(t.trade_date, t.amount - t.fees))
    return flows


def realised_pnl(db: Session, user: User) -> dict:
    is_demo = is_demo_for(user)
    txns = db.scalars(select(Transaction).where(Transaction.user_id == user.id, Transaction.is_demo == is_demo).order_by(Transaction.trade_date)).all()
    book = LotBook()
    dividends = 0.0
    fees = 0.0
    for t in txns:
        fees += t.fees + t.taxes
        if t.txn_type in ("buy", "sip"):
            book.buy(t.instrument_id, t.quantity, t.price, t.trade_date)
        elif t.txn_type in ("sell", "redeem"):
            book.sell(t.instrument_id, t.quantity, t.price, t.trade_date)
        elif t.txn_type == "dividend":
            dividends += t.amount
        elif t.txn_type in ("split", "bonus"):
            book.split(t.instrument_id, float((t.notes or "2").split(":")[0]) if t.notes else 2.0)
    realised = sum(r.gain for r in book.realised)
    tax = estimate_tax(book.realised, settings.TAX_STCG_RATE, settings.TAX_LTCG_RATE, settings.TAX_LTCG_EXEMPTION)
    return {"realised_pnl": round(realised, 2), "dividends": round(dividends, 2), "fees_and_taxes": round(fees, 2), "tax_estimate": tax, "lot_book": book}


def portfolio_summary(db: Session, user: User, market: MarketDataService, live: bool = False) -> dict:
    holdings = refresh_holding_prices(db, user, market, live=live)
    holdings = [h for h in holdings if h.quantity > 0]
    invested = sum(h.invested_amount for h in holdings)
    value = sum(h.current_value for h in holdings)
    day_pnl = sum(h.day_change for h in holdings)
    prev_value = value - day_pnl
    abs_pnl, abs_pct = absolute_return(invested, value)
    flows = cash_flows(db, user) + [CashFlow(date.today(), value)]
    x = xirr(flows)
    first = min((h.first_buy_date for h in holdings if h.first_buy_date), default=None)
    years = (date.today() - first).days / 365.0 if first else 0
    r = realised_pnl(db, user)
    is_demo = is_demo_for(user)
    cash = _available_cash(db, user)
    return {
        "as_of": datetime.now(UTC).isoformat(),
        "is_demo": is_demo,
        "data_source": "demo" if is_demo else "groww",
        "total_invested": round(invested, 2),
        "current_value": round(value, 2),
        "day_pnl": round(day_pnl, 2),
        "day_pnl_pct": round(day_pnl / prev_value * 100.0, 2) if prev_value else 0.0,
        "unrealized_pnl": abs_pnl,
        "unrealized_pnl_pct": abs_pct,
        "realized_pnl": r["realised_pnl"],
        "dividends": r["dividends"],
        "total_pnl": round(abs_pnl + r["realised_pnl"] + r["dividends"], 2),
        "xirr_pct": x,
        "cagr_pct": cagr(invested, value, years) if years >= 1 else None,
        "available_cash": cash,
        "holdings_count": len(holdings),
        "since": first.isoformat() if first else None,
    }


def _available_cash(db: Session, user: User) -> float:
    pref = user.preferences or {}
    if is_demo_for(user):
        return float(pref.get("demo_cash", 48_250.0))
    from app.models import BrokerConnection

    conn = db.scalar(select(BrokerConnection).where(BrokerConnection.user_id == user.id, BrokerConnection.status == "connected"))
    if conn and conn.sync_stats.get("available_cash") is not None:
        return float(conn.sync_stats["available_cash"])
    return float(pref.get("paper_cash", 0.0))


# ---------------------------------------------------------------------------
# Holdings listing
# ---------------------------------------------------------------------------
def holding_rows(holdings: list[Holding]) -> list[dict]:
    total = sum(h.current_value for h in holdings) or 1.0
    rows = []
    for h in holdings:
        if h.quantity <= 0:
            continue
        i = h.instrument
        rows.append(
            {
                "id": h.id,
                "instrument_id": i.id,
                "symbol": i.symbol,
                "name": i.name,
                "exchange": i.exchange,
                "isin": i.isin,
                "instrument_type": i.instrument_type,
                "asset_class": i.asset_class,
                "sector": i.sector,
                "market_cap": i.market_cap_category,
                "quantity": h.quantity,
                "average_price": round(h.average_price, 2),
                "current_price": round(h.current_price, 2),
                "invested": round(h.invested_amount, 2),
                "current_value": h.current_value,
                "pnl": h.unrealized_pnl,
                "pnl_pct": h.unrealized_pnl_pct,
                "day_change": h.day_change,
                "day_change_pct": h.day_change_pct,
                "weight_pct": round(h.current_value / total * 100.0, 2),
                "source": h.source,
                "first_buy_date": h.first_buy_date.isoformat() if h.first_buy_date else None,
                "last_synced_at": h.last_synced_at.isoformat() if h.last_synced_at else None,
            }
        )
    rows.sort(key=lambda r: r["current_value"], reverse=True)
    return rows


def top_movers(rows: list[dict], n: int = 5) -> dict:
    by_pnl = sorted(rows, key=lambda r: r["pnl_pct"], reverse=True)
    by_day = sorted(rows, key=lambda r: r["day_change_pct"], reverse=True)
    return {
        "top_performers": by_pnl[:n],
        "underperformers": list(reversed(by_pnl))[:n],
        "day_gainers": by_day[:n],
        "day_losers": list(reversed(by_day))[:n],
    }


# ---------------------------------------------------------------------------
# Performance history
# ---------------------------------------------------------------------------
def performance_series(db: Session, user: User, rng: str = "1Y", start: date | None = None, end: date | None = None) -> dict:
    is_demo = is_demo_for(user)
    end = end or date.today()
    start = start or start_for_range(rng, end)
    snaps = db.scalars(
        select(PortfolioSnapshot)
        .where(PortfolioSnapshot.user_id == user.id, PortfolioSnapshot.is_demo == is_demo, PortfolioSnapshot.snapshot_date >= start, PortfolioSnapshot.snapshot_date <= end)
        .order_by(PortfolioSnapshot.snapshot_date)
    ).all()
    series = [{"date": s.snapshot_date.isoformat(), "value": s.value, "invested": s.invested, "nifty": s.benchmark_nifty, "sensex": s.benchmark_sensex} for s in snaps]
    values = [s.value for s in snaps]
    nifty = [s.benchmark_nifty for s in snaps if s.benchmark_nifty]
    sensex = [s.benchmark_sensex for s in snaps if s.benchmark_sensex]
    days = (end - start).days
    comparison = bench.compare(values, {"NIFTY 50": nifty, "SENSEX": sensex}, days) if values else None
    # Period P&L = change in value minus net new money
    net_flow = sum(s.net_cash_flow for s in snaps[1:]) if len(snaps) > 1 else 0.0
    period_pnl = (values[-1] - values[0] - net_flow) if len(values) > 1 else 0.0
    return {
        "range": rng,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "series": series,
        "rebased": {
            "portfolio": bench.rebase(values),
            "nifty": bench.rebase(nifty),
            "sensex": bench.rebase(sensex),
        },
        "period_pnl": round(period_pnl, 2),
        "comparison": comparison,
        "capture": bench.tracking_summary(values, nifty) if nifty else None,
        "risk": riskm.risk_summary(values, nifty if nifty else None) if len(values) > 5 else None,
    }


# ---------------------------------------------------------------------------
# Allocation / analytics
# ---------------------------------------------------------------------------
def allocation_report(holdings: list[Holding]) -> dict:
    pos = _positions(holdings)
    return {
        "by_asset_class": alloc.allocation_by(pos, "asset_class"),
        "by_sector": alloc.allocation_by(pos, "sector"),
        "by_market_cap": alloc.allocation_by(pos, "market_cap"),
        "concentration": alloc.concentration(pos),
        "diversification": alloc.diversification_score(pos),
    }


def mf_overlap_report(db: Session, holdings: list[Holding]) -> dict:
    mf_holdings = [h for h in holdings if h.instrument.instrument_type == "MF" and h.quantity > 0]
    funds: dict[str, dict[str, float]] = {}
    values: dict[str, float] = {}
    names: dict[str, str] = {}
    for h in mf_holdings:
        scheme = db.scalar(select(MutualFundScheme).where(MutualFundScheme.instrument_id == h.instrument_id))
        if not scheme:
            continue
        funds[h.instrument.name] = {c.constituent_isin: c.weight_pct for c in scheme.constituents}
        values[h.instrument.name] = h.current_value
        for c in scheme.constituents:
            names[c.constituent_isin] = c.constituent_name
    matrix = ovl.overlap_matrix(funds)
    # direct stock + look-through: stocks you own both directly and via funds
    direct = {h.instrument.isin: h for h in holdings if h.instrument.instrument_type == "EQ" and h.instrument.isin}
    look = ovl.look_through_exposure(values, funds, names)
    double = []
    for row in look:
        if row["isin"] in direct:
            d = direct[row["isin"]]
            double.append({"symbol": d.instrument.symbol, "name": d.instrument.name, "direct_value": d.current_value, "via_funds_value": row["value"], "total": round(d.current_value + row["value"], 2)})
    return {"matrix": matrix, "look_through": look[:25], "double_exposure": double, "penalty": ovl.overlap_penalty(matrix["pairs"])}


def goal_alignment(db: Session, user: User) -> float | None:
    goals = db.scalars(select(Goal).where(Goal.user_id == user.id, Goal.status == "active")).all()
    if not goals:
        return None
    scores = []
    today = date.today()
    for g in goals:
        total_days = max(1, (g.target_date - g.created_at.date()).days) if g.created_at else 365
        elapsed = max(0, (today - (g.created_at.date() if g.created_at else today)).days)
        expected_pct = min(100.0, elapsed / total_days * 100.0)
        actual_pct = min(100.0, g.current_amount / g.target_amount * 100.0) if g.target_amount else 0.0
        # on-track = 100; proportionally lower when behind
        s = 100.0 if actual_pct >= expected_pct else max(0.0, 100.0 - (expected_pct - actual_pct) * 2.0)
        scores.append((s, 4 - g.priority))
    w = sum(x[1] for x in scores) or 1
    return round(sum(s * wt for s, wt in scores) / w, 1)


def quality_score(holdings: list[Holding]) -> float | None:
    """Simple fundamentals blend from instrument meta (ROE, leverage, valuation)."""
    scored = []
    weights = []
    for h in holdings:
        f = h.instrument.meta or {}
        if h.instrument.instrument_type != "EQ" or not f:
            continue
        roe = f.get("roe")
        de = f.get("debt_to_equity")
        pe = f.get("pe")
        s = 50.0
        if roe is not None:
            s += min(25.0, roe * 0.8) - 10
        if de is not None:
            s -= min(20.0, de * 6.0)
        if pe is not None:
            s -= max(0.0, (pe - 35.0) * 0.4)
        scored.append(max(0.0, min(100.0, s)))
        weights.append(h.current_value)
    if not scored:
        return None
    return round(sum(s * w for s, w in zip(scored, weights)) / (sum(weights) or 1), 1)


def health_report(db: Session, user: User, holdings: list[Holding], perf: dict | None = None) -> dict:
    holdings = [h for h in holdings if h.quantity > 0]
    pos = _positions(holdings)
    allocation = {r["label"]: r["pct"] for r in alloc.allocation_by(pos, "asset_class")}
    risk = (perf or {}).get("risk") or {}
    overlap = mf_overlap_report(db, holdings)
    target_eq = float((user.preferences or {}).get("target_equity_pct", 65))
    weights = (user.preferences or {}).get("health_weights")
    inputs = HealthInputs(
        diversification_score=alloc.diversification_score(pos)["score"],
        sector_hhi=alloc.herfindahl_index(pos, "sector"),
        asset_allocation=allocation,
        volatility_pct=risk.get("volatility_pct"),
        sharpe=risk.get("sharpe"),
        quality_score=quality_score(holdings),
        mf_overlap_penalty=overlap["penalty"],
        goal_alignment=goal_alignment(db, user),
        target_equity_pct=target_eq,
        **({"weights": weights} if weights else {}),
    )
    result = compute_health_score(inputs)
    result["risk_level"] = riskm.risk_level(risk.get("volatility_pct"), risk.get("max_drawdown_pct"))
    is_demo = is_demo_for(user)
    hist = db.scalars(
        select(HealthScoreHistory).where(HealthScoreHistory.user_id == user.id, HealthScoreHistory.is_demo == is_demo).order_by(HealthScoreHistory.score_date.desc()).limit(90)
    ).all()
    result["history"] = [{"date": h.score_date.isoformat(), "score": h.score} for h in reversed(hist)]
    return result


def record_health_score(db: Session, user: User, score: float, breakdown: dict) -> None:
    is_demo = is_demo_for(user)
    today = date.today()
    row = db.scalar(select(HealthScoreHistory).where(HealthScoreHistory.user_id == user.id, HealthScoreHistory.score_date == today, HealthScoreHistory.is_demo == is_demo))
    if row is None:
        row = HealthScoreHistory(user_id=user.id, score_date=today, is_demo=is_demo)
        db.add(row)
    row.score = score
    row.breakdown = breakdown


def scenario_report(holdings: list[Holding], scenario_key: str | None = None, custom: dict | None = None) -> dict:
    pos = [
        ScenarioPosition(h.instrument.symbol, h.instrument.name, h.current_value, h.instrument.asset_class, h.instrument.sector, (h.instrument.meta or {}).get("beta"))
        for h in holdings
        if h.quantity > 0
    ]
    if custom:
        return run_scenario(pos, {"type": "custom", **custom, "label": custom.get("label", "Custom scenario")})
    scenario = PRESETS.get(scenario_key or "market_crash_20", PRESETS["market_crash_20"])
    return run_scenario(pos, scenario)


def upcoming_events(db: Session, user: User, holdings: list[Holding], days: int = 45) -> dict:
    is_demo = is_demo_for(user)
    today = date.today()
    horizon = today + timedelta(days=days)
    sips = db.scalars(select(SIP).where(SIP.user_id == user.id, SIP.is_demo == is_demo, SIP.status == "active", SIP.next_date <= horizon).order_by(SIP.next_date)).all()
    inst_ids = [h.instrument_id for h in holdings]
    actions = db.scalars(
        select(CorporateAction).where(CorporateAction.instrument_id.in_(inst_ids), CorporateAction.ex_date >= today, CorporateAction.ex_date <= horizon).order_by(CorporateAction.ex_date)
    ).all() if inst_ids else []
    return {
        "sips": [{"id": s.id, "name": s.instrument.name, "symbol": s.instrument.symbol, "amount": s.amount, "next_date": s.next_date.isoformat(), "frequency": s.frequency} for s in sips],
        "corporate_actions": [
            {"id": a.id, "symbol": a.instrument.symbol, "name": a.instrument.name, "type": a.action_type, "ex_date": a.ex_date.isoformat(), "details": a.details} for a in actions
        ],
    }


def dividend_report(db: Session, user: User) -> dict:
    is_demo = is_demo_for(user)
    txns = db.scalars(select(Transaction).where(Transaction.user_id == user.id, Transaction.is_demo == is_demo, Transaction.txn_type == "dividend").order_by(Transaction.trade_date)).all()
    by_month: dict[str, float] = defaultdict(float)
    by_symbol: dict[str, float] = defaultdict(float)
    for t in txns:
        by_month[t.trade_date.strftime("%Y-%m")] += t.amount
        by_symbol[t.instrument.symbol] += t.amount
    fy_start = date(date.today().year if date.today().month >= 4 else date.today().year - 1, 4, 1)
    this_fy = sum(t.amount for t in txns if t.trade_date >= fy_start)
    return {
        "total": round(sum(t.amount for t in txns), 2),
        "this_fy": round(this_fy, 2),
        "by_month": [{"month": m, "amount": round(v, 2)} for m, v in sorted(by_month.items())],
        "by_symbol": sorted(({"symbol": s, "amount": round(v, 2)} for s, v in by_symbol.items()), key=lambda r: r["amount"], reverse=True),
        "recent": [{"date": t.trade_date.isoformat(), "symbol": t.instrument.symbol, "amount": t.amount} for t in txns[-10:]][::-1],
    }


def tax_report(db: Session, user: User, holdings: list[Holding]) -> dict:
    r = realised_pnl(db, user)
    book: LotBook = r["lot_book"]
    prices = {h.instrument_id: h.current_price for h in holdings}
    unreal = unrealised_tax_preview(book.lots, prices, date.today(), settings.TAX_STCG_RATE, settings.TAX_LTCG_RATE, settings.TAX_LTCG_EXEMPTION)
    return {"realised": r["tax_estimate"], "unrealised_if_sold_today": unreal, "fees_and_taxes_paid": r["fees_and_taxes"]}


# ---------------------------------------------------------------------------
# Snapshots (history reconstruction)
# ---------------------------------------------------------------------------
def rebuild_snapshots(db: Session, user: User, start: date | None = None) -> int:
    """Recompute daily portfolio value from the ledger and stored price bars."""
    is_demo = is_demo_for(user)
    txns = db.scalars(select(Transaction).where(Transaction.user_id == user.id, Transaction.is_demo == is_demo).order_by(Transaction.trade_date)).all()
    if not txns:
        return 0
    start = start or txns[0].trade_date
    end = date.today()
    inst_ids = sorted({t.instrument_id for t in txns})
    bars = db.execute(
        select(PriceBar.instrument_id, PriceBar.bar_date, PriceBar.close).where(PriceBar.instrument_id.in_(inst_ids), PriceBar.bar_date >= start - timedelta(days=10), PriceBar.bar_date <= end)
    ).all()
    price_map: dict[str, dict[date, float]] = defaultdict(dict)
    for iid, d, c in bars:
        price_map[iid][d] = c
    bench_ids = {i.symbol: i.id for i in db.scalars(select(Instrument).where(Instrument.symbol.in_(["NIFTY", "SENSEX"]), Instrument.instrument_type == "INDEX")).all()}
    bench_bars = db.execute(select(PriceBar.instrument_id, PriceBar.bar_date, PriceBar.close).where(PriceBar.instrument_id.in_(list(bench_ids.values())), PriceBar.bar_date >= start)).all()
    bench_map: dict[str, dict[date, float]] = defaultdict(dict)
    for iid, d, c in bench_bars:
        bench_map[iid][d] = c

    last_px: dict[str, float] = {}
    last_bench: dict[str, float] = {}
    qty: dict[str, float] = defaultdict(float)
    cost: dict[str, float] = defaultdict(float)
    book = LotBook()
    realised = 0.0
    ti = 0
    existing = {s.snapshot_date: s for s in db.scalars(select(PortfolioSnapshot).where(PortfolioSnapshot.user_id == user.id, PortfolioSnapshot.is_demo == is_demo, PortfolioSnapshot.snapshot_date >= start)).all()}
    count = 0
    d = start
    while d <= end:
        flow = 0.0
        while ti < len(txns) and txns[ti].trade_date <= d:
            t = txns[ti]
            ti += 1
            if t.txn_type in ("buy", "sip"):
                qty[t.instrument_id] += t.quantity
                cost[t.instrument_id] += t.amount
                book.buy(t.instrument_id, t.quantity, t.price, t.trade_date)
                flow += t.amount + t.fees
            elif t.txn_type in ("sell", "redeem"):
                avg = cost[t.instrument_id] / qty[t.instrument_id] if qty[t.instrument_id] else 0.0
                qty[t.instrument_id] -= t.quantity
                cost[t.instrument_id] -= avg * t.quantity
                realised += book.sell(t.instrument_id, t.quantity, t.price, t.trade_date)
                flow -= t.amount - t.fees
            elif t.txn_type in ("split", "bonus"):
                ratio = float((t.notes or "2").split(":")[0]) if t.notes else 2.0
                qty[t.instrument_id] *= ratio
                book.split(t.instrument_id, ratio)
            elif t.txn_type == "dividend":
                flow -= t.amount
        if d.weekday() >= 5:
            d += timedelta(days=1)
            continue
        value = 0.0
        for iid, q in qty.items():
            if q <= 0:
                continue
            px = price_map[iid].get(d)
            if px is not None:
                last_px[iid] = px
            value += q * last_px.get(iid, cost[iid] / q if q else 0.0)
        for sym, iid in bench_ids.items():
            b = bench_map[iid].get(d)
            if b is not None:
                last_bench[sym] = b
        snap = existing.get(d)
        if snap is None:
            snap = PortfolioSnapshot(user_id=user.id, snapshot_date=d, is_demo=is_demo)
            db.add(snap)
        snap.value = round(value, 2)
        snap.invested = round(sum(v for v in cost.values() if v > 0), 2)
        snap.realized_pnl = round(realised, 2)
        snap.net_cash_flow = round(flow, 2)
        snap.benchmark_nifty = last_bench.get("NIFTY")
        snap.benchmark_sensex = last_bench.get("SENSEX")
        count += 1
        d += timedelta(days=1)
    db.flush()
    return count


def snapshot_today(db: Session, user: User, holdings: list[Holding]) -> PortfolioSnapshot:
    is_demo = is_demo_for(user)
    today = date.today()
    snap = db.scalar(select(PortfolioSnapshot).where(PortfolioSnapshot.user_id == user.id, PortfolioSnapshot.snapshot_date == today, PortfolioSnapshot.is_demo == is_demo))
    if snap is None:
        snap = PortfolioSnapshot(user_id=user.id, snapshot_date=today, is_demo=is_demo)
        db.add(snap)
    snap.value = round(sum(h.current_value for h in holdings), 2)
    snap.invested = round(sum(h.invested_amount for h in holdings), 2)
    bench = {i.symbol: i for i in db.scalars(select(Instrument).where(Instrument.symbol.in_(["NIFTY", "SENSEX"]), Instrument.instrument_type == "INDEX")).all()}
    for sym, attr in (("NIFTY", "benchmark_nifty"), ("SENSEX", "benchmark_sensex")):
        if sym in bench:
            bar = db.scalar(select(PriceBar).where(PriceBar.instrument_id == bench[sym].id).order_by(PriceBar.bar_date.desc()))
            if bar:
                setattr(snap, attr, bar.close)
    db.flush()
    return snap


def transaction_count(db: Session, user: User) -> int:
    return db.scalar(select(func.count(Transaction.id)).where(Transaction.user_id == user.id, Transaction.is_demo == is_demo_for(user))) or 0
