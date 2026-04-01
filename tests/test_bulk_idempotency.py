"""Fingerprints e chave Idempotency-Key para bulk assíncrono."""

from src.Infrastructure.bulk_idempotency import (
    campaign_bulk_fingerprint,
    normalize_idempotency_key,
    publish_bulk_fingerprint,
)


def test_normalize_idempotency_key_accepts_uuid_like():
    assert normalize_idempotency_key("a1b2c3d4-e5f6-7890-abcd-ef1234567890") is not None


def test_normalize_idempotency_key_rejects_empty_and_long():
    assert normalize_idempotency_key(None) is None
    assert normalize_idempotency_key("") is None
    assert normalize_idempotency_key(" " * 200) is None


def test_normalize_idempotency_key_rejects_special_chars():
    assert normalize_idempotency_key("key with spaces") is None
    assert normalize_idempotency_key("a@b") is None


def test_campaign_fingerprint_stable_order():
    a = campaign_bulk_fingerprint("u1", [3, 1, 2], ["meli", "MELI"], True)
    b = campaign_bulk_fingerprint("u1", [2, 3, 1], ["MELI", "meli"], True)
    assert a == b


def test_campaign_fingerprint_differs_by_publish():
    a = campaign_bulk_fingerprint("u1", [1], ["MELI"], True)
    b = campaign_bulk_fingerprint("u1", [1], ["MELI"], False)
    assert a != b


def test_publish_fingerprint_stable():
    a = publish_bulk_fingerprint("u1", [10, 5], ["MELI"])
    b = publish_bulk_fingerprint("u1", [5, 10], ["meli"])
    assert a == b
