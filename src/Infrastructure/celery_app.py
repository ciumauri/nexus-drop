"""App Celery (broker + backend = REDIS_URL)."""

from __future__ import annotations

import os

from celery import Celery
from celery.schedules import crontab
from dotenv import load_dotenv

load_dotenv()

_redis = (os.getenv("REDIS_URL") or "redis://localhost:6379/0").strip()

app = Celery(
    "nexus",
    broker=_redis,
    backend=_redis,
)

_prefetch = int(os.getenv("CELERY_WORKER_PREFETCH_MULTIPLIER", "1"))

_beat_disabled = os.getenv("NEXUS_CELERY_BEAT_SCHEDULE_DISABLED", "").strip().lower() in (
    "1",
    "true",
    "yes",
)
# AM-2 stub: agenda diária por defeito (sem rede). Opt-out: NEXUS_MINING_ALIEXPRESS_DISABLED=1
_mining_ali_disabled = os.getenv("NEXUS_MINING_ALIEXPRESS_DISABLED", "").strip().lower() in (
    "1",
    "true",
    "yes",
)
# AM-3 stub: idem Shopee. Opt-out: NEXUS_MINING_SHOPEE_DISABLED=1
_mining_shopee_disabled = os.getenv("NEXUS_MINING_SHOPEE_DISABLED", "").strip().lower() in (
    "1",
    "true",
    "yes",
)
_quote_refresh_enabled = os.getenv("NEXUS_SH_QUOTE_REFRESH_ENABLED", "").strip().lower() in (
    "1",
    "true",
    "yes",
)
_quote_refresh_disabled = os.getenv("NEXUS_SH_QUOTE_REFRESH_DISABLED", "").strip().lower() in (
    "1",
    "true",
    "yes",
)
_beat_schedule = {}
if not _beat_disabled:
    _beat_schedule = {
        "nexus-beat-hourly-tick": {
            "task": "nexus.beat_tick",
            "schedule": crontab(minute=0),
        },
    }
    if not _mining_ali_disabled:
        _beat_schedule["nexus-mining-aliexpress-daily"] = {
            "task": "nexus.mining_aliexpress_tick",
            "schedule": crontab(hour=4, minute=0),
        }
    if not _mining_shopee_disabled:
        _beat_schedule["nexus-mining-shopee-daily"] = {
            "task": "nexus.mining_shopee_tick",
            "schedule": crontab(hour=5, minute=0),
        }
    if _quote_refresh_enabled and not _quote_refresh_disabled:
        _beat_schedule["nexus-sh-quote-refresh"] = {
            "task": "nexus.sh_quote_refresh_tick",
            "schedule": crontab(minute=25, hour="*/2"),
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
