from __future__ import annotations

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import DB, CurrentUser, Market
from app.models import Holding, NewsArticle
from app.services import portfolio as P

router = APIRouter(prefix="/news", tags=["news"])


def _out(n: NewsArticle, relevant: bool) -> dict:
    return {"id": n.id, "title": n.title, "source": n.source, "url": n.url, "published_at": n.published_at.isoformat(), "summary": n.summary, "sentiment": n.sentiment, "sentiment_label": n.sentiment_label, "tickers": n.tickers, "sectors": n.sectors, "relevant_to_portfolio": relevant, "is_demo": n.is_demo}


@router.get("")
def list_news(user: CurrentUser, db: DB, market: Market, only_portfolio: bool = False, sentiment: str | None = None, limit: int = Query(40, le=100)):
    holdings = [h for h in P.refresh_holding_prices(db, user, market) if h.quantity > 0]
    symbols = {h.instrument.symbol for h in holdings}
    sectors = {h.instrument.sector for h in holdings if h.instrument.sector}
    q = select(NewsArticle).order_by(NewsArticle.published_at.desc()).limit(limit * 2)
    if sentiment:
        q = q.where(NewsArticle.sentiment_label == sentiment)
    out = []
    for n in db.scalars(q).all():
        relevant = bool(set(n.tickers) & symbols or set(n.sectors) & sectors)
        if only_portfolio and not relevant:
            continue
        out.append(_out(n, relevant))
    rel = [x for x in out if x["relevant_to_portfolio"]]
    avg = round(sum((x["sentiment"] or 0) for x in rel) / len(rel), 2) if rel else 0.0
    return {"items": out[:limit], "portfolio_sentiment": {"score": avg, "label": "positive" if avg > 0.15 else "negative" if avg < -0.15 else "neutral", "articles": len(rel)}, "is_demo": P.is_demo_for(user)}
