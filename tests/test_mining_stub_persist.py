from unittest.mock import patch

import pytest

from src.Application.Services.mining_stub_persist import try_persist_stub_mined_product


def test_persist_off_by_default(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("NEXUS_MINING_STUB_PERSIST", raising=False)
    out = try_persist_stub_mined_product(
        source="x", name="n", external_url="https://e"
    )
    assert out["stub_persist"] == "off"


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
        )
    assert out["stub_persist"] == "skipped"
    assert out["stub_persist_reason"] == "dedup_window"
