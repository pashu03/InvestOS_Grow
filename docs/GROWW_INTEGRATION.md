# Groww integration

Verified on 2026-12-03 against the official Python SDK `growwapi==1.5.0` (installed and inspected) and the public docs at https://groww.in/trade-api/docs/python-sdk. Re-verify before relying on anything marked *(docs)*.

## What the Trade API provides

| Capability | SDK method | InvestOS use |
|---|---|---|
| Auth (API key + secret, **daily approval** on Groww's API-keys page) | `GrowwAPI.get_access_token(api_key, secret=)` | `auth_method=api_secret` |
| Auth (TOTP, no daily approval) | `GrowwAPI.get_access_token(api_key, totp=)` with `pyotp` | `auth_method=totp` (recommended) |
| Equity demat holdings | `get_holdings_for_user()` → `holdings[{isin, trading_symbol, quantity, average_price, …}]` | authoritative holdings |
| Positions (CASH/FNO) | `get_positions_for_user(segment)` | shown via sync stats; F&O not modelled yet |
| Orders | `get_order_list(segment, page, page_size)`, `get_order_detail`, `get_order_status` | ledger reconstruction |
| Trades per order | `get_trade_list_for_order(groww_order_id, segment, page, page_size)` | de-duplicated transactions |
| Margins | `get_available_margin_details()` → `clear_cash`, `equity_margin_details…` | available cash |
| Quotes | `get_quote(exchange, segment, trading_symbol)` | live quote with depth, 52w, OHLC |
| LTP / OHLC batch | `get_ltp(segment, ("NSE_RELIANCE", …))` up to 50 | holdings refresh |
| Historical candles | `get_historical_candles(exchange, segment, groww_symbol, start, end, candle_interval)` | price bars (`1day`, 180-day windows) |
| Place / modify / cancel | `place_order(...)`, `modify_order(...)`, `cancel_order(...)` | live mode only, behind gating |
| Streaming | `GrowwFeed` (NATS-based) | roadmap; InvestOS currently polls LTP every 2 s over its own WebSocket |

**Not available**: mutual fund holdings or MF transactions. InvestOS imports those from CAMS/KFintech CAS PDFs, CSV or Excel exports, and refreshes NAVs from mfapi.in (AMFI data).

## Rate limits *(docs)*

| Group | per second | per minute |
|---|---|---|
| Orders (create/modify/cancel) | 10 | 250 |
| Live data (quote/LTP/OHLC) | 10 | 300 |
| Non-trading (orders list, trades, positions, holdings, margin) | 20 | 500 |
| Token endpoint | 5 / 30 and **150 per 24 h** |

InvestOS batches LTP calls (50 symbols), caches quotes for 15 s, syncs every 15 minutes in market hours, and refreshes tokens hourly only when within 2 h of expiry.

## Enum values used

Exchange `NSE|BSE`, segment `CASH|FNO`, product `CNC|MIS|NRML`, order type `LIMIT|MARKET|SL|SL_M`, transaction `BUY|SELL`, validity `DAY`. Order statuses: `NEW, ACKED, TRIGGER_PENDING, APPROVED, REJECTED, FAILED, EXECUTED, DELIVERY_AWAITED, CANCELLED, CANCELLATION_REQUESTED, MODIFICATION_REQUESTED, COMPLETED`.

## Connection lifecycle in InvestOS

1. User enters API key + (TOTP secret | secret) in **Broker Integrations**. The server calls `get_access_token`, then `get_user_profile` (fallback: margins) to verify.
2. Credentials are encrypted (Fernet) and stored on `broker_connections`; only a masked key is returned.
3. `sync_connection` (manual or scheduled): holdings → upsert `holdings(source=broker)`; executed orders → trades → `transactions` with hash `sha256(user|groww-trade|trade_id)`; margins → `sync_stats.available_cash`; prices → LTP; snapshot for today.
4. Token refresh: `refresh_broker_tokens` task re-authenticates 2 h before expiry. API-secret keys that need daily approval surface as `status=expired` with a notification.
5. Disconnect deletes the row; optional purge of synced holdings.

## Error handling

SDK exceptions are mapped: `GrowwAPIAuthenticationException/AuthorisationException → BrokerAuthError` (status expired, reconnect prompt), `GrowwAPIRateLimitException/TimeoutException → retry with exponential backoff, then BrokerRateLimited/BrokerUnavailable`, `GrowwAPIBadRequestException → BrokerError` (surfaced verbatim). Order placement is attempted once only.

## Tests

`backend/tests/test_brokers.py` exercises the adapter normalisation and the full `sync_connection` path against a fake `GrowwAPI` (holdings, orders, trades, margins, quotes, LTP), including duplicate suppression on a second run. Real-account testing requires a Groww Trade API subscription.
