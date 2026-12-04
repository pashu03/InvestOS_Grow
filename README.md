# InvestOS

AI-powered portfolio intelligence and investment management for Indian retail investors. Connects to Groww through its official Trade API, reconstructs your ledger, runs a deterministic analytics engine (XIRR, TWR, risk, health score, fund overlap, scenarios, tax estimates), and layers an explainable AI assistant on top that only ever cites your own numbers.

| | |
|---|---|
| Frontend | Next.js 15 · React 19 · TypeScript · Tailwind v4 · Radix · Recharts · Lightweight Charts |
| Backend | FastAPI · SQLAlchemy 2 · Alembic · Celery · Redis · pandas/NumPy |
| Broker | Official `growwapi` SDK (v1.5) · CSV/Excel/CAS importers |
| AI | Claude (Anthropic SDK) · OpenAI · Gemini · deterministic local engine |
| Infra | Docker Compose · PostgreSQL 16 · nginx TLS template · nightly backups |

> **Not investment advice.** InvestOS computes and explains; it never decides for you. Live trading is off by default and every real order needs an explicit per-order confirmation.

---

## Quick start (Docker, 5 minutes)

```bash
cp .env.example .env
# generate secrets
python -c "import secrets; print(secrets.token_urlsafe(48))"                       # -> SECRET_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # -> ENCRYPTION_KEY
docker compose up --build
```

Open http://localhost:3000 and sign in with the demo account (Docker uses ports 3000/8000; the local `npm run dev` below uses 3008/8008 so it never clashes with other projects):

```
demo@investos.app / Demo@12345
```

The API is at http://localhost:8000, interactive docs at http://localhost:8000/api/docs.

## Quick start (local, no Docker)

Backend (Python 3.12+):

```bash
cd backend
python -m venv .venv && . .venv/Scripts/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env                               # or create a minimal one:
#   APP_MODE=demo
#   DATABASE_URL=sqlite:///./investos.db
#   CELERY_TASK_ALWAYS_EAGER=true
alembic upgrade head
python -m app.demo.seed
uvicorn app.main:app --reload --port 8008
```

Frontend (Node 20+):

```bash
cd frontend
npm install
echo "NEXT_PUBLIC_API_URL=http://localhost:8008" > .env.local
npm run dev
```

SQLite is supported for local runs and tests; PostgreSQL is the production target.

---

## What you get

**16 modules**: Overview · My Portfolio · Market Explorer · Stocks · Mutual Funds & SIPs · Watchlist · AI Assistant · Risk Analysis · Portfolio Rebalancing · Orders & Transactions · Financial Goals · News & Insights · Reports & Analytics · Broker Integrations · Notifications · Settings.

**Analytics engine** (`backend/app/services/analytics`, pure functions, unit-tested): absolute return, CAGR, XIRR (Newton + bisection), time-weighted return, annualised volatility, max drawdown, Sharpe, Sortino, beta, historical VaR, HHI concentration, diversification score, mutual-fund overlap matrix and look-through exposure, explainable 0–100 health score with configurable weights, beta/sector/rate scenario stress tests, FIFO lot book with STCG/LTCG estimates, Indian brokerage/STT/GST charge estimates, goal projections.

**Broker layer** (`backend/app/services/brokers`): adapter interface + registry. Groww is implemented against the official SDK (TOTP or API-key+secret auth, holdings, positions, orders, trades, margins, quotes, LTP, historical candles, order placement). Zerodha/Upstox/Angel One register as placeholders so the UI lists their capability matrix. Mutual funds come from CAS PDF / CSV / Excel imports because the Groww Trade API does not expose MF holdings.

**Operating modes** (server-enforced): one line in `.env` switches everything, `INVESTOS_MODE=demo|connected|live` (simulated data + paper · real data + paper · real data + real orders). Users can still opt down to read-only. Leave it empty to control `APP_MODE` and `ALLOW_*_TRADING` individually. Demo and real data are stored with an `is_demo` flag and never mixed; every market number carries a source badge (Demo / Live / Delayed / EOD NAV).

**AI assistant**: receives a structured JSON context produced by the analytics engine (never raw prices to compute), labels each statement as fact / estimate / interpretation, cites sources, and cannot reach the order code path. External providers are used only after the user grants consent in Settings; otherwise a deterministic rule engine answers locally.

**Security**: bcrypt passwords, httpOnly JWT access + rotating refresh cookies, CSRF double-submit, optional TOTP 2FA, Google OAuth, email verification and reset, per-IP and per-route rate limits, Fernet-encrypted broker credentials, strict tenant isolation on every query, audit log, log redaction of secrets and money fields, security headers, nightly Postgres backups. See [docs/SECURITY.md](docs/SECURITY.md).

**Responsive**: mobile-first layouts from 320 px phones through iPad Mini, laptops, 1440 px desktops and 2560 px displays; collapsible sidebar on laptop+, bottom navigation on phones/tablets, card lists replacing tables on small screens, fluid typography, touch targets ≥ 44 px, no horizontal page overflow (verified by the Playwright suite).

---

## Repository layout

```
backend/
  app/
    api/v1/endpoints/   REST endpoints (auth, users, portfolio, transactions, market, watchlist, ai, risk, rebalance, orders, goals, news, reports, brokers, notifications)
    core/               settings, db session, crypto, security, logging, rate limiting, cache, email
    models/             SQLAlchemy models (24 tables)
    services/
      analytics/        deterministic calculation engine
      brokers/          adapter interface, Groww adapter, placeholders, importers (CSV/Excel/CAS)
      ai/               context builder, local engine, Claude/OpenAI/Gemini providers
      market/           market-data service (demo synthetic / Groww / mfapi.in NAVs)
      portfolio.py      aggregation: holdings, summary, performance, allocation, health, snapshots
      orders.py         preview → confirm → place; paper fills; live gating
      sync.py           broker synchronisation with de-duplication
      notifications.py  alert rules and summaries
      reports.py        CSV / XLSX / PDF generation
    workers/            Celery app + beat schedule + tasks
    ws/                 WebSocket price ticks and notification push
    demo/               demo universe and seeder
  alembic/              migrations
  tests/                pytest suite (analytics, API, brokers)
frontend/
  src/app/(auth)        login, register, verify, forgot/reset, Google callback
  src/app/(app)         the 16 modules + stock detail
  src/components/       ui primitives, layout shell, charts, finance widgets, order dialog
  src/lib/              API client, typed query hooks, formatters, WebSocket ticker
  e2e/                  Playwright responsive + flow tests
docs/                   architecture, API, security, deployment, Groww integration, database
infra/                  nginx TLS template, Postgres init + backup script
docker-compose.yml      postgres, redis, backend, worker, beat, frontend, backup
```

## Scripts

From the repository root (requires `npm install` once at the root, plus the backend venv activated or on `PATH`):

| Command | What |
|---|---|
| `npm run install:all` | install frontend packages and backend requirements |
| `npm run setup:backend` | apply migrations and seed demo data if empty |
| `npm run dev` | start API (reload, :8008) and web (:3008) together |
| `npm run build` / `npm start` | production build and start both |
| `npm test` | backend pytest + frontend typecheck/unit tests |
| `npm run test:e2e` | Playwright responsive suite (both servers must be running) |
| `npm run docker:up` | the full Docker stack |

Per package:

| Where | Command | What |
|---|---|---|
| backend | `pytest -q` | 39 tests: analytics, API, broker adapter |
| backend | `alembic revision --autogenerate -m "..."` / `alembic upgrade head` | migrations |
| backend | `python -m app.demo.seed [--if-empty]` | (re)seed demo data |
| backend | `celery -A app.workers.celery_app:celery_app worker` / `beat` | background jobs |
| frontend | `npm run dev` / `npm run build` / `npm start` | Next.js |
| frontend | `npm run typecheck` / `npm run lint` / `npm test` | TS, ESLint, Vitest |
| frontend | `npm run test:e2e` | Playwright (needs both servers running) |

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) – system design, data flow, modes, calculation engine
- [docs/API.md](docs/API.md) – endpoint reference (full OpenAPI at `/api/docs`)
- [docs/DATABASE.md](docs/DATABASE.md) – schema and migrations
- [docs/GROWW_INTEGRATION.md](docs/GROWW_INTEGRATION.md) – verified API capabilities, auth flows, limits
- [docs/SECURITY.md](docs/SECURITY.md) – threat model and controls
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) – VPS/cloud deployment, TLS, backups, scaling
- [docs/TESTING.md](docs/TESTING.md) – test strategy and how to run everything

## Roadmap after v1

Zerodha / Upstox / Angel One adapters · Groww WebSocket feed relay (SDK `GrowwFeed`) · F&O positions · real news ingestion (RSS + provider sentiment) · push notifications · multi-currency.

## Compliance note

Before commercial deployment review SEBI investment-adviser / research-analyst regulations, the DPDP Act 2023 for personal data, Groww's API terms, and exchange market-data licensing. InvestOS is built as a personal tool first: it shows data, explains it, and leaves every decision and every order to the user.
