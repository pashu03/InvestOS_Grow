"""FastAPI dependencies: DB session, current user, role checks, audit helper."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models import AuditLog, BrokerConnection, User, UserSession
from app.services.market.service import MarketDataService

ACCESS_COOKIE = "investos_access"
REFRESH_COOKIE = "investos_refresh"
CSRF_COOKIE = "investos_csrf"


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def get_current_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    access_cookie: Annotated[str | None, Cookie(alias=ACCESS_COOKIE)] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    token = access_cookie
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1]
    if not token:
        raise _unauthorized()
    payload = decode_token(token, "access")
    if not payload:
        raise _unauthorized("Session expired")
    user = db.get(User, payload["sub"])
    if not user or not user.is_active:
        raise _unauthorized("Account disabled")
    sess = db.get(UserSession, payload.get("sid", ""))
    if sess is None or sess.revoked or sess.expires_at.replace(tzinfo=UTC) < datetime.now(UTC):
        raise _unauthorized("Session revoked")
    request.state.user_id = user.id
    request.state.session_id = sess.id
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
DB = Annotated[Session, Depends(get_db)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return user


def get_market(db: DB, user: CurrentUser) -> MarketDataService:
    """Market service with the user's broker adapter when connected (never in demo mode)."""
    from app.services.portfolio import is_demo_for

    adapter = None
    if not is_demo_for(user):
        conn = db.scalar(select(BrokerConnection).where(BrokerConnection.user_id == user.id, BrokerConnection.status == "connected"))
        if conn:
            try:
                from app.services.sync import adapter_for

                adapter = adapter_for(conn)
            except Exception:
                adapter = None
    return MarketDataService(db, adapter)


Market = Annotated[MarketDataService, Depends(get_market)]


def audit(db: Session, request: Request, user_id: str | None, action: str, resource: str = "", resource_id: str | None = None, meta: dict | None = None) -> None:
    db.add(
        AuditLog(
            user_id=user_id, action=action, resource=resource, resource_id=resource_id,
            ip_address=(request.client.host if request.client else "")[:64], user_agent=request.headers.get("user-agent", "")[:255],
            meta=meta or {}, created_at=datetime.now(UTC),
        )
    )
