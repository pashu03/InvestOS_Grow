"""API tests against the seeded demo database."""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from tests.conftest import DEMO_EMAIL, login


def _strong_pw():
    return "Str0ng!Passw0rd#" + uuid.uuid4().hex[:4]


# ---- auth ---------------------------------------------------------------
def test_register_weak_and_strong(client, seeded):
    email = f"u{uuid.uuid4().hex[:8]}@investos-test.com"
    r = client.post("/api/v1/auth/register", json={"email": email, "password": "alllowercase1", "full_name": "T"})
    assert r.status_code == 422
    r = client.post("/api/v1/auth/register", json={"email": email, "password": _strong_pw(), "full_name": "T"})
    assert r.status_code == 201, r.text
    assert "investos_access" in r.cookies and "investos_refresh" in r.cookies
    assert r.json()["csrf_token"]
    r = client.post("/api/v1/auth/register", json={"email": email, "password": _strong_pw()})
    assert r.status_code == 409


def test_login_wrong_password(client, seeded):
    r = client.post("/api/v1/auth/login", json={"email": DEMO_EMAIL, "password": "Wrong@12345"})
    assert r.status_code == 401


def test_me_and_csrf(auth_client):
    r = auth_client.get("/api/v1/auth/me")
    assert r.status_code == 200 and r.json()["email"] == DEMO_EMAIL
    saved = auth_client.headers.pop("X-CSRF-Token")
    r = auth_client.post("/api/v1/goals", json={"name": "x", "target_amount": 1, "target_date": "2030-01-01"})
    assert r.status_code == 403
    auth_client.headers["X-CSRF-Token"] = saved


def test_auth_rate_limit(seeded):
    from app.main import app

    with TestClient(app) as c:
        c.headers["X-Forwarded-For"] = "rl-test"
        codes = [c.post("/api/v1/auth/login", json={"email": "nobody@investos-test.com", "password": "Whatever@123"}).status_code for _ in range(settings.AUTH_RATE_LIMIT_PER_MINUTE + 2)]
    assert 429 in codes


def test_logout_then_401(client, seeded):
    login(client)
    r = client.post("/api/v1/auth/logout")
    assert r.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


# ---- portfolio ----------------------------------------------------------
def test_summary(auth_client):
    s = auth_client.get("/api/v1/portfolio/summary").json()
    for k in ("total_invested", "current_value", "day_pnl", "unrealized_pnl", "realized_pnl", "xirr_pct", "available_cash", "holdings_count"):
        assert k in s
    assert s["current_value"] > 0 and s["total_invested"] > 0
    assert s["holdings_count"] == 24
    assert s["is_demo"] is True


def test_performance_and_allocation(auth_client):
    p = auth_client.get("/api/v1/portfolio/performance?range=1Y").json()
    assert len(p["series"]) > 200 and p["comparison"]["portfolio"]["return_pct"] is not None
    assert "NIFTY 50" in p["comparison"]["benchmarks"] and p["risk"]["volatility_pct"] is not None
    a = auth_client.get("/api/v1/portfolio/allocation").json()
    assert sum(r["pct"] for r in a["by_asset_class"]) == pytest.approx(100, abs=0.5)
    assert sum(r["pct"] for r in a["by_sector"]) == pytest.approx(100, abs=0.5)
    assert 0 <= a["diversification"]["score"] <= 100


def test_risk_and_scenarios(auth_client):
    h = auth_client.get("/api/v1/risk/health").json()
    assert 0 <= h["score"] <= 100 and len(h["factors"]) == 8
    sc = auth_client.get("/api/v1/risk/scenarios/market_crash_20").json()
    assert sc["estimated_impact"] < 0 and sc["positions"]
    r = auth_client.post("/api/v1/risk/scenarios/custom", json={"label": "c", "shock_pct": -10})
    assert r.status_code == 200 and r.json()["estimated_impact"] < 0


def test_rebalance_proposal(auth_client):
    r = auth_client.post("/api/v1/rebalance/proposals", json={"model": "balanced"})
    assert r.status_code == 201
    body = r.json()
    assert body["trades"] and body["estimated_charges"] >= 0
    assert auth_client.get("/api/v1/rebalance/proposals").json()["items"]
    assert auth_client.delete(f"/api/v1/rebalance/proposals/{body['id']}").status_code == 204


def test_goals_crud(auth_client):
    r = auth_client.post("/api/v1/goals", json={"name": "Bike", "goal_type": "vehicle", "target_amount": 200000, "target_date": "2029-06-01", "monthly_contribution": 3000})
    assert r.status_code == 201
    gid = r.json()["id"]
    assert r.json()["months_remaining"] > 0
    r = auth_client.patch(f"/api/v1/goals/{gid}", json={"monthly_contribution": 9000})
    assert r.status_code == 200 and r.json()["monthly_contribution"] == 9000
    assert any(g["id"] == gid for g in auth_client.get("/api/v1/goals").json()["items"])
    assert auth_client.delete(f"/api/v1/goals/{gid}").status_code == 204
    assert auth_client.post("/api/v1/goals", json={"name": "past", "target_amount": 1, "target_date": "2000-01-01"}).status_code == 422


def test_watchlist_and_alerts(auth_client):
    inst = auth_client.get("/api/v1/market/search?q=INFY").json()["items"][0]
    wl = auth_client.get("/api/v1/watchlist").json()["watchlists"][0]
    r = auth_client.post(f"/api/v1/watchlist/{wl['id']}/items", json={"instrument_id": inst["id"], "target_price": 2000})
    assert r.status_code == 201
    item_id = r.json()["id"]
    assert auth_client.post(f"/api/v1/watchlist/{wl['id']}/items", json={"instrument_id": inst["id"]}).status_code == 409
    items = next(w for w in auth_client.get("/api/v1/watchlist").json()["watchlists"] if w["id"] == wl["id"])["items"]
    assert any(i["id"] == item_id and i["last_price"] for i in items)
    assert auth_client.delete(f"/api/v1/watchlist/{wl['id']}/items/{item_id}").status_code == 204
    r = auth_client.post("/api/v1/watchlist/alerts", json={"instrument_id": inst["id"], "condition": "above", "threshold": 10})
    assert r.status_code == 201
    assert any(a["id"] == r.json()["id"] for a in auth_client.get("/api/v1/watchlist/alerts").json()["items"])


def test_ai_ask_local(auth_client):
    r = auth_client.post("/api/v1/ai/ask", json={"question": "Is my portfolio properly diversified?"})
    assert r.status_code == 200
    m = r.json()["message"]
    assert m["provider"] == "local" and "(demo data)" in m["content"]
    conv = r.json()["conversation_id"]
    r2 = auth_client.post("/api/v1/ai/ask", json={"question": "What happens if the market falls by 20%?", "conversation_id": conv})
    assert r2.json()["conversation_id"] == conv
    assert len(auth_client.get(f"/api/v1/ai/conversations/{conv}").json()["messages"]) == 4
    assert auth_client.get("/api/v1/ai/brief").json()["insights"]


def test_paper_order_flow(auth_client):
    inst = auth_client.get("/api/v1/market/search?q=ITC").json()["items"][0]
    before = next((h["quantity"] for h in auth_client.get("/api/v1/portfolio/holdings").json()["items"] if h["instrument_id"] == inst["id"]), 0)
    body = {"instrument_id": inst["id"], "side": "BUY", "quantity": 3, "order_type": "MARKET"}
    pv = auth_client.post("/api/v1/orders/preview", json=body)
    assert pv.status_code == 200 and pv.json()["mode"] == "paper" and pv.json()["can_place"]
    r = auth_client.post("/api/v1/orders", json={**body, "preview_token": "bogus", "confirm": True})
    assert r.status_code == 400
    r = auth_client.post("/api/v1/orders", json={**body, "preview_token": pv.json()["preview_token"], "confirm": False})
    assert r.status_code == 400
    r = auth_client.post("/api/v1/orders", json={**body, "preview_token": pv.json()["preview_token"], "confirm": True})
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "EXECUTED" and r.json()["average_fill_price"] > 0
    after = next(h["quantity"] for h in auth_client.get("/api/v1/portfolio/holdings").json()["items"] if h["instrument_id"] == inst["id"])
    assert after == pytest.approx(before + 3)
    assert auth_client.get("/api/v1/orders").json()["total"] >= 1


def test_live_mode_blocked(auth_client):
    r = auth_client.patch("/api/v1/users/me/mode", json={"trading_mode": "live"})
    assert r.status_code == 403


def test_reports_formats(auth_client):
    expected = {"csv": "text/csv", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "pdf": "application/pdf"}
    for fmt, ct in expected.items():
        r = auth_client.get(f"/api/v1/reports/holdings?format={fmt}")
        assert r.status_code == 200 and r.headers["content-type"].startswith(ct) and len(r.content) > 100
    assert auth_client.get("/api/v1/reports/transactions").json()["rows"]
    assert auth_client.get("/api/v1/reports/nope").status_code == 404


def test_csv_import_dedupe(auth_client):
    body = "Symbol,Type,Quantity,Price,Date\nINFY,BUY,10,1500,2021-05-02\nTCS,BUY,2,3800,15/06/2021\n"
    files = {"file": ("t.csv", body.encode(), "text/csv")}
    r = auth_client.post("/api/v1/transactions/import/csv", files=files, data={"dry_run": "true"})
    assert r.status_code == 200 and r.json()["parsed"] == 2 and r.json()["imported"] == 0
    r = auth_client.post("/api/v1/transactions/import/csv", files=files)
    assert r.status_code == 200 and r.json()["imported"] == 2
    r = auth_client.post("/api/v1/transactions/import/csv", files=files)
    assert r.json()["imported"] == 0 and r.json()["skipped_duplicates"] == 2


def test_tenant_isolation(client, seeded):
    demo = login(client)
    holding_id = demo.get("/api/v1/portfolio/holdings").json()["items"][0]["id"]
    goal_id = demo.get("/api/v1/goals").json()["items"][0]["id"]
    demo.post("/api/v1/auth/logout")
    client.cookies.clear()
    email = f"other{uuid.uuid4().hex[:6]}@investos-test.com"
    r = client.post("/api/v1/auth/register", json={"email": email, "password": _strong_pw()})
    assert r.status_code == 201
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    assert client.get(f"/api/v1/portfolio/holdings/{holding_id}").status_code == 404
    assert client.delete(f"/api/v1/goals/{goal_id}").status_code == 404
    assert client.get("/api/v1/portfolio/summary").json()["holdings_count"] == 0
    assert client.get("/api/v1/goals").json()["items"] == []
