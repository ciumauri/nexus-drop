import pytest
from pydantic import ValidationError

from src.Application.Schemas.mined_product import MinedProductDraft


def test_mined_product_draft_ok():
    m = MinedProductDraft(
        name="Item",
        cost_usd=9.99,
        source="aliexpress_hot",
        external_url="https://example.com/p/1",
    )
    assert m.source == "aliexpress_hot"


def test_mined_product_draft_rejects_bad_cost():
    with pytest.raises(ValidationError):
        MinedProductDraft(name="x", cost_usd=0, source="s")
