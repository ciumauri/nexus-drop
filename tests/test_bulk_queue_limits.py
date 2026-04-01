"""Limites de fila / paralelismo bulk (BP-5 — verificação mínima sem carga externa)."""

import pytest
from pydantic import ValidationError
from unittest.mock import MagicMock

from src.Application.Services.bulk_campaign_service import (
    BULK_CONCURRENCY_CAP,
    BULK_MAX_ITEMS,
    bulk_parallel_max_workers,
    run_bulk_for_products,
)
from src.Application.Services.bulk_publish_service import run_publish_bulk_for_user
from src.main import BulkCampaignRequest, BulkPublishCampaignRequest


def test_bulk_parallel_max_workers_caps_at_eight(monkeypatch):
    monkeypatch.setenv("NEXUS_BULK_CONCURRENCY", "99")
    assert bulk_parallel_max_workers(100) == BULK_CONCURRENCY_CAP


def test_bulk_parallel_max_workers_never_below_one(monkeypatch):
    monkeypatch.setenv("NEXUS_BULK_CONCURRENCY", "0")
    assert bulk_parallel_max_workers(10) == 1


def test_bulk_parallel_max_workers_not_above_num_items(monkeypatch):
    monkeypatch.setenv("NEXUS_BULK_CONCURRENCY", "8")
    assert bulk_parallel_max_workers(2) == 2


def test_bulk_parallel_invalid_env_falls_back_to_three(monkeypatch):
    monkeypatch.setenv("NEXUS_BULK_CONCURRENCY", "not-a-number")
    assert bulk_parallel_max_workers(20) == 3


def test_pydantic_bulk_campaign_rejects_more_than_max_ids():
    too_many = list(range(BULK_MAX_ITEMS + 1))
    with pytest.raises(ValidationError):
        BulkCampaignRequest(product_ids=too_many, target_markets=["MELI"])


def test_pydantic_bulk_publish_rejects_more_than_max_ids():
    too_many = list(range(BULK_MAX_ITEMS + 1))
    with pytest.raises(ValidationError):
        BulkPublishCampaignRequest(campaign_ids=too_many, target_markets=["MELI"])


def test_run_publish_bulk_rejects_more_than_max_items():
    with pytest.raises(ValueError, match="No máximo"):
        run_publish_bulk_for_user(
            "user-1",
            list(range(BULK_MAX_ITEMS + 1)),
            ["MELI"],
            MagicMock(),
        )


def test_run_bulk_for_products_rejects_empty_ids():
    orch = MagicMock()
    pub = MagicMock()
    with pytest.raises(ValueError, match="vazio"):
        run_bulk_for_products(
            user_id="u1",
            product_ids=[],
            target_markets=["MELI"],
            publish=False,
            orchestrator=orch,
            publish_usecase=pub,
        )


def test_run_bulk_for_products_rejects_too_many_ids():
    orch = MagicMock()
    pub = MagicMock()
    with pytest.raises(ValueError, match="No máximo"):
        run_bulk_for_products(
            user_id="u1",
            product_ids=list(range(1, BULK_MAX_ITEMS + 2)),
            target_markets=["MELI"],
            publish=False,
            orchestrator=orch,
            publish_usecase=pub,
        )


def test_celery_bulk_tasks_time_limits_ordered():
    """soft_time_limit ≤ time_limit (evita jobs infinitos no worker; configurável por env)."""
    from src.Infrastructure.celery_tasks import campaign_bulk_task, publish_bulk_task

    assert 0 < campaign_bulk_task.soft_time_limit <= campaign_bulk_task.time_limit
    assert 0 < publish_bulk_task.soft_time_limit <= publish_bulk_task.time_limit
