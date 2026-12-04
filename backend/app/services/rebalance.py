"""Rebalancing proposals: target allocation -> concrete trade list with costs."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Holding, RebalanceProposal, User
from app.services.analytics.charges import estimate_charges

MODEL_PORTFOLIOS = {
    "conservative": {"equity": 30, "mutual_fund": 20, "debt": 35, "gold": 10, "etf": 5},
    "balanced": {"equity": 45, "mutual_fund": 25, "debt": 15, "gold": 8, "etf": 7},
    "growth": {"equity": 55, "mutual_fund": 30, "debt": 5, "gold": 5, "etf": 5},
    "aggressive": {"equity": 65, "mutual_fund": 30, "debt": 0, "gold": 0, "etf": 5},
}


def current_allocation(holdings: list[Holding]) -> dict[str, float]:
    total = sum(h.current_value for h in holdings) or 1.0
    out: dict[str, float] = {}
    for h in holdings:
        out[h.instrument.asset_class] = out.get(h.instrument.asset_class, 0.0) + h.current_value
    return {k: round(v / total * 100.0, 2) for k, v in out.items()}


def build_proposal(db: Session, user: User, holdings: list[Holding], target: dict[str, float], name: str = "Rebalance", drift_threshold: float = 2.0, extra_cash: float = 0.0) -> RebalanceProposal:
    holdings = [h for h in holdings if h.quantity > 0]
    total = sum(h.current_value for h in holdings) + extra_cash
    cur = current_allocation(holdings)
    tsum = sum(target.values()) or 100.0
    target = {k: v / tsum * 100.0 for k, v in target.items()}
    trades: list[dict] = []
    est_charges = 0.0
    est_tax = 0.0
    by_class: dict[str, list[Holding]] = {}
    for h in holdings:
        by_class.setdefault(h.instrument.asset_class, []).append(h)
    for cls in set(list(target) + list(cur)):
        cur_pct = cur.get(cls, 0.0)
        tgt_pct = target.get(cls, 0.0)
        drift = tgt_pct - cur_pct
        if abs(drift) < drift_threshold:
            continue
        delta_value = total * drift / 100.0
        members = sorted(by_class.get(cls, []), key=lambda h: h.current_value, reverse=True)
        if delta_value < 0 and members:
            # Sell proportionally from current holdings of that class
            class_total = sum(h.current_value for h in members)
            for h in members:
                sell_value = -delta_value * h.current_value / class_total
                qty = int(sell_value / h.current_price) if h.instrument.instrument_type in ("EQ", "ETF") else round(sell_value / h.current_price, 3)
                if qty <= 0:
                    continue
                ch = estimate_charges("SELL", qty, h.current_price, h.instrument.exchange)["total"] if h.instrument.instrument_type in ("EQ", "ETF") else 0.0
                gain = (h.current_price - h.average_price) * qty
                tax = max(0.0, gain) * settings.TAX_LTCG_RATE  # conservative long-term assumption
                est_charges += ch
                est_tax += tax
                trades.append({"action": "SELL", "symbol": h.instrument.symbol, "name": h.instrument.name, "asset_class": cls, "quantity": qty, "price": h.current_price, "value": round(qty * h.current_price, 2), "charges": round(ch, 2), "estimated_tax": round(tax, 2), "reason": f"{cls} is {cur_pct:.1f}% vs target {tgt_pct:.1f}%"})
        elif delta_value > 0:
            if members:
                class_total = sum(h.current_value for h in members)
                for h in members:
                    buy_value = delta_value * h.current_value / class_total
                    qty = int(buy_value / h.current_price) if h.instrument.instrument_type in ("EQ", "ETF") else round(buy_value / h.current_price, 3)
                    if qty <= 0:
                        continue
                    ch = estimate_charges("BUY", qty, h.current_price, h.instrument.exchange)["total"] if h.instrument.instrument_type in ("EQ", "ETF") else 0.0
                    est_charges += ch
                    trades.append({"action": "BUY", "symbol": h.instrument.symbol, "name": h.instrument.name, "asset_class": cls, "quantity": qty, "price": h.current_price, "value": round(qty * h.current_price, 2), "charges": round(ch, 2), "estimated_tax": 0.0, "reason": f"{cls} is {cur_pct:.1f}% vs target {tgt_pct:.1f}%"})
            else:
                suggestion = {"equity": "NIFTYBEES", "etf": "NIFTYBEES", "gold": "GOLDBEES", "debt": "MF-SBI-GILT", "mutual_fund": "MF-PPFAS-FLEXI"}.get(cls, "")
                trades.append({"action": "BUY", "symbol": suggestion, "name": f"New {cls} allocation", "asset_class": cls, "quantity": None, "price": None, "value": round(delta_value, 2), "charges": 0.0, "estimated_tax": 0.0, "reason": f"No {cls} holdings; target is {tgt_pct:.1f}%"})
    trades.sort(key=lambda t: (t["action"] != "SELL", -t["value"]))
    rationale = (
        f"Portfolio drifted from target in {len({t['asset_class'] for t in trades})} asset classes. "
        f"Proposed {sum(1 for t in trades if t['action']=='SELL')} sells and {sum(1 for t in trades if t['action']=='BUY')} buys; "
        f"estimated charges ₹{est_charges:,.0f} and capital-gains tax up to ₹{est_tax:,.0f}."
    )
    prop = RebalanceProposal(user_id=user.id, name=name, target_allocation=target, current_allocation=cur, trades=trades, estimated_charges=round(est_charges, 2), estimated_tax=round(est_tax, 2), rationale=rationale)
    db.add(prop)
    db.commit()
    return prop
