"""Pure unit tests for the deterministic calculation engine (no DB)."""
from __future__ import annotations

import io
from datetime import date

import pytest

from app.services.analytics import allocation as alloc
from app.services.analytics import overlap as ovl
from app.services.analytics import risk
from app.services.analytics.charges import estimate_charges
from app.services.analytics.health import DEFAULT_WEIGHTS, HealthInputs, compute_health_score
from app.services.analytics.returns import CashFlow, cagr, time_weighted_return, xirr
from app.services.analytics.scenario import ScenarioPosition, run_scenario
from app.services.analytics.tax import LotBook, estimate_tax
from app.services.brokers.importers.csv_importer import parse_transactions_csv
from app.services.goals import future_value, required_monthly


# ---- returns ------------------------------------------------------------
def test_xirr_single_period():
    flows = [CashFlow(date(2023, 1, 1), -100_000), CashFlow(date(2024, 1, 1), 121_000)]
    assert xirr(flows) == pytest.approx(21.0, abs=0.1)


def test_xirr_sip_series_positive_and_stable():
    flows = [CashFlow(date(2023, m, 5), -10_000) for m in range(1, 13)]
    flows.append(CashFlow(date(2024, 1, 5), 132_000))
    r = xirr(flows)
    assert r is not None and 15 < r < 25
    assert xirr(list(reversed(flows))) == r  # order independent


def test_xirr_undefined_cases():
    assert xirr([CashFlow(date(2023, 1, 1), -100), CashFlow(date(2024, 1, 1), -50)]) is None
    assert xirr([CashFlow(date(2023, 1, 1), -100)]) is None
    assert xirr([]) is None


def test_cagr():
    assert cagr(100, 121, 2) == pytest.approx(10.0, abs=0.01)
    assert cagr(100, 121, 0.5) is None
    assert cagr(0, 121, 2) is None


def test_time_weighted_return_ignores_flows():
    # value 100 -> 110 (no flow) -> deposit 100 -> 210 -> 231
    values = [100, 110, 210, 231]
    flows = [0, 0, 100, 0]
    assert time_weighted_return(values, flows) == pytest.approx(21.0, abs=0.01)
    assert time_weighted_return([100], [0]) is None


# ---- risk ---------------------------------------------------------------
def test_max_drawdown():
    dd = risk.max_drawdown([100, 120, 90, 130])
    assert dd["max_drawdown_pct"] == pytest.approx(-25.0)
    assert dd["peak_index"] == 1 and dd["trough_index"] == 2 and dd["recovered"] is True


def test_volatility_and_sharpe():
    flat = [100.0] * 30
    assert risk.annualised_volatility(flat) == 0.0
    rising = [100 * (1.001**i) for i in range(60)]
    assert risk.annualised_volatility(rising) is not None
    assert risk.sharpe_ratio(rising) is None or risk.sharpe_ratio(rising) > 0
    falling = [100 * (0.995**i) for i in range(60)]
    s = risk.sharpe_ratio(falling)
    assert s is None or s < 0


def test_beta_identical_series():
    import numpy as np

    rng = np.random.default_rng(1)
    series = list(100 * np.cumprod(1 + rng.normal(0.0005, 0.01, 120)))
    assert risk.beta(series, series) == pytest.approx(1.0, abs=0.01)
    assert risk.beta(series[:5], series[:5]) is None


# ---- allocation ---------------------------------------------------------
def _pos(sym, value, sector="IT", cls="equity"):
    return alloc.Position(sym, sym, sym, cls, sector, "large", value, value)


def test_hhi_and_effective_number():
    even = [_pos(f"S{i}", 100) for i in range(4)]
    assert alloc.herfindahl_index(even) == pytest.approx(0.25)
    assert alloc.effective_number(0.25) == 4.0
    single = [_pos("A", 100)]
    assert alloc.herfindahl_index(single) == 1.0
    assert alloc.herfindahl_index([]) == 0.0


def test_concentration_warnings():
    positions = [_pos("BIG", 50, "Banking"), _pos("A", 25, "IT"), _pos("B", 25, "FMCG")]
    w = alloc.concentration_warnings(positions)
    types = {(x["type"], x["label"]) for x in w}
    assert ("single_position", "BIG") in types
    assert ("sector", "Banking") in types
    assert alloc.concentration_warnings([_pos("A", 10), _pos("B", 10), _pos("C", 10), _pos("D", 10), _pos("E", 10)], sector_limit=200) == []


# ---- health -------------------------------------------------------------
def test_health_score_bounds_and_weights():
    inp = HealthInputs(diversification_score=70, sector_hhi=0.2, asset_allocation={"equity": 65}, volatility_pct=14, sharpe=1.0, quality_score=60, mf_overlap_penalty=20, goal_alignment=80)
    out = compute_health_score(inp)
    assert 0 <= out["score"] <= 100
    assert out["grade"] in "ABCD"
    assert sum(f["weight"] for f in out["factors"]) == pytest.approx(1.0, abs=0.01)
    assert set(f["key"] for f in out["factors"]) == set(DEFAULT_WEIGHTS)
    worst = HealthInputs(diversification_score=0, sector_hhi=1.0, asset_allocation={"equity": 0}, volatility_pct=60, sharpe=-2, quality_score=0, mf_overlap_penalty=100, goal_alignment=0)
    assert 0 <= compute_health_score(worst)["score"] < 20
    best = HealthInputs(diversification_score=100, sector_hhi=0.05, asset_allocation={"equity": 65}, volatility_pct=10, sharpe=2, quality_score=100, mf_overlap_penalty=0, goal_alignment=100)
    assert compute_health_score(best)["score"] > 90


# ---- overlap ------------------------------------------------------------
def test_overlap():
    a = {"X": 10.0, "Y": 20.0, "Z": 5.0}
    b = {"X": 15.0, "Y": 5.0, "W": 30.0}
    assert ovl.pairwise_overlap(a, b) == 15.0
    m = ovl.overlap_matrix({"A": a, "B": b, "C": {"Q": 50.0}})
    assert m["pairs"][0]["overlap_pct"] == 15.0 and m["pairs"][-1]["overlap_pct"] == 0.0
    assert ovl.overlap_penalty(m["pairs"]) == pytest.approx(5.0)


# ---- scenario -----------------------------------------------------------
def test_scenario_market_shock_uses_beta():
    pos = [ScenarioPosition("HI", "High beta", 1000, "equity", "IT", 1.5), ScenarioPosition("CASH", "Cash", 1000, "cash", None, None)]
    out = run_scenario(pos, {"type": "market", "shock_pct": -20, "label": "t"})
    rows = {r["symbol"]: r for r in out["positions"]}
    assert rows["HI"]["impact_pct"] == -30.0 and rows["HI"]["value_after"] == 700.0
    assert rows["CASH"]["impact_pct"] == 0.0
    assert out["estimated_impact"] == -300.0
    assert out["estimated_impact_pct"] == -15.0


# ---- tax ----------------------------------------------------------------
def test_lotbook_fifo_and_tax():
    book = LotBook()
    book.buy("X", 10, 100, date(2022, 1, 1))
    book.buy("X", 10, 200, date(2023, 6, 1))
    gain = book.sell("X", 15, 300, date(2023, 9, 1))
    assert gain == pytest.approx(10 * 200 + 5 * 100)
    assert book.open_quantity("X") == 5 and book.average_cost("X") == 200.0
    lt = [r for r in book.realised if r.long_term]
    st = [r for r in book.realised if not r.long_term]
    assert sum(r.gain for r in lt) == 2000 and sum(r.gain for r in st) == 500
    tax = estimate_tax(book.realised, stcg_rate=0.20, ltcg_rate=0.125, ltcg_exemption=125_000)
    assert tax["long_term_gain"] == 2000 and tax["taxable_long_term_gain"] == 0 and tax["estimated_ltcg_tax"] == 0
    assert tax["estimated_stcg_tax"] == pytest.approx(100.0)
    big = estimate_tax(book.realised, 0.20, 0.125, ltcg_exemption=1000)
    assert big["estimated_ltcg_tax"] == pytest.approx(125.0)
    book.split("X", 2)
    assert book.open_quantity("X") == 10 and book.average_cost("X") == 100.0


# ---- charges ------------------------------------------------------------
def test_charges_buy_vs_sell():
    buy = estimate_charges("BUY", 10, 1000)
    sell = estimate_charges("SELL", 10, 1000)
    assert buy["stamp_duty"] > 0 and sell["stamp_duty"] == 0
    assert buy["dp_charges"] == 0 and sell["dp_charges"] > 0
    assert buy["net_amount"] == pytest.approx(10_000 + buy["total"])
    assert sell["net_amount"] == pytest.approx(10_000 - sell["total"])
    assert buy["brokerage"] <= 20.0


# ---- importers ----------------------------------------------------------
def test_csv_importer_mixed_dates_and_types():
    body = "Symbol,Type,Quantity,Price,Date\nINFY,BUY,10,1500,2024-05-02\nTCS,Sell,2,3800,15/06/2024\nITC,SIP,5.5,420.5,02-Jan-2024\n"
    res = parse_transactions_csv(body.encode(), "t.csv")
    assert not res.errors and len(res.transactions) == 3
    assert [t.txn_type for t in res.transactions] == ["buy", "sell", "sip"]
    assert res.transactions[1].trade_date == date(2024, 6, 15)
    assert res.transactions[2].amount == pytest.approx(5.5 * 420.5)


def test_csv_importer_missing_column():
    res = parse_transactions_csv(b"Foo,Bar\n1,2\n", "x.csv")
    assert res.transactions == [] and res.errors and "Missing columns" in res.errors[0]["error"]


def test_xlsx_importer():
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["Stock", "Transaction Type", "Qty", "Rate", "Trade Date"])
    ws.append(["RELIANCE", "Purchase", 3, 2500, "2024-03-01"])
    ws.append(["HDFCBANK", "Redemption", 1, 1600, "2024-04-01"])
    buf = io.BytesIO()
    wb.save(buf)
    res = parse_transactions_csv(buf.getvalue(), "t.xlsx")
    assert not res.errors and len(res.transactions) == 2
    assert res.transactions[0].txn_type == "buy" and res.transactions[1].txn_type == "sell"


# ---- goals --------------------------------------------------------------
def test_goal_math():
    assert future_value(1000, 0, 12, 12) == pytest.approx(1000 * (1.01**12))
    assert future_value(0, 100, 0, 10) == 1000
    need = required_monthly(100_000, 0, 12, 12)
    assert future_value(0, need, 12, 12) == pytest.approx(100_000, rel=1e-6)
    assert required_monthly(100, 1000, 12, 12) == 0.0
