from celery import Celery

from backend.app.core.settings import settings


celery_app = Celery(
    "insightforge",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["ingestion.tasks.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

