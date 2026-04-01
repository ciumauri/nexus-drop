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
)

# Regista tarefas (evita import circular com include=)
import src.Infrastructure.celery_tasks  # noqa: E402, F401
