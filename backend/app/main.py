"""InvestOS API entrypoint."""
from __future__ import annotations

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.deps import CSRF_COOKIE
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.core.rate_limit import allow
from app.ws.routes import ws_router

configure_logging(settings.LOG_LEVEL)
log = get_logger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("startup", env=settings.APP_ENV, mode=settings.APP_MODE)
    if settings.is_production and (settings.SECRET_KEY.startswith("dev-only") or not settings.ENCRYPTION_KEY):
        raise RuntimeError("Refusing to start in production without SECRET_KEY and ENCRYPTION_KEY")
    yield
    log.info("shutdown")


app = FastAPI(
    title="InvestOS API",
    version="1.0.0",
    description="AI-powered portfolio intelligence and investment management platform.",
    lifespan=lifespan,
    docs_url="/api/docs" if not settings.is_production else None,
    redoc_url="/api/redoc" if not settings.is_production else None,
    openapi_url="/api/openapi.json" if not settings.is_production else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    # In development the Next dev server may pick another port (3001, 3002, ...); accept any localhost origin.
    allow_origin_regex=None if settings.is_production else r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-CSRF-Token", "X-Requested-With"],
)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_EXEMPT_PREFIXES = ("/api/v1/auth/login", "/api/v1/auth/register", "/api/v1/auth/refresh", "/api/v1/auth/google", "/api/v1/auth/forgot-password", "/api/v1/auth/reset-password", "/api/v1/auth/verify-email", "/api/v1/auth/logout")


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    start = time.perf_counter()
    path = request.url.path
    # Rate limiting (per IP)
    ip = request.client.host if request.client else "anon"
    ok, remaining = allow(f"rl:api:{ip}", settings.RATE_LIMIT_PER_MINUTE, 60)
    if not ok:
        return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429, headers={"Retry-After": "60"})
    # CSRF double-submit for cookie-authenticated mutating requests
    if request.method not in SAFE_METHODS and path.startswith("/api/") and not path.startswith(CSRF_EXEMPT_PREFIXES):
        has_cookie_auth = "investos_access" in request.cookies
        if has_cookie_auth:
            header = request.headers.get("x-csrf-token", "")
            cookie = request.cookies.get(CSRF_COOKIE, "")
            if not header or not cookie or header != cookie:
                return JSONResponse({"detail": "CSRF token missing or invalid"}, status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    if settings.COOKIE_SECURE:
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    response.headers["X-Response-Time-Ms"] = f"{(time.perf_counter() - start) * 1000:.1f}"
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(str(x) for x in e.get("loc", [])[1:]), "message": e.get("msg")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors[0]["message"] if errors else "Invalid request", "errors": errors})


app.include_router(api_router, prefix="/api/v1")
app.include_router(ws_router)


@app.get("/", include_in_schema=False)
def root():
    return {"name": settings.APP_NAME, "status": "ok", "docs": "/api/docs"}
