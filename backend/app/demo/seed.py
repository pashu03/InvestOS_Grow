"""Seed the demo universe and a demo user with three years of realistic history.

Run:  python -m app.demo.seed            (always reseeds demo data)
      python -m app.demo.seed --if-empty (skip when instruments already exist)

Demo login: demo@investos.app / Demo@12345
"""
from __future__ import annotations

import argparse
import hashlib
from datetime import UTC, date, datetime, timedelta

import numpy as np
from sqlalchemy import delete, select

from app.core.database import Base, engine, session_scope
from app.core.security import hash_password
from app.demo import data as D
from app.models import (
    CorporateAction,
    Goal,
    Holding,
    Instrument,
    MutualFundConstituent,
    MutualFundScheme,
    NewsArticle,
    Notification,
    PriceAlert,
    PriceBar,
    SIP,
    Transaction,
    User,
    Watchlist,
    WatchlistItem,
)
from app.services import portfolio as P
from app.services.market.synthetic import generate_series, market_factor

DEMO_EMAIL = "demo@investos.app"
DEMO_PASSWORD = "Demo@12345"
YEARS = 3


def _dedupe(user_id: str, inst_id: str, txn_type: str, qty: float, price: float, d: date, ext: str | None = None) -> str:
    raw = f"{user_id}|{inst_id}|{txn_type}|{qty:.4f}|{price:.4f}|{d.isoformat()}|{ext or ''}"
    return hashlib.sha256(raw.encode()).hexdigest()


def _upsert_instrument(db, **kw) -> Instrument:
    inst = db.scalar(select(Instrument).where(Instrument.exchange == kw["exchange"], Instrument.symbol == kw["symbol"]))
    if inst is None:
        inst = Instrument(**kw)
        db.add(inst)
        db.flush()
    else:
        for k, v in kw.items():
            setattr(inst, k, v)
    return inst


def seed_universe(db, start: date, end: date) -> dict[str, Instrument]:
    mf = market_factor(start, end)
    insts: dict[str, Instrument] = {}

    def bars_for(inst: Instrument, series: list[dict]):
        db.execute(delete(PriceBar).where(PriceBar.instrument_id == inst.id))
        db.bulk_save_objects(
            [PriceBar(instrument_id=inst.id, bar_date=b["date"], open=b["open"], high=b["high"], low=b["low"], close=b["close"], volume=b["volume"], source="demo") for b in series]
        )

    for sym, name, start_px, drift, vol in D.INDICES:
        inst = _upsert_instrument(db, symbol=sym, exchange="INDEX", isin=None, name=name, instrument_type="INDEX", asset_class="index", sector=None, meta={"beta": 1.0})
        bars_for(inst, generate_series(sym, start, end, start_px, drift, vol, mf, beta=1.0 if sym in ("NIFTY", "SENSEX") else 1.1))
        insts[sym] = inst

    for sym, name, isin, sector, industry, cap, start_px, beta, drift, vol, fund in D.STOCKS:
        inst = _upsert_instrument(
            db, symbol=sym, exchange="NSE", isin=isin, name=name, instrument_type="EQ", asset_class="equity", sector=sector, industry=industry,
            market_cap_category=cap, groww_symbol=f"NSE-{sym}", meta={**fund, "beta": beta, "is_demo": True},
        )
        bars_for(inst, generate_series(sym, start, end, start_px, drift, vol, mf, beta=beta))
        insts[sym] = inst

    for sym, name, isin, kind, start_px, beta, drift, vol in D.ETFS:
        inst = _upsert_instrument(
            db, symbol=sym, exchange="NSE", isin=isin, name=name, instrument_type="ETF", asset_class="gold" if "Gold" in kind else "etf",
            sector="Gold" if "Gold" in kind else "Index", industry=kind, market_cap_category="large", groww_symbol=f"NSE-{sym}", meta={"beta": beta, "is_demo": True},
        )
        bars_for(inst, generate_series(sym, start, end, start_px, drift, vol, mf, beta=beta))
        insts[sym] = inst

    for f in D.MUTUAL_FUNDS:
        is_debt = f["category"].startswith("Debt")
        inst = _upsert_instrument(
            db, symbol=f["symbol"], exchange="MF", isin=None, name=f["name"], instrument_type="MF", asset_class="debt" if is_debt else "mutual_fund",
            sector="Debt" if is_debt else "Diversified Equity", industry=f["category"], market_cap_category=None, meta={"beta": 0.1 if is_debt else 0.9, "is_demo": True},
        )
        bars_for(inst, generate_series(f["symbol"], start, end, f["nav"], f["drift"], f["vol"], mf, beta=0.1 if is_debt else 0.9))
        scheme = db.scalar(select(MutualFundScheme).where(MutualFundScheme.instrument_id == inst.id))
        if scheme is None:
            scheme = MutualFundScheme(instrument_id=inst.id, scheme_code=f["scheme_code"])
            db.add(scheme)
            db.flush()
        scheme.amc, scheme.category, scheme.expense_ratio, scheme.aum_crore, scheme.risk_label, scheme.benchmark = f["amc"], f["category"], f["expense_ratio"], f["aum_crore"], f["risk"], f["benchmark"]
        last = db.scalar(select(PriceBar).where(PriceBar.instrument_id == inst.id).order_by(PriceBar.bar_date.desc()))
        scheme.nav, scheme.nav_date = (last.close, last.bar_date) if last else (f["nav"], end)
        db.execute(delete(MutualFundConstituent).where(MutualFundConstituent.scheme_id == scheme.id))
        stock_isin = {s[0]: s[2] for s in D.STOCKS}
        stock_name = {s[0]: s[1] for s in D.STOCKS}
        stock_sector = {s[0]: s[3] for s in D.STOCKS}
        for csym, w in f["constituents"]:
            db.add(
                MutualFundConstituent(
                    scheme_id=scheme.id, constituent_isin=stock_isin.get(csym, f"DEMO{csym}"), constituent_name=stock_name.get(csym, D.EXTRA_NAMES.get(csym, csym)),
                    sector=stock_sector.get(csym, "Debt" if csym.startswith("GSEC") else "International"), weight_pct=w, as_of=end,
                )
            )
        insts[f["symbol"]] = inst
    db.flush()
    return insts


def seed_news(db, end: date):
    db.execute(delete(NewsArticle).where(NewsArticle.is_demo == True))  # noqa: E712
    for i, (title, source, summary, sent, tickers, sectors) in enumerate(D.NEWS):
        db.add(
            NewsArticle(
                title=title, source=source, url=None, published_at=datetime.combine(end, datetime.min.time(), tzinfo=UTC) - timedelta(hours=3 * i + 1),
                summary=summary, sentiment=sent, sentiment_label="positive" if sent > 0.15 else "negative" if sent < -0.15 else "neutral", tickers=tickers, sectors=sectors, is_demo=True,
            )
        )


def _close_on(db, inst: Instrument, d: date) -> float:
    bar = db.scalar(select(PriceBar).where(PriceBar.instrument_id == inst.id, PriceBar.bar_date <= d).order_by(PriceBar.bar_date.desc()))
    return bar.close if bar else 0.0


def seed_demo_user(db, insts: dict[str, Instrument], start: date, end: date, email: str = DEMO_EMAIL, password: str | None = DEMO_PASSWORD, full_name: str = "Demo Investor") -> User:
    """Create (or reuse) a user and give them the simulated demo portfolio."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        user = User(email=email.lower(), hashed_password=hash_password(password or DEMO_PASSWORD), full_name=full_name, is_verified=True, data_mode="demo", trading_mode="paper", ai_consent=False)
        db.add(user)
        db.flush()
    elif password:
        user.hashed_password = hash_password(password)
        user.is_verified = True
    user.preferences = {**(user.preferences or {}), "demo_cash": 48_250.0, "paper_cash": 2_00_000.0, "target_equity_pct": 70, "currency": "INR"}

    # wipe prior demo data for the user
    for model in (Transaction, Holding, SIP, PriceAlert, Notification, Goal):
        db.execute(delete(model).where(model.user_id == user.id))
    for wl in db.scalars(select(Watchlist).where(Watchlist.user_id == user.id)).all():
        db.delete(wl)
    db.flush()

    rng = np.random.default_rng(7)
    txns: list[Transaction] = []

    def add_txn(inst: Instrument, kind: str, qty: float, price: float, d: date, fees: float = 0.0, notes: str | None = None, ext: str | None = None):
        txns.append(
            Transaction(
                user_id=user.id, instrument_id=inst.id, txn_type=kind, quantity=round(qty, 4), price=round(price, 4), amount=round(qty * price, 2), fees=round(fees, 2),
                trade_date=d, source="demo", is_demo=True, notes=notes, external_id=ext, dedupe_hash=_dedupe(user.id, inst.id, kind, qty, price, d, ext),
            )
        )

    # Lumpsum equity buys spread over the first 2 years, a few top-ups and trims
    plan = [
        ("RELIANCE", [(30, 25), (380, 10)]), ("TCS", [(45, 12), (600, 6)]), ("INFY", [(60, 30)]), ("HDFCBANK", [(75, 35), (500, 15)]), ("ICICIBANK", [(90, 40)]),
        ("BHARTIARTL", [(120, 40)]), ("ITC", [(140, 150)]), ("LT", [(200, 10)]), ("SUNPHARMA", [(230, 25)]), ("TATAMOTORS", [(260, 60)]), ("TITAN", [(300, 8)]),
        ("ASIANPAINT", [(330, 8)]), ("BAJFINANCE", [(360, 4)]), ("PERSISTENT", [(420, 6)]), ("DIXON", [(450, 4)]), ("ZOMATO", [(480, 400)]), ("COALINDIA", [(520, 80)]),
        ("NIFTYBEES", [(100, 120), (400, 80)]), ("GOLDBEES", [(160, 300)]),
    ]
    for sym, buys in plan:
        inst = insts[sym]
        for offset, qty in buys:
            d = start + timedelta(days=int(offset))
            while d.weekday() >= 5:
                d += timedelta(days=1)
            px = _close_on(db, inst, d) * (1 + rng.normal(0, 0.004))
            add_txn(inst, "buy", qty, px, d, fees=max(2.0, min(20.0, qty * px * 0.001)) + qty * px * 0.0012)
    # Trims to create realised gains
    for sym, offset, qty in (("TATAMOTORS", 700, 25), ("INFY", 760, 10), ("ZOMATO", 820, 150)):
        inst = insts[sym]
        d = start + timedelta(days=offset)
        while d.weekday() >= 5:
            d += timedelta(days=1)
        px = _close_on(db, inst, d)
        add_txn(inst, "sell", qty, px, d, fees=max(2.0, min(20.0, qty * px * 0.001)) + qty * px * 0.0012 + 18.5)

    # Monthly SIPs in mutual funds
    sip_plan = [("MF-PPFAS-FLEXI", 7500, 5), ("MF-MIRAE-LARGE", 5000, 10), ("MF-AXIS-BLUECHIP", 3000, 10), ("MF-KOTAK-MIDCAP", 4000, 15), ("MF-SBI-GILT", 2500, 20)]
    for sym, amount, dom in sip_plan:
        inst = insts[sym]
        d = date(start.year, start.month, 1) + timedelta(days=32)
        d = date(d.year, d.month, dom)
        n = 0
        while d <= end:
            px = _close_on(db, inst, d)
            if px > 0:
                add_txn(inst, "sip", amount / px, px, d, ext=f"SIP-{sym}-{d.isoformat()}")
            n += 1
            nxt = date(d.year + (1 if d.month == 12 else 0), 1 if d.month == 12 else d.month + 1, dom)
            d = nxt
        next_date = d
        db.add(SIP(user_id=user.id, instrument_id=inst.id, amount=amount, frequency="monthly", day_of_month=dom, next_date=next_date, status="active", source="demo", is_demo=True))

    # Dividends and corporate actions
    div_plan = [("ITC", 6.5, 2), ("COALINDIA", 12.0, 2), ("TCS", 28.0, 4), ("INFY", 20.0, 2), ("HDFCBANK", 19.5, 1), ("RELIANCE", 9.0, 1)]
    held: dict[str, float] = {}
    for t in sorted(txns, key=lambda x: x.trade_date):
        pass
    for sym, per_share, times in div_plan:
        inst = insts[sym]
        for k in range(times * YEARS):
            d = start + timedelta(days=120 + int(k * 365 / times))
            if d > end:
                break
            q = sum(t.quantity if t.txn_type == "buy" else -t.quantity for t in txns if t.instrument_id == inst.id and t.trade_date <= d and t.txn_type in ("buy", "sell"))
            if q > 0:
                add_txn(inst, "dividend", q, per_share, d, ext=f"DIV-{sym}-{d.isoformat()}")
    db.execute(delete(CorporateAction).where(CorporateAction.source == "demo"))
    for sym, kind, offset, details in (
        ("ITC", "dividend", 12, {"amount_per_share": 7.5, "label": "Final dividend ₹7.50/share"}),
        ("COALINDIA", "dividend", 25, {"amount_per_share": 5.0, "label": "Interim dividend ₹5/share"}),
        ("TCS", "dividend", 33, {"amount_per_share": 11.0, "label": "Interim dividend ₹11/share"}),
        ("DIXON", "split", 40, {"ratio": "5:1", "label": "Stock split 5:1"}),
        ("RELIANCE", "bonus", 60, {"ratio": "1:1", "label": "Bonus issue 1:1"}),
    ):
        db.add(CorporateAction(instrument_id=insts[sym].id, action_type=kind, ex_date=end + timedelta(days=offset), record_date=end + timedelta(days=offset + 1), details=details, source="demo"))

    db.add_all(txns)
    db.flush()

    # Holdings from the ledger + prices
    holdings = P.rebuild_holdings_from_transactions(db, user.id, True, source="demo")
    for h in holdings:
        bars = db.scalars(select(PriceBar).where(PriceBar.instrument_id == h.instrument_id).order_by(PriceBar.bar_date.desc()).limit(2)).all()
        if bars:
            h.current_price = bars[0].close
            h.previous_close = bars[1].close if len(bars) > 1 else bars[0].open
        h.last_synced_at = datetime.now(UTC)
    db.flush()

    # Goals, watchlist, alerts, notifications
    db.add_all(
        [
            Goal(user_id=user.id, name="Retirement corpus", goal_type="retirement", target_amount=3_00_00_000, target_date=date(end.year + 22, 3, 31), current_amount=round(sum(h.current_value for h in holdings) * 0.55, 2), monthly_contribution=22_000, expected_return_pct=12, priority=1),
            Goal(user_id=user.id, name="Emergency fund", goal_type="emergency", target_amount=6_00_000, target_date=date(end.year + 1, 6, 30), current_amount=3_40_000, monthly_contribution=15_000, expected_return_pct=6.5, priority=1),
            Goal(user_id=user.id, name="Home down payment", goal_type="home", target_amount=30_00_000, target_date=date(end.year + 5, 12, 31), current_amount=round(sum(h.current_value for h in holdings) * 0.25, 2), monthly_contribution=25_000, expected_return_pct=10, priority=2),
            Goal(user_id=user.id, name="Europe trip", goal_type="savings", target_amount=4_50_000, target_date=date(end.year + 2, 10, 1), current_amount=90_000, monthly_contribution=12_000, expected_return_pct=7, priority=3),
        ]
    )
    wl = Watchlist(user_id=user.id, name="Core ideas", is_default=True)
    db.add(wl)
    db.flush()
    for sym, target in (("TITAN", 3600.0), ("LT", 3900.0), ("DIXON", None), ("NIFTYBEES", None), ("IRCTC", 850.0)):
        db.add(WatchlistItem(watchlist_id=wl.id, instrument_id=insts[sym].id, target_price=target))
    db.add_all(
        [
            PriceAlert(user_id=user.id, instrument_id=insts["HDFCBANK"].id, condition="below", threshold=round(_close_on(db, insts["HDFCBANK"], end) * 0.93, 2), note="Add on dip"),
            PriceAlert(user_id=user.id, instrument_id=insts["TATAMOTORS"].id, condition="above", threshold=round(_close_on(db, insts["TATAMOTORS"], end) * 1.1, 2), note="Trim"),
        ]
    )
    now = datetime.now(UTC)
    db.add_all(
        [
            Notification(user_id=user.id, category="system", severity="info", title="Welcome to InvestOS demo", body="You are viewing a simulated portfolio. Connect Groww from Broker Integrations to see real data.", created_at=now - timedelta(minutes=5)),
            Notification(user_id=user.id, category="sip", severity="info", title="SIP due in 3 days", body="Parag Parikh Flexi Cap SIP of ₹7,500 is scheduled.", created_at=now - timedelta(hours=6)),
            Notification(user_id=user.id, category="concentration", severity="warning", title="Banking exposure above 30%", body="Direct holdings plus fund look-through put Banking at ~31% of your portfolio.", created_at=now - timedelta(days=1)),
            Notification(user_id=user.id, category="dividend", severity="success", title="Dividend credited", body="ITC paid ₹6.50/share on your 150 shares.", created_at=now - timedelta(days=3)),
        ]
    )
    db.flush()

    # Snapshots + health history
    P.rebuild_snapshots(db, user, start)
    from app.services.market.service import MarketDataService

    perf = P.performance_series(db, user, "1Y")
    health = P.health_report(db, user, holdings, perf)
    from app.models import HealthScoreHistory

    db.execute(delete(HealthScoreHistory).where(HealthScoreHistory.user_id == user.id))
    hrng = np.random.default_rng(3)
    for k in range(90, 0, -1):
        d = end - timedelta(days=k)
        if d.weekday() >= 5:
            continue
        drift = (90 - k) / 90.0 * 6.0
        db.add(HealthScoreHistory(user_id=user.id, score_date=d, score=round(max(30, min(95, health["score"] - 6 + drift + hrng.normal(0, 1.2))), 1), breakdown={}, is_demo=True))
    P.record_health_score(db, user, health["score"], health)
    return user


def seed_portfolio_for_user(email: str, password: str | None = None, full_name: str = "") -> None:
    """Give an existing or new account the demo portfolio without touching the universe or other users."""
    end = date.today()
    start = end - timedelta(days=365 * YEARS)
    with session_scope() as db:
        insts = {i.symbol: i for i in db.scalars(select(Instrument)).all()}
        if not insts:
            raise SystemExit("Universe not seeded yet; run `python -m app.demo.seed` first.")
        user = seed_demo_user(db, insts, start, end, email=email, password=password, full_name=full_name or email.split("@")[0].title())
        print(f"Demo portfolio attached to {user.email}")


def run(if_empty: bool = False) -> None:
    Base.metadata.create_all(bind=engine)
    end = date.today()
    start = end - timedelta(days=365 * YEARS)
    with session_scope() as db:
        if if_empty and db.scalar(select(Instrument.id).limit(1)):
            print("Demo data already present; skipping (use without --if-empty to reseed).")
            return
        print("Seeding instruments and price history...")
        insts = seed_universe(db, start, end)
        seed_news(db, end)
        print("Seeding demo user and portfolio...")
        seed_demo_user(db, insts, start, end)
        print(f"Done. Login with {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--if-empty", action="store_true", help="skip when instruments already exist")
    ap.add_argument("--user", help="attach the demo portfolio to this email instead of reseeding everything")
    ap.add_argument("--password", help="set/reset the password for --user")
    ap.add_argument("--name", default="", help="full name for --user")
    args = ap.parse_args()
    if args.user:
        seed_portfolio_for_user(args.user, args.password, args.name)
    else:
        run(if_empty=args.if_empty)
