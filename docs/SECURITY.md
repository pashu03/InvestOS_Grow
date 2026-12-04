# Security

## Threat model

Assets: broker credentials, portfolio and transaction data, AI conversations, account credentials. Adversaries: external attackers (web), other tenants, compromised AI provider, lost device, compromised DB backup.

## Controls

### Authentication & sessions
- Passwords hashed with bcrypt; strength policy (≥10 chars, three character classes) enforced server-side.
- Access token: HS256 JWT, 15 min, httpOnly/SameSite=Lax cookie. Refresh token: 30 d, stored hashed in `user_sessions`, rotated on every refresh, revocable per device.
- `Secure` cookies and HSTS are switched on by `COOKIE_SECURE=true` (production).
- Optional TOTP 2FA (`pyotp`), secret stored Fernet-encrypted; login returns `mfa_required` and never a session until the code is verified.
- Google OAuth authorization-code flow handled server-side; only verified Google emails are accepted.
- Email verification and password reset use random 256-bit tokens stored hashed, single-use, time-limited (48 h / 2 h). Password reset revokes all sessions.
- Login/registration/reset endpoints are rate-limited per IP (`AUTH_RATE_LIMIT_PER_MINUTE`); failed logins are audited; forgot-password always returns 202 to prevent enumeration.

### CSRF, CORS, headers
- Double-submit CSRF: readable `investos_csrf` cookie must match `X-CSRF-Token` on every state-changing request that carries the auth cookie.
- CORS restricted to `CORS_ORIGINS` with credentials.
- `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, HSTS (prod) from the API and from Next.js.

### Injection
- SQLAlchemy ORM with bound parameters everywhere; no string-built SQL.
- Pydantic validation on every body/query; regex-constrained enums for sides, order types, conditions.
- React escapes output; no `dangerouslySetInnerHTML`.
- Upload limits (15 MB), extension checks, PDF parsed with `pypdf`; CAS passwords are used in memory only.

### Tenant isolation
- Every data query filters on `user_id`; object lookups verify ownership and return 404 otherwise.
- `tests/test_api.py::test_tenant_isolation` proves a second user cannot read or delete the first user's holding or goal.
- Admin role exists but has no data endpoints yet; `require_admin` is available for future use.

### Secrets at rest
- Broker API keys, secrets, TOTP seeds and access tokens are encrypted with Fernet (AES-128-CBC + HMAC) under `ENCRYPTION_KEY` before insert. Only a masked key suffix is ever returned.
- Rotation: wrap old + new key in `MultiFernet`, re-encrypt `broker_connections.credentials_enc/access_token_enc` and `users.totp_secret_enc`, then drop the old key.
- Disconnecting a broker deletes the row (credentials destroyed immediately).

### Secrets in transit / to third parties
- Nothing broker-related reaches the browser; the frontend only ever sees masked keys and sync status.
- AI providers receive a structured context of holdings and metrics only after `user.ai_consent=true`, never credentials. The default is off and the local engine answers.

### Logging & audit
- `structlog` processor redacts any key matching password/secret/token/amount/price/value/balance/email before rendering.
- `audit_logs` records auth events, mode changes, broker connect/sync/disconnect, order preview rejections, placements, cancellations, imports, report generation, AI usage, with IP and user agent.

### Trading safety
- `ALLOW_LIVE_TRADING=false` by default; the server refuses `trading_mode=live` when disabled.
- Every order: server-side preview with risk checks → HMAC preview token bound to the exact parameters and the day → explicit `confirm=true` → idempotency key. Live placements are never auto-retried.
- Per-order and concentration limits (`MAX_ORDER_VALUE`, `MAX_PORTFOLIO_PCT`), duplicate-order detection, price sanity (±20 % of LTP).
- The AI service has no code path to order placement.

### Availability
- Per-IP API rate limit (`RATE_LIMIT_PER_MINUTE`), AI endpoint limited per user.
- WebSocket subscriptions capped (60 symbols) and 2 s tick interval.
- Nightly `pg_dump` with 14-day retention (`infra/postgres/backup.sh`); restore procedure in DEPLOYMENT.md.

## Production checklist
- [ ] `APP_ENV=production`, strong `SECRET_KEY` and `ENCRYPTION_KEY` (startup refuses defaults)
- [ ] `COOKIE_SECURE=true`, `COOKIE_DOMAIN` set, `CORS_ORIGINS` = your origin only
- [ ] TLS terminated at nginx (template in `infra/nginx`)
- [ ] Postgres not exposed publicly; Redis password-protected or network-isolated
- [ ] `ALLOW_LIVE_TRADING` left `false` until you have explicitly reviewed broker terms
- [ ] Backups verified by an actual restore
- [ ] Rotate Groww keys from the Groww dashboard if a device is lost; disconnect in InvestOS

## Reporting
Open an issue marked *security* or email the maintainer privately; do not post exploit details publicly.
