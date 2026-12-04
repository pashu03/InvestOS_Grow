from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DB, CurrentUser, audit
from app.api.v1.endpoints.auth import user_out
from app.core.config import settings
from app.models import AuditLog
from app.schemas.auth import UserOut

router = APIRouter(prefix="/users", tags=["users"])


class ProfileIn(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    preferences: dict | None = None


class ModeIn(BaseModel):
    data_mode: str | None = None  # demo | connected
    trading_mode: str | None = None  # read_only | paper | live


class AIPrefIn(BaseModel):
    ai_consent: bool | None = None
    ai_provider: str | None = None


@router.patch("/me", response_model=UserOut)
def update_profile(body: ProfileIn, user: CurrentUser, request: Request, db: DB):
    if body.full_name is not None:
        user.full_name = body.full_name.strip()
    if body.preferences is not None:
        merged = {**(user.preferences or {}), **body.preferences}
        # Never let the client set money fields directly
        for k in ("demo_cash",):
            merged[k] = (user.preferences or {}).get(k, merged.get(k))
        user.preferences = merged
    audit(db, request, user.id, "user.profile_updated")
    db.commit()
    return user_out(user)


@router.patch("/me/mode", response_model=UserOut)
def update_mode(body: ModeIn, user: CurrentUser, request: Request, db: DB):
    if body.data_mode:
        if body.data_mode not in ("demo", "connected"):
            raise HTTPException(status_code=422, detail="data_mode must be demo or connected")
        if settings.INVESTOS_MODE:
            raise HTTPException(status_code=400, detail=f"Data mode is fixed to '{settings.master_mode}' by INVESTOS_MODE in the server environment.")
        if body.data_mode == "connected" and settings.APP_MODE != "connected":
            raise HTTPException(status_code=400, detail="Server is running in demo mode; set APP_MODE=connected to enable real data.")
        user.data_mode = body.data_mode
    if body.trading_mode:
        if body.trading_mode not in ("read_only", "paper", "live"):
            raise HTTPException(status_code=422, detail="Invalid trading_mode")
        if body.trading_mode == "live" and not settings.ALLOW_LIVE_TRADING:
            raise HTTPException(status_code=403, detail="Live trading is disabled on this server (ALLOW_LIVE_TRADING=false).")
        if body.trading_mode == "paper" and not settings.ALLOW_PAPER_TRADING:
            raise HTTPException(status_code=403, detail="Paper trading is disabled on this server.")
        user.trading_mode = body.trading_mode
    audit(db, request, user.id, "user.mode_changed", meta={"data_mode": user.data_mode, "trading_mode": user.trading_mode})
    db.commit()
    return user_out(user)


@router.patch("/me/ai", response_model=UserOut)
def update_ai(body: AIPrefIn, user: CurrentUser, request: Request, db: DB):
    if body.ai_consent is not None:
        user.ai_consent = body.ai_consent
    if body.ai_provider is not None:
        if body.ai_provider not in ("claude", "openai", "gemini", "local"):
            raise HTTPException(status_code=422, detail="Unknown provider")
        user.ai_provider = body.ai_provider
    audit(db, request, user.id, "user.ai_preferences", meta={"consent": user.ai_consent, "provider": user.ai_provider})
    db.commit()
    return user_out(user)


@router.get("/me/audit")
def my_audit(user: CurrentUser, db: DB, limit: int = 50):
    rows = db.scalars(select(AuditLog).where(AuditLog.user_id == user.id).order_by(AuditLog.created_at.desc()).limit(min(limit, 200))).all()
    return [{"id": a.id, "action": a.action, "resource": a.resource, "resource_id": a.resource_id, "ip": a.ip_address, "created_at": a.created_at.isoformat(), "meta": a.meta} for a in rows]


@router.delete("/me", status_code=204)
def delete_account(user: CurrentUser, request: Request, db: DB):
    audit(db, request, user.id, "user.deleted")
    db.delete(user)
    db.commit()
