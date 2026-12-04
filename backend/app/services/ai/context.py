"""Build the structured portfolio context that grounds every AI answer."""
from __future__ import annotations

from datetime import datetime, timedelta, UTC

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import NewsArticle, User
from app.services import portfolio as P
from app.services.goals import project_goal
from app.models import Goal
from app.services.market.service import MarketDataService


def build_context(db: Session, user: User, market: MarketDataService) -> dict:
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
    summary = P.portfolio_summary(db, user, market)
    rows = P.holding_rows(holdings)
    perf = P.performance_series(db, user, "1Y")
    allocation = P.allocation_report(holdings)
    health = P.health_report(db, user, holdings, perf)
    overlap = P.mf_overlap_report(db, holdings)
    movers = P.top_movers(rows, 5)
    scenario20 = P.scenario_report(holdings, "market_crash_20")
    goals = [project_goal(g) for g in db.scalars(select(Goal).where(Goal.user_id == user.id, Goal.status == "active")).all()]
    symbols = {r["symbol"] for r in rows}
    sectors = {r["sector"] for r in rows if r["sector"]}
    since = datetime.now(UTC) - timedelta(days=7)
    news = db.scalars(select(NewsArticle).where(NewsArticle.published_at >= since).order_by(NewsArticle.published_at.desc()).limit(40)).all()
    relevant_news = [
        {"title": n.title, "source": n.source, "sentiment": n.sentiment_label, "tickers": n.tickers, "summary": n.summary}
        for n in news
        if set(n.tickers) & symbols or set(n.sectors) & sectors or (not n.tickers and not n.sectors)
    ][:12]
    indices = market.indices()
    return {
        "as_of": summary["as_of"],
        "data_source": summary["data_source"],
        "is_demo": summary["is_demo"],
        "summary": {k: v for k, v in summary.items() if k not in ("as_of",)},
        "holdings": [
            {k: r[k] for k in ("symbol", "name", "asset_class", "sector", "quantity", "average_price", "current_price", "invested", "current_value", "pnl", "pnl_pct", "day_change", "day_change_pct", "weight_pct")}
            for r in rows
        ],
        "performance": {"comparison": perf["comparison"], "risk": perf["risk"], "period_pnl": perf["period_pnl"], "capture": perf["capture"]},
        "allocation": {"by_asset_class": allocation["by_asset_class"], "by_sector": allocation["by_sector"], "concentration": allocation["concentration"], "diversification": allocation["diversification"]},
        "health": {"score": health["score"], "grade": health["grade"], "risk_level": health["risk_level"], "factors": health["factors"], "improvements": health["improvements"]},
        "mf_overlap": {"pairs": overlap["matrix"]["pairs"][:6], "double_exposure": overlap["double_exposure"][:8]},
        "movers": {k: [{"symbol": r["symbol"], "pnl_pct": r["pnl_pct"], "day_change_pct": r["day_change_pct"], "day_change": r["day_change"]} for r in v] for k, v in movers.items()},
        "scenario_market_down_20": {"estimated_impact": scenario20["estimated_impact"], "estimated_impact_pct": scenario20["estimated_impact_pct"], "worst": scenario20["positions"][:5]},
        "goals": [{k: g[k] for k in ("name", "goal_type", "target_amount", "target_date", "current_amount", "progress_pct", "projected_value", "required_monthly", "on_track", "months_remaining")} for g in goals],
        "indices": indices,
        "news": relevant_news,
    }
