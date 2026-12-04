"""Application settings loaded from environment / .env.

Every secret stays server-side. Nothing in here is ever shipped to the browser
except what the `/config` endpoint deliberately whitelists.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), env_file_encoding="utf-8", extra="ignore")

    # ---- Master switch ---------------------------------------------------
    # One variable decides what data users see and what they may trade:
    #   demo       -> simulated portfolio, paper trading only
    #   connected  -> real broker data, paper trading only (no real orders)
    #   live       -> real broker data, real orders allowed (per-order confirmation still required)
    # Leave empty to control APP_MODE / ALLOW_* individually (legacy behaviour).
    INVESTOS_MODE: Literal["", "demo", "connected", "live"] = ""

    # Runtime
    APP_NAME: str = "InvestOS"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    APP_MODE: Literal["demo", "connected"] = "demo"
    APP_URL: str = "http://localhost:3000"
    API_URL: str = "http://localhost:8000"
    LOG_LEVEL: str = "INFO"

    # Trading permissions (hard server-side limits)
    ALLOW_PAPER_TRADING: bool = True
    ALLOW_LIVE_TRADING: bool = False

    # Security
    SECRET_KEY: str = "dev-only-secret-change-me"
    ENCRYPTION_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    COOKIE_SECURE: bool = False
    COOKIE_DOMAIN: str | None = None
    CORS_ORIGINS: str = "http://localhost:3000"
    RATE_LIMIT_PER_MINUTE: int = 120
    AUTH_RATE_LIMIT_PER_MINUTE: int = 10

    # Infra
    DATABASE_URL: str = "sqlite:///./investos.db"
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    CELERY_TASK_ALWAYS_EAGER: bool = False

    # Email
    EMAIL_BACKEND: Literal["console", "smtp"] = "console"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "InvestOS <no-reply@investos.local>"

    # Google OAuth
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""

    # AI
    AI_DEFAULT_PROVIDER: Literal["claude", "openai", "gemini", "local"] = "claude"
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-opus-5-5"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-5.1"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-pro"

    # Market data
    MARKET_DATA_CACHE_SECONDS: int = 15
    MFAPI_BASE_URL: str = "https://api.mfapi.in"

    # Tax assumptions (India, listed equity / equity MF)
    TAX_STCG_RATE: float = 0.20
    TAX_LTCG_RATE: float = 0.125
    TAX_LTCG_EXEMPTION: float = 125_000

    @field_validator("CORS_ORIGINS")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def _apply_master_switch(self) -> "Settings":
        """INVESTOS_MODE, when set, overrides the individual data/trading flags."""
        if self.INVESTOS_MODE == "demo":
            self.APP_MODE, self.ALLOW_PAPER_TRADING, self.ALLOW_LIVE_TRADING = "demo", True, False
        elif self.INVESTOS_MODE == "connected":
            self.APP_MODE, self.ALLOW_PAPER_TRADING, self.ALLOW_LIVE_TRADING = "connected", True, False
        elif self.INVESTOS_MODE == "live":
            self.APP_MODE, self.ALLOW_PAPER_TRADING, self.ALLOW_LIVE_TRADING = "connected", True, True
        return self

    @property
    def master_mode(self) -> str:
        """Effective preset name, derived when INVESTOS_MODE is not set explicitly."""
        if self.INVESTOS_MODE:
            return self.INVESTOS_MODE
        if self.APP_MODE == "demo":
            return "demo"
        return "live" if self.ALLOW_LIVE_TRADING else "connected"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    def public_config(self) -> dict:
        """What the frontend is allowed to know."""
        return {
            "app_name": self.APP_NAME,
            "app_env": self.APP_ENV,
            "app_mode": self.APP_MODE,
            "investos_mode": self.master_mode,
            "mode_locked_by_env": bool(self.INVESTOS_MODE),
            "paper_trading_enabled": self.ALLOW_PAPER_TRADING,
            "live_trading_enabled": self.ALLOW_LIVE_TRADING,
            "google_oauth_enabled": bool(self.GOOGLE_CLIENT_ID),
            "ai_providers": [
                p for p, k in (
                    ("claude", self.ANTHROPIC_API_KEY),
                    ("openai", self.OPENAI_API_KEY),
                    ("gemini", self.GEMINI_API_KEY),
                ) if k
            ] + ["local"],
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
