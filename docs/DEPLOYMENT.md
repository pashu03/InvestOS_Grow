# Deployment

## 1. Single VPS with Docker Compose (recommended first deployment)

```bash
# Ubuntu 22.04+, 2 vCPU / 4 GB is comfortable for a few users
sudo apt install -y docker.io docker-compose-plugin
git clone <your-repo> investos && cd investos
cp .env.example .env && nano .env
```

Set at minimum:

```
APP_ENV=production
APP_MODE=connected            # or demo
APP_URL=https://invest.example.com
API_URL=https://invest.example.com
SECRET_KEY=<64 random chars>
ENCRYPTION_KEY=<Fernet key>
COOKIE_SECURE=true
COOKIE_DOMAIN=invest.example.com
CORS_ORIGINS=https://invest.example.com
EMAIL_BACKEND=smtp  SMTP_HOST=... SMTP_USER=... SMTP_PASSWORD=...
ANTHROPIC_API_KEY=... (optional)
NEXT_PUBLIC_API_URL=https://invest.example.com
NEXT_PUBLIC_WS_URL=wss://invest.example.com
```

Then:

```bash
docker compose up -d --build
docker compose logs -f backend   # wait for "Application startup complete"
```

The backend container runs `alembic upgrade head` and seeds demo data only if the DB is empty.

### TLS with nginx
Put `infra/nginx/nginx.conf` behind certbot (`certbot certonly --standalone -d invest.example.com`) and add an nginx service to compose, or run nginx on the host and proxy to `127.0.0.1:3000` / `:8000`. The template already forwards `/api/`, `/ws/` and `/`, sets HSTS and upgrade headers for WebSockets.

### Backups
The `backup` service writes `investos-YYYYMMDD-HHMM.sql.gz` to the `backups` volume daily and prunes after 14 days. Copy them off-box (rclone/S3). Restore:

```bash
docker compose exec -T postgres psql -U investos -c "DROP DATABASE investos;" -c "CREATE DATABASE investos;"
gunzip -c backups/investos-20261204-0300.sql.gz | docker compose exec -T postgres psql -U investos investos
```

Test a restore before you need one.

## 2. Managed cloud (scaling path)

| Component | Option |
|---|---|
| Postgres | RDS / Cloud SQL / Neon (set `DATABASE_URL`) |
| Redis | ElastiCache / Upstash (`REDIS_URL`, `CELERY_*`) |
| Backend | 2+ replicas behind a load balancer; stateless (sessions in DB, cache/rate-limit in Redis) |
| Worker/beat | 1 beat, N workers (`--concurrency`) |
| Frontend | Vercel, or the standalone Docker image behind the LB |
| Secrets | cloud secret manager injected as env |

Horizontal scaling needs no code changes: the rate limiter and cache use Redis when reachable, WebSocket handlers are per-connection, Celery is already queue-based. Add `--proxy-headers --forwarded-allow-ips` to uvicorn behind a proxy.

## 3. Operations

- **Logs**: structured JSON to stdout when not a TTY; ship with your log collector. Secrets and money fields are redacted.
- **Health**: `GET /api/v1/health` (DB check) used by the Docker healthcheck.
- **Migrations**: `alembic revision --autogenerate -m "..."` locally, review the file, commit, deploy (backend container applies it on start).
- **Reseed demo**: `docker compose exec backend python -m app.demo.seed`.
- **Rotate ENCRYPTION_KEY**: see SECURITY.md.
- **Celery monitoring**: `docker compose exec worker celery -A app.workers.celery_app:celery_app inspect active`.

## 4. Performance notes

- Market quotes are cached for `MARKET_DATA_CACHE_SECONDS` (15 s) so bursts of users do not multiply broker calls past the documented 10 req/s limit.
- Heavy work (sync, snapshots, health history) runs in Celery, not in request handlers.
- Indexes exist on every `user_id`, `(user_id, trade_date)`, `(instrument_id, bar_date)`, `(user_id, mode, created_at)` and `(user_id, created_at)` hot paths.
- Frontend: first-load JS ≈ 103 kB shared; charts are code-split per route; polling intervals are modest and WebSocket ticks pause in hidden tabs.
