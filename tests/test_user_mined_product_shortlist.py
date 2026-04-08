"""Favoritos por utilizador em produtos da vitrine minerada (user_mined_product_shortlist)."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.Infrastructure.Persistence.database import Base
from src.Infrastructure.Persistence.models import Product, UserMinedProductShortlist
from src.Infrastructure.Persistence.repositories import ProductRepository


@pytest.fixture
def mem_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        yield db
    finally:
        db.close()


def test_set_and_clear_mined_shortlist(mem_session):
    p = Product(name="vitrine", cost_usd=9.0, user_id=None, source="marketplace_spy")
    mem_session.add(p)
    mem_session.commit()
    mem_session.refresh(p)
    r = ProductRepository(mem_session)
    ts = r.set_mined_product_shortlist("u-tenant", p.id, in_shortlist=True)
    assert ts is not None
    m = r.get_mined_shortlist_timestamps_for_user("u-tenant", [p.id])
    assert m[p.id] is not None
    r.set_mined_product_shortlist("u-tenant", p.id, in_shortlist=False)
    assert r.get_mined_shortlist_timestamps_for_user("u-tenant", [p.id]) == {}


def test_shortlist_only_unions_manual_and_mined(mem_session):
    """Meus produtos: manuais com seller_shortlist_at + vitrine com linha na junction."""
    from datetime import datetime, timezone

    t0 = datetime(2025, 1, 2, tzinfo=timezone.utc)
    manual = Product(
        name="manual",
        cost_usd=1.0,
        user_id="u1",
        source=None,
        seller_shortlist_at=t0,
    )
    mined = Product(name="mined", cost_usd=2.0, user_id=None, source="spy")
    mem_session.add_all([manual, mined])
    mem_session.commit()
    mem_session.refresh(manual)
    mem_session.refresh(mined)
    mem_session.add(
        UserMinedProductShortlist(
            user_id="u1",
            product_id=mined.id,
            created_at=datetime(2025, 1, 3, tzinfo=timezone.utc),
        )
    )
    mem_session.commit()

    r = ProductRepository(mem_session)
    rows = r.list_all(user_id="u1", shortlist_only=True, limit=20)
    ids = {x.id for x in rows}
    assert manual.id in ids
    assert mined.id in ids
