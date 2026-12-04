from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DB, CurrentUser, audit
from app.models import Goal
from app.services.goals import project_goal

router = APIRouter(prefix="/goals", tags=["goals"])

GOAL_TYPES = ["retirement", "emergency", "wealth", "home", "vehicle", "savings", "income", "education"]


class GoalIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    goal_type: str = Field(default="wealth")
    target_amount: float = Field(gt=0)
    target_date: date
    current_amount: float = Field(default=0, ge=0)
    monthly_contribution: float = Field(default=0, ge=0)
    expected_return_pct: float = Field(default=12.0, ge=0, le=40)
    priority: int = Field(default=2, ge=1, le=3)
    notes: str | None = Field(default=None, max_length=500)
    linked_instrument_ids: list[str] = []


class GoalPatch(BaseModel):
    name: str | None = None
    target_amount: float | None = Field(default=None, gt=0)
    target_date: date | None = None
    current_amount: float | None = Field(default=None, ge=0)
    monthly_contribution: float | None = Field(default=None, ge=0)
    expected_return_pct: float | None = Field(default=None, ge=0, le=40)
    priority: int | None = Field(default=None, ge=1, le=3)
    status: str | None = None
    notes: str | None = None


@router.get("")
def list_goals(user: CurrentUser, db: DB):
    rows = db.scalars(select(Goal).where(Goal.user_id == user.id).order_by(Goal.priority, Goal.target_date)).all()
    items = [project_goal(g) for g in rows]
    return {"items": items, "types": GOAL_TYPES, "summary": {"total_target": round(sum(g.target_amount for g in rows if g.status == "active"), 2), "total_current": round(sum(g.current_amount for g in rows if g.status == "active"), 2), "on_track": sum(1 for i in items if i["on_track"] and i["status"] == "active"), "active": sum(1 for g in rows if g.status == "active")}}


@router.post("", status_code=201)
def create_goal(body: GoalIn, user: CurrentUser, request: Request, db: DB):
    if body.goal_type not in GOAL_TYPES:
        raise HTTPException(status_code=422, detail="Unknown goal type")
    if body.target_date <= date.today():
        raise HTTPException(status_code=422, detail="Target date must be in the future")
    g = Goal(user_id=user.id, **body.model_dump())
    db.add(g)
    audit(db, request, user.id, "goal.created", "goal", g.id)
    db.commit()
    return project_goal(g)


@router.patch("/{goal_id}")
def update_goal(goal_id: str, body: GoalPatch, user: CurrentUser, request: Request, db: DB):
    g = db.get(Goal, goal_id)
    if not g or g.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(g, k, v)
    audit(db, request, user.id, "goal.updated", "goal", g.id)
    db.commit()
    return project_goal(g)


@router.delete("/{goal_id}", status_code=204)
def delete_goal(goal_id: str, user: CurrentUser, request: Request, db: DB):
    g = db.get(Goal, goal_id)
    if not g or g.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(g)
    audit(db, request, user.id, "goal.deleted", "goal", goal_id)
    db.commit()
