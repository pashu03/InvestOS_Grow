# Architecture

## 1. Overview

```
┌────────────────────────── Browser ──────────────────────────┐
│ Next.js 15 (App Router, React 19)                           │
│  • cookie-auth fetch client + TanStack Query cache          │
│  • WebSocket ticker (/ws/market) + notification push        │
└───────────────┬─────────────────────────────┬───────────────┘
                │ HTTPS /api/v1               │ WSS /ws
┌───────────────▼─────────────────────────────▼───────────────┐
│ FastAPI                                                     │
│  middleware: rate-limit → CSRF → security headers           │
│  endpoints → services → analytics (pure) / brokers / ai     │
└──────┬───────────────┬──────────────────┬───────────────────┘
       │ SQLAlchemy    │ Redis cache      │ Celery tasks
┌──────▼──────┐  ┌─────▼─────┐      ┌─────▼──────────────────┐
│ PostgreSQL  │  │  Redis    │      │ worker + beat           │
│ (24 tables) │  │ cache/rl  │      │ sync, snapshots, alerts │
└─────────────┘  └───────────┘      └─────┬──────────────────┘
                                          │ official SDK / HTTPS
                                   ┌──────▼──────┐  ┌──────────┐  ┌──────────────┐
                                   │ Groww API   │  │ mfapi.in │  │ Claude/OpenAI│
                                   └─────────────┘  └──────────┘  │ /Gemini      │
                                                                  └──────────────┘
```

Principles:

1. **Numbers come from code, words come from the model.** Every figure shown or spoken is produced by `services/analytics` (pure, tested). The AI receives those results as JSON context and narrates them.
2. **Modes are server-enforced.** `APP_MODE` (demo/connected) and `ALLOW_*_TRADING` cap what any user can do, regardless of UI state.
3. **Demo and real data never mix.** Holdings, transactions, snapshots and health history carry `is_demo`; every market quote carries `source` and `is_live`.
4. **Tenant isolation is query-level.** Every repository query filters by `user_id`; cross-tenant access returns 404, never 403, to avoid leaking existence.
5. **Idempotent synchronisation.** Trades and imports are de-duplicated with a content hash; orders carry an idempotency key and a signed preview token.

## 2. Backend

### 2.1 Layers

| Layer | Location | Responsibility |
|---|---|---|
| Endpoints | `app/api/v1/endpoints` | Validation (Pydantic), auth dependency, audit, shaping responses |
| Services | `app/services` | Business logic; the only place that touches models |
| Analytics | `app/services/analytics` | Pure functions on numbers; no DB, no I/O |
| Brokers | `app/services/brokers` | `BrokerAdapter` ABC, registry, Groww implementation, importers |
| Market | `app/services/market` | Quotes/history/NAVs with caching and provider fallback |
| AI | `app/services/ai` | Context builder, provider abstraction, local engine |
| Workers | `app/workers` | Celery app, beat schedule, tasks |
| WS | `app/ws` | Price tick and notification sockets |

### 2.2 Request lifecycle

1. `security_middleware`: per-IP sliding-window rate limit (Redis or in-process), CSRF double-submit check for cookie-authenticated mutating requests, security headers.
2. `get_current_user`: reads the httpOnly access JWT, validates the session row (revocation + expiry), attaches `user_id` / `session_id` to request state.
3. `get_market`: builds a `MarketDataService` with the user's broker adapter only when the user is in connected mode.
4. Endpoint → service → analytics → response. Mutations write an `AuditLog` row in the same transaction.

### 2.3 Portfolio pipeline

```
Transactions (ledger)  ──rebuild_holdings_from_transactions──►  Holdings (qty, avg cost)
        │                                                             │
        │ rebuild_snapshots (daily value from PriceBars)               │ refresh_holding_prices (LTP)
        ▼                                                             ▼
PortfolioSnapshot[]  ──performance_series──►  returns/benchmarks/risk   portfolio_summary (value, P&L, XIRR, CAGR)
        │                                                             │
        └──────────────► health_report ◄── allocation_report, mf_overlap_report, goal_alignment, quality_score
```

Broker-synced equity holdings are authoritative (`source="broker"`); import/manual/paper holdings are rebuilt from the ledger with FIFO lots. Snapshots are rebuilt from the ledger and stored price bars whenever the ledger changes and are appended daily by the `daily_close` task.

### 2.4 Order safety model

```
preview_order ──► risk checks (funds, holdings, order value, concentration, price sanity, duplicate)
      │           charges estimate, signed preview_token (HMAC of the exact order params + day)
      ▼
place_order   ──► token must match, blocking checks must pass, confirm=True, idempotency key
      ├─ paper ──► simulated fill → paper Transaction → holdings rebuilt
      └─ live  ──► ALLOW_LIVE_TRADING && user.trading_mode=="live" → adapter.place_order (no blind retries)
```

The AI service has no import path into `services/orders`.

### 2.5 Background schedule (IST)

| Task | When |
|---|---|
| `sync_all_brokers` | every 15 min, 09:00–15:59 Mon–Fri |
| `daily_close` (snapshot + health history) | 16:00 Mon–Fri |
| `evaluate_alerts` | every 30 min, 09:00–16:59 Mon–Fri |
| `send_daily_summaries` | 18:00 Mon–Fri |
| `send_weekly_summaries` | Sunday 09:00 |
| `refresh_broker_tokens` | hourly at :05 |
| `refresh_mf_navs` | 22:30 daily |
| `process_paper_orders` | every 5 min in market hours |

`CELERY_TASK_ALWAYS_EAGER=true` runs tasks inline for development without a broker.

## 3. Frontend

- **App Router** with two route groups: `(auth)` public pages and `(app)` protected modules wrapped by `AppShell`.
- **Auth**: `middleware.ts` redirects based on cookie presence (cheap, edge); `AppShell` verifies with `/auth/me` and bootstraps public config. Post-login navigation is a full page load to clear prefetch caches.
- **Data**: `lib/queries.ts` exposes typed TanStack Query hooks per endpoint with sensible `staleTime` and polling for live surfaces (summary 30 s, indices 20 s, orders 15 s). Mutations invalidate by key prefix.
- **Live prices**: `useTicker(symbols)` opens one WebSocket per page, subscribes to visible symbols, pauses when the tab is hidden and reconnects with backoff.
- **Design system**: CSS custom properties for light/dark on `:root`/`.dark`, Tailwind v4 `@theme inline` tokens, validated categorical chart palette, fixed gain/loss/warning status colours. Primitives are Radix-based and hand-written (no generator lock-in).
- **Responsiveness**: breakpoints xs 416 / sm 640 / md 768 / lg 1024 / xl 1280 / 2xl 1440 / 3xl 1920 / 4xl 2560. Below `lg` the sidebar becomes a drawer and a bottom nav appears; tables switch to card lists below `md`; dialogs become bottom sheets below `sm`; typography scales at 2xl/3xl/4xl.
- **Performance**: route-level code splitting (first-load JS 103 kB shared), `optimizePackageImports` for icon/chart libs, no animations on `prefers-reduced-motion`, charts disable animation, standalone output for Docker.

## 4. Market data strategy

| Mode | Equity/ETF quotes | History | MF NAV | Indices |
|---|---|---|---|---|
| demo | synthetic bars + deterministic intraday wobble | synthetic (3y, GBM with crash regime) | synthetic | synthetic |
| connected | Groww `get_quote` / `get_ltp` (cached `MARKET_DATA_CACHE_SECONDS`) | Groww `get_historical_candles` persisted to `price_bars` | mfapi.in daily | Groww index quotes |

Every quote carries `source`, `is_live`, `as_of`; the UI renders a `SourceBadge`.

## 5. Extending

- **New broker**: implement `BrokerAdapter` in `services/brokers/<name>.py`, decorate with `@register`, declare `capabilities`. Sync, orders, and the UI matrix pick it up automatically.
- **New analytics metric**: add a pure function + test in `services/analytics`, surface via `services/portfolio.py`, add to `ai/context.py` if the assistant should know it.
- **New AI provider**: implement `AIProvider.complete()` in `services/ai/providers`, add to `PROVIDERS` map and the settings enum.
- **New report**: add a branch to `services/reports.build_report_data`; CSV/XLSX/PDF come for free.
