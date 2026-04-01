"""App Celery (broker + backend = REDIS_URL)."""

from __future__ import annotations

import os

from celery import Celery
from dotenv import load_dotenv

load_dotenv()

_redis = (os.getenv("REDIS_URL") or "redis://localhost:6379/0").strip()

app = Celery(
    "nexus",
    broker=_redis,
    backend=_redis,
)

_prefetch = int(os.getenv("CELERY_WORKER_PREFETCH_MULTIPLIER", "1"))

app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    result_expires=86400,
    task_default_queue="nexus",
    beat_schedule={},
    # Tarefas longas (IA): uma mensagem por processo worker; reentrega se o worker cair.
    worker_prefetch_multiplier=max(1, min(_prefetch, 32)),
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)

# Regista tarefas (evita import circular com include=)
import src.Infrastructure.celery_tasks  # noqa: E402, F401
