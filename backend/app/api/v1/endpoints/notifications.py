from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select, update

from app.api.deps import DB, CurrentUser, Market
from app.models import Notification
from app.services.notifications import run_alert_rules

router = APIRouter(prefix="/notifications", tags=["notifications"])


class PrefsIn(BaseModel):
    day_move_pct: float | None = None
    daily_summary: bool | None = None
    weekly_summary: bool | None = None
    sip_reminders: bool | None = None
    dividend_alerts: bool | None = None
    concentration_alerts: bool | None = None
    broker_expiry: bool | None = None
    goal_updates: bool | None = None


def _out(n: Notification) -> dict:
    return {"id": n.id, "category": n.category, "severity": n.severity, "title": n.title, "body": n.body, "data": n.data, "read": n.read, "created_at": n.created_at.isoformat()}


@router.get("")
def list_notifications(user: CurrentUser, db: DB, page: int = 1, page_size: int = Query(30, le=100), unread_only: bool = False, category: str | None = None):
    q = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        q = q.where(Notification.read == False)  # noqa: E712
    if category:
        q = q.where(Notification.category == category)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    unread = db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user.id, Notification.read == False)) or 0  # noqa: E712
    rows = db.scalars(q.order_by(Notification.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [_out(n) for n in rows], "total": total, "unread": unread, "page": page}


@router.post("/{notification_id}/read")
def mark_read(notification_id: str, user: CurrentUser, db: DB):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    n.read = True
    db.commit()
    return _out(n)


@router.post("/read-all")
def mark_all(user: CurrentUser, db: DB):
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read == False).values(read=True))  # noqa: E712
    db.commit()
    return {"ok": True}


@router.delete("/{notification_id}", status_code=204)
def delete_notification(notification_id: str, user: CurrentUser, db: DB):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(n)
    db.commit()


@router.get("/preferences")
def get_prefs(user: CurrentUser):
    defaults = {"day_move_pct": 2.0, "daily_summary": True, "weekly_summary": True, "sip_reminders": True, "dividend_alerts": True, "concentration_alerts": True, "broker_expiry": True, "goal_updates": True}
    return {**defaults, **((user.preferences or {}).get("alerts", {}))}


@router.put("/preferences")
def set_prefs(body: PrefsIn, user: CurrentUser, db: DB):
    prefs = dict(user.preferences or {})
    prefs["alerts"] = {**prefs.get("alerts", {}), **body.model_dump(exclude_none=True)}
    user.preferences = prefs
    db.commit()
    return prefs["alerts"]


@router.post("/run-rules")
def run_rules(user: CurrentUser, db: DB, market: Market):
    created = run_alert_rules(db, user, market)
    return {"created": [_out(n) for n in created]}
