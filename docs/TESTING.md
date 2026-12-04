# Testing

## Backend (pytest)

```bash
cd backend
PYTHONIOENCODING=utf-8 python -m pytest -q
```

- `tests/test_analytics.py` – 17 pure unit tests on the calculation engine: XIRR (incl. known 21 % case, SIP series, degenerate inputs), CAGR, TWR, drawdown, volatility, Sharpe, beta, HHI/effective number, concentration warnings, health-score bounds and weights, fund overlap, scenario maths, FIFO lot book + tax estimate, charge estimation, CSV/XLSX import parsing, goal projections.
- `tests/test_api.py` – 19 API tests against a seeded SQLite DB: registration/login/CSRF/rate limit/logout, portfolio numbers, performance, allocation, health, scenarios, rebalance, goals CRUD, watchlist and alerts, AI ask (local engine), full paper order flow including bad token and live-mode refusal, report formats, CSV import with de-duplication, **tenant isolation**.
- `tests/test_brokers.py` – adapter registry, Groww normalisation and end-to-end `sync_connection` against a fake SDK client.

The suite creates `test_investos.db`, seeds the demo universe once per session (~15 s) and removes the file afterwards.

## Frontend

```bash
cd frontend
npm run typecheck   # tsc --noEmit
npm run lint        # eslint
npm test            # vitest (formatters and helpers)
```

## End-to-end & responsive (Playwright)

Requires the backend on :8000 (seeded) and the frontend on :3000 (`npm run build && npm start`).

```bash
cd frontend
npx playwright install chromium
npm run test:e2e
```

`e2e/responsive.spec.ts` logs in as the demo user and, for each of nine viewports (320, 375, 430, 768 iPad Mini, 1024, 1366, 1440, 1920, 2560), visits all 17 app pages asserting:

- no horizontal page overflow (`scrollWidth <= innerWidth + 1`),
- the page heading rendered,
- no console errors (expected pre-login 401 probes excluded),

and saves a screenshot per page/viewport under `test-results/shots/`. Three flow tests cover dark mode, the mobile drawer/bottom-nav navigation, and a complete paper order (preview → confirm → placed).

## Manual QA checklist

- [ ] Sign in, change theme, collapse sidebar, reload: preferences persist.
- [ ] Rotate a phone: no layout shift, bottom nav stays reachable, dialogs become bottom sheets.
- [ ] Import the CSV template (dry run, then import, then import again → duplicates skipped).
- [ ] Switch trading mode to live in Settings → refused while `ALLOW_LIVE_TRADING=false`.
- [ ] Ask the assistant "Are my mutual funds overlapping?" → answer cites fund pairs with percentages.
- [ ] Export each report as CSV/XLSX/PDF.
