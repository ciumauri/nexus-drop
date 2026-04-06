"""Retrocompatível: reexporta `mining_persist`."""

from src.Application.Services.mining_persist import (
    try_persist_mined_product,
    try_persist_stub_mined_product,
)

__all__ = ["try_persist_mined_product", "try_persist_stub_mined_product"]
