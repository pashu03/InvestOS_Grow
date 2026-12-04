"""Groww adapter built on the official `growwapi` Python SDK (v1.5).

Verified against the SDK source and https://groww.in/trade-api/docs/python-sdk:
  * Auth: GrowwAPI.get_access_token(api_key, secret=...) for API-key+secret
    (requires daily approval in Groww), or get_access_token(api_key, totp=...)
    for the TOTP flow (no daily approval). We never ask for the Groww password.
  * Holdings: get_holdings_for_user -> {"holdings": [...]} (equity demat only).
  * Positions, orders, trades, margins, quotes, LTP, historical candles.
  * Mutual fund holdings are NOT exposed by the Trade API; those come from
    CAS / CSV imports (see importers/).
Rate limits (per docs): orders 10/s, live data 10/s, non-trading 20/s,
token endpoint 150/day. We retry with backoff on 429 and 5xx.
"""
from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta

from app.core.logging import get_logger
from app.services.brokers.base import (
    BrokerAdapter,
    BrokerAuthError,
    BrokerCapabilities,
    BrokerError,
    BrokerRateLimited,
    BrokerUnavailable,
    NormalizedHolding,
    NormalizedMargin,
    NormalizedOrder,
    NormalizedPosition,
    NormalizedTrade,
    OrderRequest,
)
from app.services.brokers.registry import register

log = get_logger("broker.groww")

try:  # The SDK is optional at import time so tests run without it.
    from growwapi import GrowwAPI
    from growwapi.groww.exceptions import (
        GrowwAPIAuthenticationException,
        GrowwAPIAuthorisationException,
        GrowwAPIBadRequestException,
        GrowwAPIException,
        GrowwAPIRateLimitException,
        GrowwAPITimeoutException,
    )

    SDK_AVAILABLE = True
except Exception:  # pragma: no cover
    GrowwAPI = None  # type: ignore
    SDK_AVAILABLE = False


def _ts(ms_or_str) -> datetime | None:
    if ms_or_str is None:
        return None
    try:
        if isinstance(ms_or_str, (int, float)):
            return datetime.fromtimestamp(ms_or_str / 1000.0, tz=UTC)
        s = str(ms_or_str).replace("Z", "+00:00")
        return datetime.fromisoformat(s)
    except Exception:
        return None


def _retry(fn, attempts: int = 3, base_delay: float = 0.8):
    last: Exception | None = None
    for i in range(attempts):
        try:
            return fn()
        except GrowwAPIRateLimitException as exc:  # type: ignore[misc]
            last = exc
            time.sleep(base_delay * (2**i))
        except GrowwAPITimeoutException as exc:  # type: ignore[misc]
            last = exc
            time.sleep(base_delay * (2**i))
        except (GrowwAPIAuthenticationException, GrowwAPIAuthorisationException) as exc:  # type: ignore[misc]
            raise BrokerAuthError("Groww rejected the access token. Please reconnect.") from exc
        except GrowwAPIBadRequestException as exc:  # type: ignore[misc]
            raise BrokerError(f"Groww rejected the request: {exc}") from exc
        except GrowwAPIException as exc:  # type: ignore[misc]
            last = exc
            time.sleep(base_delay * (2**i))
    if isinstance(last, GrowwAPIRateLimitException):  # type: ignore[misc]
        raise BrokerRateLimited(retry_after=base_delay * (2**attempts))
    raise BrokerUnavailable(f"Groww is unreachable: {last}")


@register
class GrowwAdapter(BrokerAdapter):
    key = "groww"
    display_name = "Groww"
    available = SDK_AVAILABLE
    auth_methods = ["totp", "api_secret"]
    capabilities = BrokerCapabilities(
        holdings=True,
        positions=True,
        orders=True,
        margins=True,
        live_quotes=True,
        historical=True,
        mutual_funds=False,
        websocket_feed=True,
        place_orders=True,
        notes="Equity & F&O via Trade API. Mutual funds via CAS/CSV import only. Token: ~daily approval (API secret) or TOTP.",
    )

    def __init__(self, credentials: dict, access_token: str | None = None):
        super().__init__(credentials, access_token)
        if not SDK_AVAILABLE:
            raise BrokerUnavailable("growwapi SDK is not installed on the server.")
        self._client = None

    # ---- auth ------------------------------------------------------------
    def authenticate(self) -> tuple[str, datetime | None]:
        method = self.credentials.get("auth_method", "api_secret")
        api_key = self.credentials.get("api_key", "")
        if not api_key:
            raise BrokerAuthError("Groww API key is missing.")
        try:
            if method == "totp":
                import pyotp

                totp_secret = self.credentials.get("totp_secret", "")
                if not totp_secret:
                    raise BrokerAuthError("TOTP secret is missing.")
                code = pyotp.TOTP(totp_secret).now()
                resp = GrowwAPI.get_access_token(api_key=api_key, totp=code)
            else:
                secret = self.credentials.get("api_secret", "")
                if not secret:
                    raise BrokerAuthError("Groww API secret is missing.")
                resp = GrowwAPI.get_access_token(api_key=api_key, secret=secret)
        except BrokerAuthError:
            raise
        except Exception as exc:
            msg = str(exc)
            if "401" in msg or "403" in msg or "auth" in msg.lower():
                raise BrokerAuthError("Groww did not accept the credentials. For API-key auth, approve the key on the Groww API keys page today.") from exc
            raise BrokerUnavailable(f"Could not reach Groww token endpoint: {msg}") from exc

        token = resp.get("token") or resp.get("access_token") if isinstance(resp, dict) else None
        if not token:
            raise BrokerAuthError("Groww returned no access token.")
        # API-secret tokens need daily re-approval; TOTP tokens are long-lived but we
        # still refresh every 20h to be safe.
        expires = datetime.now(UTC) + timedelta(hours=20)
        self.access_token = token
        self._client = None
        return token, expires

    def _c(self):
        if self._client is None:
            if not self.access_token:
                raise BrokerAuthError("No access token; authenticate first.")
            self._client = GrowwAPI(self.access_token)
        return self._client

    def verify(self) -> dict:
        c = self._c()
        try:
            prof = _retry(lambda: c.get_user_profile(timeout=10))
            return prof if isinstance(prof, dict) else {}
        except BrokerError:
            raise
        except Exception:
            # Fall back to margin call which exists on all plans
            m = _retry(lambda: c.get_available_margin_details(timeout=10))
            return {"margin_ok": bool(m)}

    # ---- read ------------------------------------------------------------
    def get_holdings(self) -> list[NormalizedHolding]:
        c = self._c()
        data = _retry(lambda: c.get_holdings_for_user(timeout=10)) or {}
        out = []
        for h in data.get("holdings", []):
            qty = float(h.get("quantity") or 0)
            if qty <= 0:
                continue
            out.append(
                NormalizedHolding(
                    symbol=h.get("trading_symbol", ""),
                    exchange="NSE",
                    isin=h.get("isin"),
                    quantity=qty,
                    average_price=float(h.get("average_price") or 0),
                    raw=h,
                )
            )
        return out

    def get_positions(self) -> list[NormalizedPosition]:
        c = self._c()
        data = _retry(lambda: c.get_positions_for_user(segment=c.SEGMENT_CASH, timeout=10)) or {}
        out = []
        for p in data.get("positions", []):
            out.append(
                NormalizedPosition(
                    symbol=p.get("trading_symbol", ""),
                    exchange=p.get("exchange", "NSE"),
                    isin=p.get("symbol_isin"),
                    product=p.get("product", "CNC"),
                    quantity=float(p.get("quantity") or 0),
                    net_price=float(p.get("net_price") or 0),
                    realised_pnl=float(p.get("realised_pnl") or 0),
                    raw=p,
                )
            )
        return out

    def get_orders(self) -> list[NormalizedOrder]:
        c = self._c()
        orders: list[NormalizedOrder] = []
        page = 0
        while page < 10:
            data = _retry(lambda: c.get_order_list(segment=c.SEGMENT_CASH, page=page, page_size=25, timeout=10)) or {}
            rows = data.get("order_list", [])
            for o in rows:
                orders.append(
                    NormalizedOrder(
                        broker_order_id=str(o.get("groww_order_id", "")),
                        symbol=o.get("trading_symbol", ""),
                        exchange=o.get("exchange", "NSE"),
                        side=o.get("transaction_type", "BUY"),
                        order_type=o.get("order_type", "MARKET"),
                        product=o.get("product", "CNC"),
                        quantity=int(o.get("quantity") or 0),
                        price=o.get("price"),
                        trigger_price=o.get("trigger_price"),
                        status=o.get("order_status", "NEW"),
                        filled_quantity=int(o.get("filled_quantity") or 0),
                        average_fill_price=o.get("average_fill_price"),
                        created_at=_ts(o.get("created_at")),
                        reference_id=o.get("order_reference_id"),
                        remark=o.get("remark"),
                        raw=o,
                    )
                )
            if len(rows) < 25:
                break
            page += 1
        return orders

    def get_trades_for_order(self, broker_order_id: str, segment: str = "CASH") -> list[NormalizedTrade]:
        c = self._c()
        data = _retry(lambda: c.get_trade_list_for_order(groww_order_id=broker_order_id, segment=segment, page=0, page_size=50, timeout=10)) or {}
        out = []
        for t in data.get("trade_list", []):
            out.append(
                NormalizedTrade(
                    broker_trade_id=str(t.get("groww_trade_id", "")),
                    broker_order_id=str(t.get("groww_order_id", broker_order_id)),
                    symbol=t.get("trading_symbol", ""),
                    exchange=t.get("exchange", "NSE"),
                    isin=t.get("isin"),
                    side=t.get("transaction_type", "BUY"),
                    quantity=float(t.get("quantity") or 0),
                    price=float(t.get("price") or 0),
                    traded_at=_ts(t.get("trade_date_time")) or _ts(t.get("created_at")) or datetime.now(UTC),
                    raw=t,
                )
            )
        return out

    def get_margins(self) -> NormalizedMargin:
        c = self._c()
        m = _retry(lambda: c.get_available_margin_details(timeout=10)) or {}
        eq = m.get("equity_margin_details", {}) or {}
        return NormalizedMargin(
            available_cash=float(m.get("clear_cash") or eq.get("cnc_balance_available") or 0),
            used_margin=float(m.get("net_margin_used") or 0),
            collateral=float(m.get("collateral_available") or 0),
            raw=m,
        )

    def get_quote(self, symbol: str, exchange: str = "NSE") -> dict:
        c = self._c()
        q = _retry(lambda: c.get_quote(exchange=exchange, segment=c.SEGMENT_CASH, trading_symbol=symbol, timeout=10)) or {}
        ohlc = q.get("ohlc", {}) or {}
        return {
            "symbol": symbol,
            "exchange": exchange,
            "last_price": q.get("last_price"),
            "day_change": q.get("day_change"),
            "day_change_pct": q.get("day_change_perc"),
            "open": ohlc.get("open"),
            "high": ohlc.get("high"),
            "low": ohlc.get("low"),
            "close": ohlc.get("close"),
            "volume": q.get("volume"),
            "week_52_high": q.get("week_52_high"),
            "week_52_low": q.get("week_52_low"),
            "market_cap": q.get("market_cap"),
            "depth": q.get("depth"),
            "last_trade_time": _ts(q.get("last_trade_time")),
            "source": "groww",
            "is_live": True,
        }

    def get_ltp(self, symbols: list[tuple[str, str]]) -> dict[str, float]:
        c = self._c()
        out: dict[str, float] = {}
        keys = [f"{ex}_{sym}" for ex, sym in symbols]
        for i in range(0, len(keys), 50):
            chunk = tuple(keys[i : i + 50])
            data = _retry(lambda: c.get_ltp(segment=c.SEGMENT_CASH, exchange_trading_symbols=chunk, timeout=10)) or {}
            for k, v in data.items():
                out[k.replace("_", ":", 1)] = float(v)
        return out

    def get_historical(self, symbol: str, exchange: str, start: datetime, end: datetime, interval: str = "1day") -> list[dict]:
        c = self._c()
        fmt = "%Y-%m-%d %H:%M:%S"
        groww_symbol = f"{exchange}-{symbol}"
        data = _retry(
            lambda: c.get_historical_candles(
                exchange=exchange, segment=c.SEGMENT_CASH, groww_symbol=groww_symbol,
                start_time=start.strftime(fmt), end_time=end.strftime(fmt), candle_interval=interval, timeout=15,
            )
        ) or {}
        rows = []
        for cdl in data.get("candles", []):
            if len(cdl) < 6:
                continue
            ts = cdl[0]
            when = _ts(ts * 1000) if isinstance(ts, (int, float)) else _ts(ts)
            rows.append({"time": when, "open": cdl[1], "high": cdl[2], "low": cdl[3], "close": cdl[4], "volume": cdl[5]})
        return rows

    # ---- write -----------------------------------------------------------
    def place_order(self, req: OrderRequest) -> NormalizedOrder:
        c = self._c()
        resp = _retry(
            lambda: c.place_order(
                validity=req.validity,
                exchange=req.exchange,
                order_type=req.order_type,
                product=req.product,
                quantity=int(req.quantity),
                segment=c.SEGMENT_CASH,
                trading_symbol=req.symbol,
                transaction_type=req.side,
                order_reference_id=req.reference_id,
                price=req.price or 0.0,
                trigger_price=req.trigger_price,
                timeout=10,
            ),
            attempts=1,  # never retry a placement blindly - duplicate risk
        ) or {}
        return NormalizedOrder(
            broker_order_id=str(resp.get("groww_order_id", "")),
            symbol=req.symbol,
            exchange=req.exchange,
            side=req.side,
            order_type=req.order_type,
            product=req.product,
            quantity=req.quantity,
            price=req.price,
            trigger_price=req.trigger_price,
            status=resp.get("order_status", "NEW"),
            filled_quantity=0,
            average_fill_price=None,
            created_at=datetime.now(UTC),
            reference_id=resp.get("order_reference_id", req.reference_id),
            remark=resp.get("remark"),
            raw=resp,
        )

    def modify_order(self, broker_order_id, quantity, order_type, price, trigger_price, segment="CASH") -> dict:
        c = self._c()
        return _retry(
            lambda: c.modify_order(quantity=quantity, order_type=order_type, segment=segment, groww_order_id=broker_order_id, price=price, trigger_price=trigger_price, timeout=10),
            attempts=1,
        ) or {}

    def cancel_order(self, broker_order_id, segment="CASH") -> dict:
        c = self._c()
        return _retry(lambda: c.cancel_order(segment=segment, groww_order_id=broker_order_id, timeout=10), attempts=1) or {}

    def order_status(self, broker_order_id: str, segment: str = "CASH") -> dict:
        c = self._c()
        return _retry(lambda: c.get_order_status(groww_order_id=broker_order_id, segment=segment, timeout=10)) or {}
