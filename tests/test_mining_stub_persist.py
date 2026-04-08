from unittest.mock import patch

import pytest

from src.Application.Services.mining_persist import try_persist_mined_product
from src.Application.Services.mining_stub_persist import try_persist_stub_mined_product
from src.Infrastructure.Config.runtime_settings import invalidate_runtime_settings_cache


def test_persist_public_pool_by_default(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MINING_STUB_PERSIST", raising=False)
    monkeypatch.delenv("NEXUS_MINING_PRIVATE_ASSIGN_ONLY", raising=False)

    class FakeSession:
        def __init__(self):
            self.products: list = []

        def query(self, model):
            return self

        def filter(self, *a, **kw):
            return self

        def first(self):
            return None

        def add(self, obj):
            self.products.append(obj)

        def flush(self):
            for i, o in enumerate(self.products):
                if getattr(o, "id", None) is None:
                    o.id = 801 + i

        def commit(self):
            pass

        def refresh(self, obj):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    fake = FakeSession()
    with patch("src.Infrastructure.Persistence.database.SessionLocal", return_value=fake):
        out = try_persist_stub_mined_product(
            source="x", name="n", external_url="https://e", listing_brl=19.9
        )
    assert out["stub_persist"] == "inserted"
    assert fake.products[0].user_id is None
    assert "stub_opportunity_id" not in out


def test_persist_skips_without_user_id(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MINING_STUB_PERSIST", "1")
    monkeypatch.delenv("NEXUS_MINING_STUB_USER_ID", raising=False)
    out = try_persist_stub_mined_product(
        source="x", name="n", external_url="https://e"
    )
    assert out["stub_persist"] == "skipped"
    assert out["stub_persist_reason"] == "missing_user_id"


def test_persist_inserts_when_no_recent_row(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MINING_STUB_PERSIST", "1")
    monkeypatch.setenv("NEXUS_MINING_STUB_USER_ID", "user-test-uuid")

    class FakeSession:
        def __init__(self):
            self._stack = []

        def query(self, model):
            return self

        def filter(self, *a, **kw):
            return self

        def first(self):
            return None

        def add(self, obj):
            self._stack.append(obj)

        def flush(self):
            for i, o in enumerate(self._stack):
                if getattr(o, "id", None) is None:
                    o.id = 501 + i

        def commit(self):
            pass

        def refresh(self, obj):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    with patch(
        "src.Infrastructure.Persistence.database.SessionLocal",
        return_value=FakeSession(),
    ):
        out = try_persist_stub_mined_product(
            source="aliexpress_stub",
            name="n",
            external_url="https://e",
            cost_usd=8.5,
        )
    assert out["stub_persist"] == "inserted"
    assert out["stub_product_id"] == 501
    assert out["stub_opportunity_id"] == 502


def test_persist_dedup_when_recent_exists(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("NEXUS_MINING_STUB_PERSIST", "1")
    monkeypatch.setenv("NEXUS_MINING_STUB_USER_ID", "user-test-uuid")

    class FakeSession:
        def query(self, model):
            return self

        def filter(self, *a, **kw):
            return self

        def first(self):
            return type("Row", (), {"id": 1})()

        def add(self, obj):
            raise AssertionError("não deve inserir")

        def commit(self):
            pass

        def refresh(self, obj):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    with patch(
        "src.Infrastructure.Persistence.database.SessionLocal",
        return_value=FakeSession(),
    ):
        out = try_persist_stub_mined_product(
            source="aliexpress_stub",
            name="n",
            external_url="https://e",
            cost_usd=8.5,
        )
    assert out["stub_persist"] == "skipped"
    assert out["stub_persist_reason"] == "dedup_window"


def test_persist_public_pool_ignores_requester_uuid(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MINING_ASSIGN_USER_ID", raising=False)
    monkeypatch.delenv("NEXUS_MINING_STUB_PERSIST", raising=False)
    monkeypatch.delenv("NEXUS_MINING_PRIVATE_ASSIGN_ONLY", raising=False)
    uid = "aaaaaaaa-bbbb-4ccc-dddd-eeeeeeeeeeee"

    class FakeSession:
        def __init__(self):
            self.products: list = []

        def query(self, model):
            return self

        def filter(self, *a, **kw):
            return self

        def first(self):
            return None

        def add(self, obj):
            self.products.append(obj)

        def flush(self):
            for i, o in enumerate(self.products):
                if getattr(o, "id", None) is None:
                    o.id = 701 + i

        def commit(self):
            pass

        def refresh(self, obj):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    fake = FakeSession()
    with patch("src.Infrastructure.Persistence.database.SessionLocal", return_value=fake):
        out = try_persist_mined_product(
            source="spy_test",
            name="n",
            external_url="https://example.com/p",
            listing_brl=42.0,
            requester_user_id=uid,
        )
    assert out["mining_persist"] == "inserted"
    assert fake.products[0].user_id is None


def test_stub_invalid_host_skipped_without_stub_persist(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MINING_STUB_PERSIST", raising=False)
    invalidate_runtime_settings_cache()
    out = try_persist_mined_product(
        source="spy_x",
        name="demo",
        external_url="https://stub.nexus-drop.invalid/foo",
    )
    assert out["mining_persist"] == "skipped"
    assert out["stub_persist"] == "skipped"
    assert out["stub_persist_reason"] == "stub_listing_url"
    assert "mining_persist_hint" in out


def test_persist_skips_without_any_price(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MINING_STUB_PERSIST", raising=False)
    monkeypatch.delenv("NEXUS_MINING_PRIVATE_ASSIGN_ONLY", raising=False)
    out = try_persist_mined_product(
        source="spy_x",
        name="sem preço",
        external_url="https://example.com/p",
    )
    assert out["mining_persist"] == "skipped"
    assert out["stub_persist_reason"] == "missing_price"
