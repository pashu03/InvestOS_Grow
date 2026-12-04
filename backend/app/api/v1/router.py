from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai,
    auth,
    brokers,
    goals,
    market,
    news,
    notifications,
    orders,
    portfolio,
    rebalance,
    reports,
    risk,
    system,
    transactions,
    users,
    watchlist,
)

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(portfolio.router)
api_router.include_router(transactions.router)
api_router.include_router(market.router)
api_router.include_router(watchlist.router)
api_router.include_router(ai.router)
api_router.include_router(risk.router)
api_router.include_router(rebalance.router)
api_router.include_router(orders.router)
api_router.include_router(goals.router)
api_router.include_router(news.router)
api_router.include_router(reports.router)
api_router.include_router(brokers.router)
api_router.include_router(notifications.router)
