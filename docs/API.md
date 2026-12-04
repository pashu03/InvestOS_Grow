# API reference

Base URL: `/api/v1`. Interactive OpenAPI docs: `/api/docs` (disabled in production). All responses are JSON unless a report format is requested.

## Conventions

- **Auth**: httpOnly cookies `investos_access` (15 min) and `investos_refresh` (30 d, rotated on every refresh). A readable `investos_csrf` cookie must be echoed in the `X-CSRF-Token` header on every non-GET request. `Authorization: Bearer <access>` is also accepted for non-browser clients.
- **Errors**: `{ "detail": "message" }`; validation errors add `errors: [{field, message}]`. 401 = not authenticated, 403 = forbidden/CSRF, 404 = not found or not yours, 409 = conflict/duplicate, 422 = validation, 429 = rate limited, 502 = broker unreachable.
- **Money** is in INR floats; **dates** ISO-8601; **percentages** are plain numbers (12.5 = 12.5 %).
- **Demo flag**: portfolio responses include `is_demo`; market responses include `source` / `is_live`.

## System
| Method | Path | Notes |
|---|---|---|
| GET | `/health` | DB connectivity, mode, env |
| GET | `/config` | public config: mode, trading permissions, Google OAuth enabled, AI providers |

## Auth
| Method | Path | Body / notes |
|---|---|---|
| POST | `/auth/register` | `{email, password, full_name}` → sets cookies, sends verification mail |
| POST | `/auth/login` | `{email, password, totp_code?}` → `{user, csrf_token, mfa_required}` |
| POST | `/auth/refresh` | rotates refresh token |
| POST | `/auth/logout` | revokes session, clears cookies |
| GET | `/auth/me` | current user |
| POST | `/auth/verify-email` | `{token}` |
| POST | `/auth/resend-verification` | |
| POST | `/auth/forgot-password` | `{email}` (always 202) |
| POST | `/auth/reset-password` | `{token, password}` revokes all sessions |
| POST | `/auth/change-password` | `{current_password, new_password}` |
| GET | `/auth/google/url?redirect_uri=` | Google consent URL |
| POST | `/auth/google` | `{code, redirect_uri}` |
| POST | `/auth/2fa/setup` → `/2fa/enable` → `/2fa/disable` | TOTP lifecycle |
| GET/DELETE | `/auth/sessions[/{id}]` | device sessions |

## Users
| PATCH | `/users/me` | `{full_name?, preferences?}` |
| PATCH | `/users/me/mode` | `{data_mode?, trading_mode?}` (server caps apply) |
| PATCH | `/users/me/ai` | `{ai_consent?, ai_provider?}` |
| GET | `/users/me/audit` | last 50 audit rows |
| DELETE | `/users/me` | delete account |

## Portfolio
| GET | `/portfolio/summary` | value, invested, day/unrealised/realised P&L, XIRR, CAGR, cash |
| GET | `/portfolio/holdings?asset_class=&sort=&order=` | rows with weight, P&L, day change |
| GET | `/portfolio/holdings/{id}` | holding + instrument + its transactions + 1y history |
| GET | `/portfolio/performance?range=1D..ALL|CUSTOM&start=&end=` | daily series, rebased benchmarks, period P&L, comparison, capture, risk stats |
| GET | `/portfolio/allocation` | by asset class / sector / cap, concentration, diversification |
| GET | `/portfolio/movers?n=` | top/bottom by return and day change |
| GET | `/portfolio/upcoming?days=` | SIPs and corporate actions |
| GET | `/portfolio/dividends` | totals, by month, by symbol |
| GET | `/portfolio/tax` | realised estimate + "if sold today" preview |
| GET | `/portfolio/overlap` | fund pair overlap, look-through, double exposure |
| GET | `/portfolio/mutual-funds` | schemes with NAV/expense/AUM + SIPs |

## Transactions & imports
| GET | `/transactions?page=&page_size=&txn_type=&symbol=&start=&end=` | paginated ledger |
| POST | `/transactions` | manual entry (dedupe-protected) |
| DELETE | `/transactions/{id}` | not for broker-synced rows |
| POST | `/transactions/import/csv` | multipart `file`, `instrument_type`, `dry_run` |
| POST | `/transactions/import/cas` | multipart `file`, `password?`, `dry_run` |
| POST/PATCH | `/transactions/sips[/{id}]` | SIP schedule |

## Market
| GET | `/market/indices` | NIFTY 50, SENSEX, BANKNIFTY, … |
| GET | `/market/search?q=` | symbol / name / ISIN |
| GET | `/market/instruments/{symbol}` | quote, fundamentals, scheme, corporate actions |
| GET | `/market/instruments/{symbol}/history?range=` | OHLCV + SMA/EMA/RSI/MACD/Bollinger |
| GET | `/market/screener?sector=&market_cap=&min_pe=&max_pe=&min_roe=&max_de=&min_div_yield=&sort=` | |
| GET | `/market/sectors/heatmap` | |
| GET | `/market/calendar?days=` | corporate actions + indicative earnings |
| GET | `/market/mf/search?q=` | AMFI scheme search via mfapi.in |

## Watchlist & alerts
`GET/POST/DELETE /watchlist[/{id}]`, `POST/DELETE /watchlist/{id}/items[/{itemId}]`, `GET/POST/DELETE /watchlist/alerts[/{id}]`.

## AI
| GET | `/ai/status` | active provider, consent, suggested questions |
| POST | `/ai/ask` | `{question, conversation_id?}` → `{conversation_id, message, context_snapshot}` (30/min) |
| GET | `/ai/brief` | daily insight list with kind labels |
| GET/DELETE | `/ai/conversations[/{id}]` | history |

## Risk
| GET | `/risk/health?range=` | score, grade, factors, improvements, history |
| GET | `/risk/metrics?range=` | volatility, drawdown, Sharpe, Sortino, beta, VaR, concentration |
| GET | `/risk/scenarios` · `/risk/scenarios/{key}` · POST `/risk/scenarios/custom` | stress tests |
| PUT | `/risk/health/weights` | `{weights, target_equity_pct?}` |

## Rebalance
`GET /rebalance/models`, `POST /rebalance/proposals {target|model, drift_threshold, extra_cash}`, `GET/DELETE /rebalance/proposals[/{id}]`.

## Orders
| GET | `/orders/mode` | effective mode and paper cash |
| POST | `/orders/preview` | `{instrument_id, side, quantity, order_type, price?, trigger_price?, product}` → checks, charges, `preview_token` |
| POST | `/orders` | preview body + `{preview_token, confirm: true, idempotency_key?}` |
| GET | `/orders?mode=&status=&page=` | also fills resting paper orders |
| GET | `/orders/{id}` · POST `/orders/{id}/cancel` · PATCH `/orders/{id}` | |
| GET | `/orders/charges/estimate?side=&quantity=&price=` | |
| POST | `/orders/paper/reset?cash=` | |

## Goals
`GET /goals` (with projections), `POST /goals`, `PATCH/DELETE /goals/{id}`.

## News
`GET /news?only_portfolio=&sentiment=&limit=` → items + portfolio sentiment.

## Reports
`GET /reports/types`; `GET /reports/{type}?format=json|csv|xlsx|pdf&range=&start=&end=` where type ∈ performance, holdings, allocation, risk, transactions, dividends, capital_gains, benchmark.

## Brokers
| GET | `/brokers/available` | registry with capability matrix |
| GET | `/brokers/connections` | masked credentials, status, sync stats |
| POST | `/brokers/connections` | `{broker, auth_method: totp|api_secret, api_key, api_secret?, totp_secret?}` verifies then stores encrypted |
| POST | `/brokers/connections/{id}/sync` · `/reconnect` | |
| DELETE | `/brokers/connections/{id}?purge_data=` | destroys credentials |

## Notifications
`GET /notifications?unread_only=&category=`, `POST /notifications/{id}/read`, `POST /notifications/read-all`, `DELETE /notifications/{id}`, `GET/PUT /notifications/preferences`, `POST /notifications/run-rules`.

## WebSockets
- `GET /ws/market` – send `{"type":"subscribe","symbols":[...]}`; receive `{"type":"ticks","ticks":[{symbol, ltp, change, change_pct, source, is_live}]}` every 2 s (max 60 symbols).
- `GET /ws/notify` – receives `{"type":"notifications","unread":n,"new":[...]}` every 15 s.

Both authenticate with the access cookie (or `?token=`).
