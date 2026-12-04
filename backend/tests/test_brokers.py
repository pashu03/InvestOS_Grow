"""Broker layer tests with a fake Groww SDK client."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.crypto import encrypt_json
from app.models import BrokerConnection, Holding, Transaction, User
from app.services.brokers import get_adapter_class, list_brokers
from app.services.brokers import groww as groww_mod
from app.services.brokers.base import BrokerError


class FakeGroww:
    SEGMENT_CASH = "CASH"
    SEGMENT_FNO = "FNO"
    calls: list[str] = []

    def __init__(self, token):
        self.token = token

    @staticmethod
    def get_access_token(api_key, totp=None, secret=None):
        if api_key == "bad":
            raise Exception("401 unauthorized")
        return {"token": "tok-" + api_key}

    def get_user_profile(self, timeout=None):
        return {"name": "Fake User", "email": "f@x"}

    def get_holdings_for_user(self, timeout=None):
        return {"holdings": [
            {"isin": "INE467B01029", "trading_symbol": "TCS", "quantity": 4.0, "average_price": 3500},
            {"isin": "INE009A01021", "trading_symbol": "INFY", "quantity": 0.0, "average_price": 1400},
        ]}

    def get_positions_for_user(self, segment=None, timeout=None):
        return {"positions": [{"trading_symbol": "TCS", "segment": "CASH", "exchange": "NSE", "symbol_isin": "INE467B01029", "quantity": 4, "product": "CNC", "net_price": 3500.0, "realised_pnl": 0.0}]}

    def get_order_list(self, segment=None, page=0, page_size=25, timeout=None):
        if page > 0:
            return {"order_list": []}
        return {"order_list": [
            {"groww_order_id": "GO1", "trading_symbol": "TCS", "exchange": "NSE", "transaction_type": "BUY", "order_type": "MARKET", "product": "CNC", "quantity": 4, "price": None, "trigger_price": None, "order_status": "EXECUTED", "filled_quantity": 4, "average_fill_price": 3500.0, "created_at": "2024-06-03T10:00:00Z", "order_reference_id": "REF1", "remark": None},
            {"groww_order_id": "GO2", "trading_symbol": "INFY", "exchange": "NSE", "transaction_type": "BUY", "order_type": "LIMIT", "product": "CNC", "quantity": 1, "price": 1000, "order_status": "CANCELLED", "filled_quantity": 0, "created_at": 1717400000000},
        ]}

    def get_trade_list_for_order(self, groww_order_id, segment, page, page_size, timeout=None):
        if groww_order_id != "GO1":
            return {"trade_list": []}
        return {"trade_list": [{"groww_trade_id": "T1", "groww_order_id": "GO1", "trading_symbol": "TCS", "exchange": "NSE", "isin": "INE467B01029", "transaction_type": "BUY", "quantity": 4, "price": 3500.0, "trade_date_time": "2024-06-03T10:01:00Z"}]}

    def get_available_margin_details(self, timeout=None):
        return {"clear_cash": 12345.5, "net_margin_used": 0, "collateral_available": 0}

    def get_quote(self, exchange, segment, trading_symbol, timeout=None):
        return {"last_price": 3600.0, "day_change": 10.0, "day_change_perc": 0.28, "ohlc": {"open": 3590, "high": 3610, "low": 3580, "close": 3590}, "volume": 100, "week_52_high": 4000, "week_52_low": 3000, "last_trade_time": 1717400000000}

    def get_ltp(self, segment, exchange_trading_symbols, timeout=None):
        return {k: 3600.0 for k in exchange_trading_symbols}


@pytest.fixture
def fake_sdk(monkeypatch):
    monkeypatch.setattr(groww_mod, "GrowwAPI", FakeGroww)
    monkeypatch.setattr(groww_mod, "SDK_AVAILABLE", True)
    return FakeGroww


def test_registry():
    brokers = {b["key"]: b for b in list_brokers()}
    assert "groww" in brokers and brokers["groww"]["capabilities"]["mutual_funds"] is False
    assert brokers["groww"]["capabilities"]["holdings"] is True
    for k in ("zerodha", "upstox", "angelone"):
        assert brokers[k]["available"] is False
        with pytest.raises(BrokerError):
            get_adapter_class(k)({}).get_holdings()
    with pytest.raises(KeyError):
        get_adapter_class("nope")


def test_groww_adapter_normalisation(fake_sdk):
    A = get_adapter_class("groww")
    ad = A({"auth_method": "api_secret", "api_key": "k1", "api_secret": "s"})
    token, exp = ad.authenticate()
    assert token == "tok-k1" and exp is not None
    assert ad.verify()["name"] == "Fake User"
    h = ad.get_holdings()
    assert len(h) == 1 and h[0].symbol == "TCS" and h[0].isin == "INE467B01029" and h[0].quantity == 4.0
    orders = ad.get_orders()
    assert [o.broker_order_id for o in orders] == ["GO1", "GO2"]
    assert orders[0].status == "EXECUTED" and orders[0].created_at.year == 2024 and orders[1].created_at is not None
    ltp = ad.get_ltp([("NSE", "TCS"), ("NSE", "INFY")])
    assert ltp == {"NSE:TCS": 3600.0, "NSE:INFY": 3600.0}
    q = ad.get_quote("TCS")
    assert q["last_price"] == 3600.0 and q["is_live"] is True and q["source"] == "groww"
    m = ad.get_margins()
    assert m.available_cash == 12345.5
    trades = ad.get_trades_for_order("GO1")
    assert trades[0].broker_trade_id == "T1" and trades[0].quantity == 4
    with pytest.raises(Exception):
        A({"auth_method": "api_secret", "api_key": "bad", "api_secret": "s"}).authenticate()


def test_sync_connection_end_to_end(fake_sdk, db, seeded, monkeypatch):
    from app.services import portfolio as P
    from app.services.sync import sync_connection

    monkeypatch.setattr(settings, "APP_MODE", "connected")
    user = User(email=f"sync{uuid.uuid4().hex[:6]}@investos-test.com", hashed_password="x", data_mode="connected", is_verified=True)
    db.add(user)
    db.flush()
    conn = BrokerConnection(user_id=user.id, broker="groww", auth_method="api_secret", credentials_enc=encrypt_json({"auth_method": "api_secret", "api_key": "k1", "api_secret": "s"}))
    db.add(conn)
    db.commit()
    assert P.is_demo_for(user) is False

    stats = sync_connection(db, conn, user)
    assert stats["holdings"] == 1 and stats["trades_imported"] == 1 and stats["trades_skipped"] == 0
    assert conn.status == "connected" and conn.last_sync_at is not None and conn.sync_stats["available_cash"] == 12345.5
    holdings = db.scalars(select(Holding).where(Holding.user_id == user.id)).all()
    assert len(holdings) == 1 and holdings[0].source == "broker" and holdings[0].quantity == 4.0 and holdings[0].is_demo is False
    assert holdings[0].current_price == 3600.0
    txns = db.scalars(select(Transaction).where(Transaction.user_id == user.id)).all()
    assert len(txns) == 1 and txns[0].source == "broker" and txns[0].external_id == "T1"

    stats2 = sync_connection(db, conn, user)
    assert stats2["trades_imported"] == 0 and stats2["trades_skipped"] == 1
    assert db.scalar(select(Transaction).where(Transaction.user_id == user.id).with_only_columns(Transaction.id)) is not None
    assert len(db.scalars(select(Transaction).where(Transaction.user_id == user.id)).all()) == 1
