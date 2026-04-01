"""Regressão: modelos ORM registados no mesmo Base que init_db / Alembic."""

from src.Infrastructure.Persistence.database import Base
from src.Infrastructure.Persistence import models  # noqa: F401


def test_base_metadata_includes_core_tables():
    names = {t.name for t in Base.metadata.sorted_tables}
    assert "products" in names
    assert "campaigns" in names
    assert "publications" in names
    assert "exchange_rates" in names
    assert "api_keys" in names
