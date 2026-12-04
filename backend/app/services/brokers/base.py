from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


class BrokerError(Exception):
    """Base class for broker failures that should be surfaced to the user."""


class BrokerAuthError(BrokerError):
    """Credentials invalid or token expired - user must reconnect."""


class BrokerRateLimited(BrokerError):
    def __init__(self, retry_after: float = 5.0):
        super().__init__(f"Rate limited by broker; retry after {retry_after}s")
        self.retry_after = retry_after


class BrokerUnavailable(BrokerError):
    """Network or 5xx failure - safe to retry later."""


@dataclass(frozen=True)
class BrokerCapabilities:
    holdings: bool = True
    positions: bool = True
    orders: bool = True
    margins: bool = True
    live_quotes: bool = True
    historical: bool = True
    mutual_funds: bool = False
    websocket_feed: bool = False
    place_orders: bool = False
    notes: str = ""

    def as_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class NormalizedHolding:
    symbol: str
    exchange: str
    isin: str | None
    quantity: float
    average_price: float
    name: str | None = None
    raw: dict = field(default_factory=dict)


@dataclass
class NormalizedPosition:
    symbol: str
    exchange: str
    isin: str | None
    product: str
    quantity: float
    net_price: float
    realised_pnl: float
    raw: dict = field(default_factory=dict)


@dataclass
class NormalizedOrder:
    broker_order_id: str
    symbol: str
    exchange: str
    side: str
    order_type: str
    product: str
    quantity: int
    price: float | None
    trigger_price: float | None
    status: str
    filled_quantity: int
    average_fill_price: float | None
    created_at: datetime | None
    reference_id: str | None = None
    remark: str | None = None
    raw: dict = field(default_factory=dict)


@dataclass
class NormalizedTrade:
    broker_trade_id: str
    broker_order_id: str
    symbol: str
    exchange: str
    isin: str | None
    side: str
    quantity: float
    price: float
    traded_at: datetime
    raw: dict = field(default_factory=dict)


@dataclass
class NormalizedMargin:
    available_cash: float
    used_margin: float
    collateral: float
    raw: dict = field(default_factory=dict)


@dataclass
class OrderRequest:
    symbol: str
    exchange: str
    side: str  # BUY | SELL
    quantity: int
    order_type: str = "MARKET"  # MARKET | LIMIT | SL | SL_M
    product: str = "CNC"
    validity: str = "DAY"
    price: float | None = None
    trigger_price: float | None = None
    reference_id: str | None = None


class BrokerAdapter(ABC):
    key: str = "base"
    display_name: str = "Broker"
    capabilities: BrokerCapabilities = BrokerCapabilities()

    def __init__(self, credentials: dict, access_token: str | None = None):
        self.credentials = credentials
        self.access_token = access_token

    # ---- auth ------------------------------------------------------------
    @abstractmethod
    def authenticate(self) -> tuple[str, datetime | None]:
        """Return (access_token, expires_at). Raise BrokerAuthError on failure."""

    @abstractmethod
    def verify(self) -> dict:
        """Cheap call to confirm the token works; returns profile-ish dict."""

    # ---- read ------------------------------------------------------------
    @abstractmethod
    def get_holdings(self) -> list[NormalizedHolding]: ...

    @abstractmethod
    def get_positions(self) -> list[NormalizedPosition]: ...

    @abstractmethod
    def get_orders(self) -> list[NormalizedOrder]: ...

    @abstractmethod
    def get_trades_for_order(self, broker_order_id: str, segment: str = "CASH") -> list[NormalizedTrade]: ...

    @abstractmethod
    def get_margins(self) -> NormalizedMargin: ...

    @abstractmethod
    def get_quote(self, symbol: str, exchange: str = "NSE") -> dict: ...

    @abstractmethod
    def get_ltp(self, symbols: list[tuple[str, str]]) -> dict[str, float]:
        """symbols: [(exchange, symbol)] -> {"NSE:RELIANCE": 2500.0}"""

    @abstractmethod
    def get_historical(self, symbol: str, exchange: str, start: datetime, end: datetime, interval: str = "1day") -> list[dict]: ...

    # ---- write (only used in live mode, behind explicit confirmation) ----
    @abstractmethod
    def place_order(self, req: OrderRequest) -> NormalizedOrder: ...

    @abstractmethod
    def modify_order(self, broker_order_id: str, quantity: int, order_type: str, price: float | None, trigger_price: float | None, segment: str = "CASH") -> dict: ...

    @abstractmethod
    def cancel_order(self, broker_order_id: str, segment: str = "CASH") -> dict: ...
