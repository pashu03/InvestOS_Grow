from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DB
from app.core.config import settings

router = APIRouter(tags=["system"])


@router.get("/health")
def health(db: DB):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": db_ok, "mode": settings.APP_MODE, "env": settings.APP_ENV}


@router.get("/config")
def public_config():
    return settings.public_config()
