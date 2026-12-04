# Database

PostgreSQL 16 (SQLite supported for local dev/tests). Managed by Alembic (`backend/alembic`). UUID string primary keys (36 chars) keep the schema portable.

## Tables

| Table | Purpose | Key columns / constraints |
|---|---|---|
| `users` | accounts | `email` unique, `role`, `data_mode`, `trading_mode`, `ai_consent`, `totp_secret_enc`, `preferences` JSON |
| `user_sessions` | refresh-token sessions | `refresh_token_hash`, `expires_at`, `revoked` |
| `email_tokens` | verify / reset | `token_hash`, `purpose`, `expires_at`, `used` |
| `audit_logs` | security + action audit | `(user_id, created_at)` index |
| `broker_connections` | one per user+broker | unique `(user_id, broker)`; encrypted credential blobs; `status`, `sync_stats`, `capabilities` |
| `instruments` | stocks, ETFs, MF schemes, indices | unique `(exchange, symbol)`; `isin`, `asset_class`, `sector`, `meta` (fundamentals, beta) |
| `price_bars` | daily OHLCV / NAV | unique `(instrument_id, bar_date)`, `source` |
| `mf_schemes` | scheme metadata | `scheme_code` (AMFI), NAV, expense ratio, AUM |
| `mf_constituents` | fund holdings for overlap | unique `(scheme_id, constituent_isin)` |
| `corporate_actions` | dividends/splits/bonus | `ex_date` index |
| `news_articles` | headlines + sentiment | `tickers`, `sectors` JSON |
| `holdings` | current positions | unique `(user_id, instrument_id, is_demo)`; `source` broker/import/manual/demo/paper |
| `transactions` | ledger | unique `(user_id, dedupe_hash)`; `(user_id, trade_date)` index |
| `portfolio_snapshots` | daily value series | unique `(user_id, snapshot_date, is_demo)`; benchmark closes |
| `sips` | SIP schedules | `next_date`, `status` |
| `health_score_history` | daily health score | unique `(user_id, score_date, is_demo)` |
| `watchlists`, `watchlist_items` | | unique `(watchlist_id, instrument_id)` |
| `price_alerts` | | `condition`, `threshold`, `status` |
| `orders` | paper + live orders | unique `(user_id, idempotency_key)`; `(user_id, mode, created_at)` index; `preview` JSON |
| `rebalance_proposals` | saved proposals | `trades` JSON |
| `goals` | financial goals | |
| `notifications` | inbox | `(user_id, created_at)` index |
| `ai_conversations`, `ai_messages` | assistant history | `data` JSON (intent, sources, kinds) |

All user-owned tables cascade on user delete (account deletion removes everything).

## Demo vs real data

Rows in `holdings`, `transactions`, `portfolio_snapshots`, `sips`, `health_score_history` carry `is_demo`. A user in demo mode reads only `is_demo=true` rows; connected mode reads only `is_demo=false`. Instruments and price bars are shared, but demo bars have `source='demo'` and demo fundamentals carry `meta.is_demo=true`.

## Migrations

```bash
cd backend
alembic revision --autogenerate -m "add foo"   # review the generated file
alembic upgrade head
alembic downgrade -1
```

`alembic/env.py` reads `DATABASE_URL` from settings and enables batch mode automatically for SQLite.

## Sizing

Three years of daily bars for ~30 instruments ≈ 22k rows; snapshots ≈ 780 rows per user per 3 years. A single small Postgres instance handles thousands of users; price bars are shared, not per-user.
