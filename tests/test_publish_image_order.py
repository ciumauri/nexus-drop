"""IMG-3 — ordem de imagens no publish (capa + generated_images)."""

from __future__ import annotations

from src.Application.Services.bulk_campaign_service import _ordered_publish_image_urls


def test_cover_sin_first_then_others_then_aliexpress():
    product = {
        "name": "P",
        "cost_usd": 10.0,
        "aliexpress_url": "https://ali.example/main.jpg",
    }
    generated = {
        "GULA": {"url": "https://cdn.example/g.png"},
        "INVEJA": {"url": "https://cdn.example/i.png"},
    }
    strategy = {"cover_image_sin": "INVEJA"}
    urls = _ordered_publish_image_urls(product, generated, strategy)
    assert urls[0] == "https://cdn.example/i.png"
    assert urls[1] == "https://cdn.example/g.png"
    assert "https://ali.example/main.jpg" in urls


def test_no_generated_fallback_aliexpress():
    product = {
        "name": "P",
        "cost_usd": 1.0,
        "aliexpress_url": "https://ali.example/x.jpg",
    }
    urls = _ordered_publish_image_urls(product, None, {})
    assert urls == ["https://ali.example/x.jpg"]


def test_unknown_cover_sin_still_emits_all_generated_urls():
    product = {"name": "P", "cost_usd": 1.0, "aliexpress_url": "https://ali/z.jpg"}
    generated = {"A": {"url": "https://a.png"}, "B": {"url": "https://b.png"}}
    urls = _ordered_publish_image_urls(product, generated, {"cover_image_sin": "NOSUCH"})
    assert set(urls) >= {"https://a.png", "https://b.png", "https://ali/z.jpg"}
