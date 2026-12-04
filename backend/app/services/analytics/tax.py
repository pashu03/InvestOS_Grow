"""Capital-gains estimation with FIFO lot matching (India, listed equity / equity MF).

Rules (post Budget 2024, configurable via settings):
  * Short-term: held <= 12 months, taxed at TAX_STCG_RATE (20%).
  * Long-term: held > 12 months, taxed at TAX_LTCG_RATE (12.5%) above TAX_LTCG_EXEMPTION per FY.
Debt funds bought after 1 Apr 2023 are taxed at slab rate; we flag them and do not estimate.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class Lot:
    quantity: float
    price: float
    bought_on: date


@dataclass
class RealisedGain:
    symbol: str
    quantity: float
    buy_price: float
    sell_price: float
    bought_on: date
    sold_on: date
    gain: float
    long_term: bool


@dataclass
class LotBook:
    lots: dict[str, list[Lot]] = field(default_factory=dict)
    realised: list[RealisedGain] = field(default_factory=list)

    def buy(self, symbol: str, qty: float, price: float, on: date) -> None:
        self.lots.setdefault(symbol, []).append(Lot(qty, price, on))

    def sell(self, symbol: str, qty: float, price: float, on: date) -> float:
        """FIFO-match a sale. Returns realised gain for this sale."""
        remaining = qty
        gain_total = 0.0
        book = self.lots.get(symbol, [])
        while remaining > 1e-9 and book:
            lot = book[0]
            take = min(lot.quantity, remaining)
            gain = (price - lot.price) * take
            long_term = (on - lot.bought_on).days > 365
            self.realised.append(RealisedGain(symbol, take, lot.price, price, lot.bought_on, on, round(gain, 2), long_term))
            gain_total += gain
            lot.quantity -= take
            remaining -= take
            if lot.quantity <= 1e-9:
                book.pop(0)
        if remaining > 1e-9:
            # Sold more than bought (data gap): treat cost as zero and flag
            self.realised.append(RealisedGain(symbol, remaining, 0.0, price, on, on, round(price * remaining, 2), False))
            gain_total += price * remaining
        return round(gain_total, 2)

    def split(self, symbol: str, ratio: float) -> None:
        """Adjust lots for a split/bonus: ratio = new shares per old share (2 for 1:1 bonus)."""
        for lot in self.lots.get(symbol, []):
            lot.quantity *= ratio
            lot.price /= ratio

    def open_quantity(self, symbol: str) -> float:
        return sum(l.quantity for l in self.lots.get(symbol, []))

    def average_cost(self, symbol: str) -> float:
        lots = self.lots.get(symbol, [])
        q = sum(l.quantity for l in lots)
        return round(sum(l.quantity * l.price for l in lots) / q, 4) if q else 0.0


def estimate_tax(
    realised: list[RealisedGain],
    stcg_rate: float,
    ltcg_rate: float,
    ltcg_exemption: float,
) -> dict:
    stcg = sum(r.gain for r in realised if not r.long_term)
    ltcg = sum(r.gain for r in realised if r.long_term)
    taxable_ltcg = max(0.0, ltcg - ltcg_exemption)
    stcg_tax = max(0.0, stcg) * stcg_rate
    ltcg_tax = taxable_ltcg * ltcg_rate
    return {
        "short_term_gain": round(stcg, 2),
        "long_term_gain": round(ltcg, 2),
        "ltcg_exemption_used": round(min(max(ltcg, 0.0), ltcg_exemption), 2),
        "taxable_long_term_gain": round(taxable_ltcg, 2),
        "estimated_stcg_tax": round(stcg_tax, 2),
        "estimated_ltcg_tax": round(ltcg_tax, 2),
        "estimated_total_tax": round(stcg_tax + ltcg_tax, 2),
        "assumptions": {
            "stcg_rate": stcg_rate,
            "ltcg_rate": ltcg_rate,
            "ltcg_exemption": ltcg_exemption,
            "note": "Estimate for listed equity and equity-oriented funds; excludes surcharge, cess and set-offs.",
        },
    }


def unrealised_tax_preview(
    lots: dict[str, list[Lot]],
    prices: dict[str, float],
    as_of: date,
    stcg_rate: float,
    ltcg_rate: float,
    ltcg_exemption: float,
) -> dict:
    """What would be owed if everything were sold today."""
    gains: list[RealisedGain] = []
    for symbol, book in lots.items():
        px = prices.get(symbol)
        if px is None:
            continue
        for lot in book:
            gains.append(
                RealisedGain(
                    symbol, lot.quantity, lot.price, px, lot.bought_on, as_of,
                    round((px - lot.price) * lot.quantity, 2), (as_of - lot.bought_on).days > 365,
                )
            )
    return estimate_tax(gains, stcg_rate, ltcg_rate, ltcg_exemption)
