from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DB, CurrentUser, audit
from app.core.config import settings
from app.core.crypto import encrypt_json, encrypt_text, mask
from app.models import BrokerConnection, Holding
from app.services.brokers import BrokerAuthError, BrokerError, get_adapter_class, list_brokers
from app.services.sync import sync_connection

router = APIRouter(prefix="/brokers", tags=["brokers"])


class ConnectIn(BaseModel):
    broker: str = Field(pattern="^(groww|zerodha|upstox|angelone)$")
    auth_method: str = Field(default="totp", pattern="^(totp|api_secret)$")
    api_key: str = Field(min_length=8, max_length=512)
    api_secret: str | None = Field(default=None, max_length=512)
    totp_secret: str | None = Field(default=None, max_length=128)
    label: str = Field(default="", max_length=80)


def _out(c: BrokerConnection) -> dict:
    from app.core.crypto import decrypt_json

    creds = decrypt_json(c.credentials_enc) if c.credentials_enc else {}
    return {
        "id": c.id, "broker": c.broker, "label": c.label, "auth_method": c.auth_method, "status": c.status, "api_key_masked": mask(creds.get("api_key", "")),
        "token_expires_at": c.token_expires_at.isoformat() if c.token_expires_at else None, "last_sync_at": c.last_sync_at.isoformat() if c.last_sync_at else None,
        "last_sync_status": c.last_sync_status, "last_error": c.last_error, "sync_stats": {k: v for k, v in (c.sync_stats or {}).items()}, "capabilities": c.capabilities, "created_at": c.created_at.isoformat(),
    }


@router.get("/available")
def available():
    return {"brokers": list_brokers(), "server_mode": settings.APP_MODE, "connected_mode_enabled": settings.APP_MODE == "connected"}


@router.get("/connections")
def connections(user: CurrentUser, db: DB):
    rows = db.scalars(select(BrokerConnection).where(BrokerConnection.user_id == user.id).order_by(BrokerConnection.created_at)).all()
    return {"items": [_out(c) for c in rows]}


@router.post("/connections", status_code=201)
def connect(body: ConnectIn, user: CurrentUser, request: Request, db: DB):
    cls = get_adapter_class(body.broker)
    if not getattr(cls, "available", True):
        raise HTTPException(status_code=400, detail=f"{cls.display_name} is not available yet.")
    if body.auth_method == "totp" and not body.totp_secret:
        raise HTTPException(status_code=422, detail="TOTP secret is required for TOTP authentication.")
    if body.auth_method == "api_secret" and not body.api_secret:
        raise HTTPException(status_code=422, detail="API secret is required.")
    creds = {"auth_method": body.auth_method, "api_key": body.api_key.strip(), "api_secret": (body.api_secret or "").strip(), "totp_secret": (body.totp_secret or "").replace(" ", "").strip()}
    adapter = cls(creds)
    try:
        token, expires = adapter.authenticate()
        profile = adapter.verify()
    except BrokerAuthError as exc:
        audit(db, request, user.id, "broker.connect_failed", "broker", body.broker, {"reason": str(exc)})
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc))
    except BrokerError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    conn = db.scalar(select(BrokerConnection).where(BrokerConnection.user_id == user.id, BrokerConnection.broker == body.broker))
    if conn is None:
        conn = BrokerConnection(user_id=user.id, broker=body.broker)
        db.add(conn)
    conn.label = body.label or cls.display_name
    conn.auth_method = body.auth_method
    conn.credentials_enc = encrypt_json(creds)
    conn.access_token_enc = encrypt_text(token)
    conn.token_expires_at = expires
    conn.status = "connected"
    conn.last_error = None
    conn.capabilities = cls.capabilities.as_dict()
    conn.sync_stats = {"profile": {k: v for k, v in (profile or {}).items() if k in ("name", "email", "user_id", "margin_ok")}}
    audit(db, request, user.id, "broker.connected", "broker", conn.id)
    if settings.APP_MODE == "connected":
        user.data_mode = "connected"
    db.commit()
    return _out(conn)


@router.post("/connections/{connection_id}/sync")
def sync(connection_id: str, user: CurrentUser, request: Request, db: DB):
    conn = db.get(BrokerConnection, connection_id)
    if not conn or conn.user_id != user.id:
        raise HTTPException(status_code=404, detail="Connection not found")
    if settings.APP_MODE != "connected":
        raise HTTPException(status_code=400, detail="Server is in demo mode. Set APP_MODE=connected to sync real data.")
    try:
        stats = sync_connection(db, conn, user)
    except BrokerAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except BrokerError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    audit(db, request, user.id, "broker.synced", "broker", conn.id, {k: v for k, v in stats.items() if k != "errors"})
    db.commit()
    return {"connection": _out(conn), "stats": stats}


@router.post("/connections/{connection_id}/reconnect")
def reconnect(connection_id: str, user: CurrentUser, request: Request, db: DB):
    conn = db.get(BrokerConnection, connection_id)
    if not conn or conn.user_id != user.id:
        raise HTTPException(status_code=404, detail="Connection not found")
    from app.services.sync import adapter_for

    adapter = adapter_for(conn)
    try:
        token, expires = adapter.authenticate()
    except BrokerAuthError as exc:
        conn.status = "expired"
        conn.last_error = str(exc)
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc))
    except BrokerError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    conn.access_token_enc = encrypt_text(token)
    conn.token_expires_at = expires
    conn.status = "connected"
    conn.last_error = None
    audit(db, request, user.id, "broker.reconnected", "broker", conn.id)
    db.commit()
    return _out(conn)


@router.delete("/connections/{connection_id}", status_code=204)
def disconnect(connection_id: str, user: CurrentUser, request: Request, db: DB, purge_data: bool = False):
    conn = db.get(BrokerConnection, connection_id)
    if not conn or conn.user_id != user.id:
        raise HTTPException(status_code=404, detail="Connection not found")
    # Credentials are destroyed immediately; synced holdings optionally.
    if purge_data:
        for h in db.scalars(select(Holding).where(Holding.user_id == user.id, Holding.broker_connection_id == conn.id)).all():
            db.delete(h)
    db.delete(conn)
    audit(db, request, user.id, "broker.disconnected", "broker", connection_id, {"purged": purge_data})
    db.commit()
