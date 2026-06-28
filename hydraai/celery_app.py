"""Celery application configuration."""

from celery import Celery
from celery.schedules import crontab

from hydraai.config import settings

# NOTE: broker and backend share the same Redis URL for local/dev.
# In production, use separate Redis databases (e.g. redis://host:6379/0 vs /1)
# to avoid result pollution and contention.
app = Celery("hydraai", broker=settings.redis_url, backend=settings.redis_url)

app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=False,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)

# Scheduled tasks
app.conf.beat_schedule = {
    "crawl-arxiv": {
        "task": "hydraai.tasks.crawl_arxiv",
        "schedule": crontab(hour="8,20", minute=0),
    },
    "crawl-github": {
        "task": "hydraai.tasks.crawl_github",
        "schedule": crontab(hour="*/4", minute=0),
    },
    "crawl-producthunt": {
        "task": "hydraai.tasks.crawl_producthunt",
        "schedule": crontab(hour="9,21", minute=0),
    },
    "daily-content-pipeline": {
        "task": "hydraai.tasks.run_daily_pipeline",
        "schedule": crontab(hour=10, minute=0),
    },
}
