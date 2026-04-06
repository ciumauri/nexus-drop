"""Coleta de candidatos via Playwright (Chromium) — um browser por tick."""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Set
from urllib.parse import quote_plus

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate
from src.Application.Services.marketplace_spy.mining_page_parse import (
    candidates_from_magalu_walk,
    magalu_next_from_html,
    magalu_walk_legacy,
    parse_amazon_search_asin_html,
    parse_magalu_next_products,
    parse_meli_lista_html,
    parse_shopee_search_html,
)
from src.Infrastructure.Config.runtime_settings import get_runtime_int, get_runtime_str

logger = logging.getLogger(__name__)

_DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


def _limit() -> int:
    return max(3, min(30, get_runtime_int("NEXUS_SPY_ITEMS_PER_CHANNEL", 8)))


def _timeout_ms() -> int:
    return max(10_000, min(120_000, get_runtime_int("NEXUS_SPY_HTTP_TIMEOUT_SEC", 45) * 1000))


def _meli_list_slug() -> str:
    q = get_runtime_str("NEXUS_SPY_MELI_QUERY", "celular").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", q).strip("-")
    return s or "celular"


def _new_context(browser: Any) -> Any:
    return browser.new_context(
        user_agent=_DEFAULT_UA,
        locale="pt-BR",
        viewport={"width": 1280, "height": 800},
    )


def _collect_meli(browser: Any, lim: int, timeout_ms: int) -> List[MarketplaceTrendCandidate]:
    lista_url = get_runtime_str("NEXUS_SPY_MELI_LISTA_URL", "").strip()
    if not lista_url:
        lista_url = f"https://lista.mercadolivre.com.br/{_meli_list_slug()}"
    ctx = _new_context(browser)
    page = ctx.new_page()
    try:
        page.goto(lista_url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(2500)
        html = page.content()
        got = parse_meli_lista_html(html, limit=lim)
        if got:
            logger.info("playwright meli_br: lista devolveu %s candidatos", len(got))
        return got
    except Exception as e:
        logger.warning("playwright meli_br: %s", e)
        return []
    finally:
        ctx.close()


def _collect_shopee(browser: Any, lim: int, timeout_ms: int) -> List[MarketplaceTrendCandidate]:
    kw = get_runtime_str("NEXUS_SPY_SHOPEE_QUERY", "fone bluetooth").strip() or "fone bluetooth"
    url = f"https://shopee.com.br/search?keyword={quote_plus(kw)}"
    ctx = _new_context(browser)
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(4000)
        html = page.content()
        return parse_shopee_search_html(html, limit=lim)
    except Exception as e:
        logger.warning("playwright shopee_br: %s", e)
        return []
    finally:
        ctx.close()


def _collect_amazon(browser: Any, lim: int, timeout_ms: int) -> List[MarketplaceTrendCandidate]:
    q = get_runtime_str("NEXUS_SPY_AMAZON_QUERY", "fone bluetooth").strip() or "fone bluetooth"
    url = f"https://www.amazon.com.br/s?k={quote_plus(q)}"
    ctx = _new_context(browser)
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(2000)
        html = page.content()
        return parse_amazon_search_asin_html(html, limit=lim)
    except Exception as e:
        logger.warning("playwright amazon_com_br: %s", e)
        return []
    finally:
        ctx.close()


def _collect_magalu(browser: Any, lim: int, timeout_ms: int) -> List[MarketplaceTrendCandidate]:
    q = get_runtime_str("NEXUS_SPY_MAGALU_QUERY", "fone bluetooth").strip() or "fone bluetooth"
    url = f"https://www.magazineluiza.com.br/busca/{quote_plus(q)}"
    ctx = _new_context(browser)
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(2500)
        html = page.content()
        nx = magalu_next_from_html(html)
        if not nx:
            return []
        direct = parse_magalu_next_products(nx, limit=lim)
        if direct:
            return direct
        raw_list = magalu_walk_legacy(nx)
        return candidates_from_magalu_walk(raw_list, limit=lim)
    except Exception as e:
        logger.warning("playwright magalu_br: %s", e)
        return []
    finally:
        ctx.close()


_COLLECTORS = {
    "meli_br": _collect_meli,
    "shopee_br": _collect_shopee,
    "amazon_com_br": _collect_amazon,
    "magalu_br": _collect_magalu,
}


def collect_all_channels_playwright(channel_ids: Set[str]) -> Dict[str, List[MarketplaceTrendCandidate]]:
    """Abre um Chromium e percorre só os canais pedidos."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        logger.error("playwright não está instalado; instala o pacote e corre playwright install chromium")
        return {pid: [] for pid in channel_ids}

    lim = _limit()
    timeout_ms = _timeout_ms()
    out: Dict[str, List[MarketplaceTrendCandidate]] = {pid: [] for pid in channel_ids}

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        )
        try:
            for pid in sorted(channel_ids):
                fn = _COLLECTORS.get(pid)
                if fn is None:
                    continue
                try:
                    out[pid] = fn(browser, lim, timeout_ms)
                except Exception:
                    logger.exception("playwright falhou channel=%s", pid)
                    out[pid] = []
        finally:
            browser.close()

    return out
