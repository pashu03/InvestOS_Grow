from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery("investos", broker=settings.CELERY_BROKER_URL, backend=settings.CELERY_RESULT_BACKEND, include=["app.workers.tasks"])
celery_app.conf.update(
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=600,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        # Market hours sync every 15 min (09:15-15:30 IST, Mon-Fri)
        "sync-brokers-market-hours": {"task": "app.workers.tasks.sync_all_brokers", "schedule": crontab(minute="*/15", hour="9-15", day_of_week="mon-fri")},
        # Post-close full sync + snapshot + health
        "daily-close-snapshot": {"task": "app.workers.tasks.daily_close", "schedule": crontab(minute=0, hour=16, day_of_week="mon-fri")},
        # Alert rules intraday
        "alert-rules": {"task": "app.workers.tasks.evaluate_alerts", "schedule": crontab(minute="*/30", hour="9-16", day_of_week="mon-fri")},
        # Daily summary at 18:00 IST, weekly Sunday 09:00
        "daily-summary": {"task": "app.workers.tasks.send_daily_summaries", "schedule": crontab(minute=0, hour=18, day_of_week="mon-fri")},
        "weekly-summary": {"task": "app.workers.tasks.send_weekly_summaries", "schedule": crontab(minute=0, hour=9, day_of_week="sun")},
        # Token refresh check hourly
        "broker-token-refresh": {"task": "app.workers.tasks.refresh_broker_tokens", "schedule": crontab(minute=5)},
        # MF NAV refresh nightly
        "mf-nav-refresh": {"task": "app.workers.tasks.refresh_mf_navs", "schedule": crontab(minute=30, hour=22)},
        # Paper resting orders
        "paper-orders": {"task": "app.workers.tasks.process_paper_orders", "schedule": crontab(minute="*/5", hour="9-15", day_of_week="mon-fri")},
    },
)
