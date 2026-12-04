"""Stubs for brokers on the roadmap. They register capabilities and refuse to connect
with a clear message, so the UI can list them without pretending they work."""
from __future__ import annotations

from datetime import datetime

from app.services.brokers.base import BrokerAdapter, BrokerCapabilities, BrokerError
from app.services.brokers.registry import register


class _NotImplementedAdapter(BrokerAdapter):
    available = False
    auth_methods: list[str] = []
    capabilities = BrokerCapabilities(notes="Planned. Adapter not implemented yet.")

    def _nope(self):
        raise BrokerError(f"{self.display_name} integration is not available yet.")

    def authenticate(self) -> tuple[str, datetime | None]:
        self._nope()

    def verify(self):
        self._nope()

    def get_holdings(self):
        self._nope()

    def get_positions(self):
        self._nope()

    def get_orders(self):
        self._nope()

    def get_trades_for_order(self, broker_order_id, segment="CASH"):
        self._nope()

    def get_margins(self):
        self._nope()

    def get_quote(self, symbol, exchange="NSE"):
        self._nope()

    def get_ltp(self, symbols):
        self._nope()

    def get_historical(self, symbol, exchange, start, end, interval="1day"):
        self._nope()

    def place_order(self, req):
        self._nope()

    def modify_order(self, *a, **k):
        self._nope()

    def cancel_order(self, *a, **k):
        self._nope()


@register
class ZerodhaAdapter(_NotImplementedAdapter):
    key = "zerodha"
    display_name = "Zerodha (Kite Connect)"


@register
class UpstoxAdapter(_NotImplementedAdapter):
    key = "upstox"
    display_name = "Upstox"


@register
class AngelOneAdapter(_NotImplementedAdapter):
    key = "angelone"
    display_name = "Angel One (SmartAPI)"
