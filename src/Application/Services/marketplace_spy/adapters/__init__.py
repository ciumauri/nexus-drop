"""Parsers por marketplace — um módulo por canal."""

from src.Application.Services.marketplace_spy.adapters.amazon_br import (
    collect_amazon_br_candidates_from_html,
)

__all__ = ["collect_amazon_br_candidates_from_html"]
