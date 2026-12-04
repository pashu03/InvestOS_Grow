"""Transaction charge estimation for Indian equity delivery trades.

Rates reflect public schedules as of late 2025 and are deliberately kept in one
place so they can be updated without touching the order flow.
"""
from __future__ import annotations

BROKERAGE_PCT = 0.001  # 0.1% (Groww delivery) capped
BROKERAGE_CAP = 20.0
BROKERAGE_MIN = 2.0
STT_DELIVERY_PCT = 0.001  # 0.1% both sides
EXCHANGE_TXN_PCT_NSE = 0.0000297
EXCHANGE_TXN_PCT_BSE = 0.0000375
SEBI_PCT = 0.000001
STAMP_DUTY_BUY_PCT = 0.00015
GST_PCT = 0.18
DP_CHARGE_SELL = 18.5  # per scrip per day on sell (includes GST)


def estimate_charges(side: str, quantity: float, price: float, exchange: str = "NSE") -> dict:
    turnover = quantity * price
    brokerage = min(BROKERAGE_CAP, max(BROKERAGE_MIN, turnover * BROKERAGE_PCT)) if turnover > 0 else 0.0
    stt = turnover * STT_DELIVERY_PCT
    exch = turnover * (EXCHANGE_TXN_PCT_BSE if exchange == "BSE" else EXCHANGE_TXN_PCT_NSE)
    sebi = turnover * SEBI_PCT
    stamp = turnover * STAMP_DUTY_BUY_PCT if side.upper() == "BUY" else 0.0
    gst = (brokerage + exch + sebi) * GST_PCT
    dp = DP_CHARGE_SELL if side.upper() == "SELL" else 0.0
    total = brokerage + stt + exch + sebi + stamp + gst + dp
    return {
        "turnover": round(turnover, 2),
        "brokerage": round(brokerage, 2),
        "stt": round(stt, 2),
        "exchange_charges": round(exch, 2),
        "sebi_charges": round(sebi, 2),
        "stamp_duty": round(stamp, 2),
        "gst": round(gst, 2),
        "dp_charges": round(dp, 2),
        "total": round(total, 2),
        "net_amount": round(turnover + total if side.upper() == "BUY" else turnover - total, 2),
        "breakeven_pct": round(total / turnover * 100.0, 3) if turnover else 0.0,
    }
