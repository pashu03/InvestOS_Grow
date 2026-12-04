from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DB, CurrentUser, Market, audit
from app.core.rate_limit import allow
from app.models import AIConversation
from app.services.ai import AIService
from app.services.ai.service import _msg

router = APIRouter(prefix="/ai", tags=["ai"])

SUGGESTED = [
    "Why is my portfolio falling today?",
    "Which investments are underperforming?",
    "Is my portfolio properly diversified?",
    "Which sectors am I overexposed to?",
    "Are my mutual funds overlapping?",
    "What happens if the market falls by 20%?",
    "How is my portfolio performing against Nifty 50?",
    "How can I improve my portfolio allocation?",
]


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    conversation_id: str | None = None


@router.get("/status")
def status(user: CurrentUser, db: DB, market: Market):
    return {**AIService(db, user, market).status(), "suggested_questions": SUGGESTED}


@router.post("/ask")
def ask(body: AskIn, user: CurrentUser, request: Request, db: DB, market: Market):
    ok, _ = allow(f"rl:ai:{user.id}", 30, 60)
    if not ok:
        raise HTTPException(status_code=429, detail="Too many questions; please wait a moment.")
    svc = AIService(db, user, market)
    out = svc.ask(body.question, body.conversation_id)
    audit(db, request, user.id, "ai.ask", "conversation", out["conversation_id"], {"provider": out["message"]["provider"]})
    db.commit()
    return out


@router.get("/brief")
def brief(user: CurrentUser, db: DB, market: Market):
    return AIService(db, user, market).daily_brief()


@router.get("/conversations")
def conversations(user: CurrentUser, db: DB):
    rows = db.scalars(select(AIConversation).where(AIConversation.user_id == user.id).order_by(AIConversation.updated_at.desc()).limit(50)).all()
    return {"items": [{"id": c.id, "title": c.title, "updated_at": c.updated_at.isoformat(), "message_count": len(c.messages)} for c in rows]}


@router.get("/conversations/{conversation_id}")
def conversation(conversation_id: str, user: CurrentUser, db: DB):
    c = db.get(AIConversation, conversation_id)
    if not c or c.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    return {"id": c.id, "title": c.title, "messages": [_msg(m) for m in c.messages]}


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, user: CurrentUser, db: DB):
    c = db.get(AIConversation, conversation_id)
    if not c or c.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(c)
    db.commit()
