"""AM-4 / AL-4: actividade após gravar `cognitive_selection` (não-cache)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.Application.Services.product_cognitive_service import score_product_cognitive


@pytest.fixture
def fake_selection():
    m = MagicMock()
    m.pecado_primario = "INVEJA"
    m.justificativa = "sinais"
    m.temperatura_copy = 0.42
    return m


def test_score_product_logs_activity(monkeypatch: pytest.MonkeyPatch, fake_selection):
    recorded: list[tuple] = []

    def cap(*args, **kwargs):
        recorded.append((args, kwargs))
        return True

    monkeypatch.setattr(
        "src.Application.Services.product_cognitive_service.log_nexus_activity",
        cap,
    )

    prod = MagicMock()
    prod.id = 42
    prod.user_id = "user-1"
    prod.name = "Gadget"
    prod.cognitive_selection = None
    prod.aliexpress_url = "https://ali.example/x"
    prod.external_url = None

    pr_inst = MagicMock()
    pr_inst.get_by_id.return_value = prod
    pr_inst.update.return_value = prod

    fake_db = MagicMock()
    qm = MagicMock()
    fake_db.query.return_value = qm
    qm.filter.return_value = qm
    qm.update.return_value = None

    monkeypatch.setattr(
        "src.Infrastructure.Persistence.database.SessionLocal",
        lambda: fake_db,
    )

    sel = MagicMock()
    sel.model_name = "stub"
    sel.select.return_value = (fake_selection, False)

    payload = {
        "pecado_primario": "INVEJA",
        "justificativa": "sinais",
        "temperatura_copy": 0.42,
        "selector_model": "stub",
        "selector_llm": False,
    }

    with patch(
        "src.Infrastructure.Persistence.repositories.ProductRepository",
        lambda _db: pr_inst,
    ), patch(
        "src.Application.Services.product_cognitive_service.cognitive_selection_record",
        return_value=payload,
    ):
        out = score_product_cognitive(
            product_id=42,
            user_id="user-1",
            selector=sel,
            force=False,
        )

    assert out["cached"] is False
    assert len(recorded) == 1
    args, _kw = recorded[0]
    assert args[0] == "user-1"
    assert "INVEJA" in args[1]
    assert args[2] == "success"
    assert args[3].get("source") == "product/cognitive-score"
    assert args[3].get("product_id") == 42
    fake_db.commit.assert_called_once()


def test_score_product_skips_log_when_cached(monkeypatch: pytest.MonkeyPatch):
    recorded: list[int] = []
    monkeypatch.setattr(
        "src.Application.Services.product_cognitive_service.log_nexus_activity",
        lambda *a, **k: recorded.append(1) or True,
    )
    prod = MagicMock()
    prod.user_id = "user-1"
    prod.cognitive_selection = {"pecado_primario": "SOBERBA"}

    pr_inst = MagicMock()
    pr_inst.get_by_id.return_value = prod

    fake_db = MagicMock()
    monkeypatch.setattr(
        "src.Infrastructure.Persistence.database.SessionLocal",
        lambda: fake_db,
    )
    sel = MagicMock()

    with patch("src.Infrastructure.Persistence.repositories.ProductRepository", lambda _db: pr_inst):
        out = score_product_cognitive(product_id=1, user_id="user-1", selector=sel, force=False)

    assert out["cached"] is True
    assert recorded == []
