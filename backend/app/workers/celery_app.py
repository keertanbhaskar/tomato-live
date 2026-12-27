"""Celery application.

Tasks are acknowledged after they finish. If a worker dies mid-task, the job is
delivered again, so every task must be safe to run more than once. PostgreSQL
remains the authority for payments, offers, and assignments.
"""

from celery import Celery
from celery.signals import worker_process_init

from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()

celery_app = Celery(
    "tomato_live",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "heartbeat-every-minute": {
            "task": "system.heartbeat",
            "schedule": 60.0,
        },
        "expire-offers-every-five-seconds": {
            "task": "dispatch.expire_offers",
            "schedule": 5.0,
        },
        "sweep-offline-riders-every-ten-seconds": {
            "task": "dispatch.sweep_offline_riders",
            "schedule": 10.0,
        },
        "relay-outbox-every-five-seconds": {
            "task": "dispatch.relay_outbox",
            "schedule": 5.0,
        },
    },
)


@worker_process_init.connect
def _configure_worker_logging(**_kwargs: object) -> None:
    configure_logging()


# Imported after celery_app exists so task registration does not cycle.
from app.workers import tasks as _tasks  # noqa: E402,F401
