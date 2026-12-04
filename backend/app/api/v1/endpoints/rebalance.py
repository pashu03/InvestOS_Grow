from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DB, CurrentUser, Market, audit
from app.models import RebalanceProposal
from app.services import portfolio as P
from app.services.rebalance import MODEL_PORTFOLIOS, build_proposal, current_allocation

router = APIRouter(prefix="/rebalance", tags=["rebalance"])


class ProposalIn(BaseModel):
    name: str = Field(default="Rebalance", max_length=120)
    target: dict[str, float] | None = None
    model: str | None = None
    drift_threshold: float = Field(default=2.0, ge=0.5, le=20)
    extra_cash: float = Field(default=0.0, ge=0)


def _out(p: RebalanceProposal) -> dict:
    return {"id": p.id, "name": p.name, "status": p.status, "target_allocation": p.target_allocation, "current_allocation": p.current_allocation, "trades": p.trades, "estimated_charges": p.estimated_charges, "estimated_tax": p.estimated_tax, "rationale": p.rationale, "created_at": p.created_at.isoformat()}


@router.get("/models")
def models(user: CurrentUser, db: DB, market: Market):
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
    return {"models": MODEL_PORTFOLIOS, "current": current_allocation(holdings)}


@router.post("/proposals", status_code=201)
def create_proposal(body: ProposalIn, user: CurrentUser, request: Request, db: DB, market: Market):
    target = body.target or MODEL_PORTFOLIOS.get(body.model or "")
    if not target:
        raise HTTPException(status_code=422, detail="Provide a target allocation or a model name.")
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
    p = build_proposal(db, user, holdings, target, body.name, body.drift_threshold, body.extra_cash)
    audit(db, request, user.id, "rebalance.proposal_created", "proposal", p.id)
    db.commit()
    return _out(p)


@router.get("/proposals")
def list_proposals(user: CurrentUser, db: DB):
    rows = db.scalars(select(RebalanceProposal).where(RebalanceProposal.user_id == user.id).order_by(RebalanceProposal.created_at.desc()).limit(20)).all()
    return {"items": [_out(p) for p in rows]}


@router.delete("/proposals/{proposal_id}", status_code=204)
def delete_proposal(proposal_id: str, user: CurrentUser, db: DB):
    p = db.get(RebalanceProposal, proposal_id)
    if not p or p.user_id != user.id:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(p)
    db.commit()
