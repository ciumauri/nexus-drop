"""App Celery (broker + backend = REDIS_URL)."""

from __future__ import annotations

import os

from celery import Celery
from celery.schedules import crontab
from dotenv import load_dotenv

from src.Infrastructure.Config.runtime_settings import get_runtime_bool

load_dotenv()

_redis = (os.getenv("REDIS_URL") or "redis://localhost:6379/0").strip()

app = Celery(
    "nexus",
    broker=_redis,
    backend=_redis,
)

_prefetch = int(os.getenv("CELERY_WORKER_PREFETCH_MULTIPLIER", "1"))

_beat_disabled = get_runtime_bool("NEXUS_CELERY_BEAT_SCHEDULE_DISABLED", default=False)
# Tarefas periódicas ficam sempre na agenda quando o Beat está ligado; cada task
# verifica flags em runtime_settings (DB) no início — assim alterações na UI
# aplicam-se sem reconfigurar o schedule em memória.
_beat_schedule = {}
if not _beat_disabled:
    _beat_schedule = {
        "nexus-beat-hourly-tick": {
            "task": "nexus.beat_tick",
            "schedule": crontab(minute=0),
        },
        # AM-3: radar nos 4 marketplaces BR a cada hora (HTTP real; modo stub só em testes).
        "nexus-mining-marketplace-spy-hourly": {
            "task": "nexus.mining_shopee_tick",
            "schedule": crontab(minute=10),
        },
        # AM-2: fonte AliExpress 1×/dia (stub até pipeline real).
        "nexus-mining-aliexpress-daily": {
            "task": "nexus.mining_aliexpress_tick",
            "schedule": crontab(hour=5, minute=5),
        },
        "nexus-sh-quote-refresh": {
            "task": "nexus.sh_quote_refresh_tick",
            "schedule": crontab(minute=25, hour="*/2"),
        },
    }

app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    result_expires=86400,
    task_default_queue="nexus",
    beat_schedule=_beat_schedule,
    # Tarefas longas (IA): uma mensagem por processo worker; reentrega se o worker cair.
    worker_prefetch_multiplier=max(1, min(_prefetch, 32)),
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)

# Regista tarefas (evita import circular com include=)
import src.Infrastructure.celery_tasks  # noqa: E402, F401
