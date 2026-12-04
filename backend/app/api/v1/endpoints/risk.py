from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import DB, CurrentUser, Market
from app.services import portfolio as P
from app.services.analytics.scenario import PRESETS

router = APIRouter(prefix="/risk", tags=["risk"])


class CustomScenario(BaseModel):
    label: str = Field(default="Custom scenario", max_length=80)
    shock_pct: float = Field(ge=-90, le=200)


class WeightsIn(BaseModel):
    weights: dict[str, float]
    target_equity_pct: float | None = Field(default=None, ge=0, le=100)


@router.get("/health")
def health(user: CurrentUser, db: DB, market: Market, range: str = "1Y"):
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
    perf = P.performance_series(db, user, range)
    report = P.health_report(db, user, holdings, perf)
    P.record_health_score(db, user, report["score"], {"factors": report["factors"]})
    db.commit()
    return report


@router.get("/metrics")
def metrics(user: CurrentUser, db: DB, market: Market, range: str = "1Y"):
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
    perf = P.performance_series(db, user, range)
    alloc = P.allocation_report(holdings)
    return {"range": range, "risk": perf["risk"], "capture": perf["capture"], "concentration": alloc["concentration"], "diversification": alloc["diversification"], "by_sector": alloc["by_sector"], "by_asset_class": alloc["by_asset_class"]}


@router.get("/scenarios")
def scenarios():
    return {"presets": [{"key": k, **v} for k, v in PRESETS.items()]}


@router.get("/scenarios/{key}")
def run_preset(key: str, user: CurrentUser, db: DB, market: Market):
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
    return P.scenario_report(holdings, key)


@router.post("/scenarios/custom")
def run_custom(body: CustomScenario, user: CurrentUser, db: DB, market: Market):
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
    return P.scenario_report(holdings, custom=body.model_dump())


@router.put("/health/weights")
def set_weights(body: WeightsIn, user: CurrentUser, db: DB):
    prefs = dict(user.preferences or {})
    prefs["health_weights"] = {k: max(0.0, float(v)) for k, v in body.weights.items()}
    if body.target_equity_pct is not None:
        prefs["target_equity_pct"] = body.target_equity_pct
    user.preferences = prefs
    db.commit()
    return {"ok": True, "weights": prefs["health_weights"]}
