"""Coleta de candidatos via Playwright (Chromium) — um browser por tick."""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Set
from urllib.parse import quote_plus

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate
from src.Application.Services.marketplace_spy.mining_proxy import mining_proxy_enabled, pick_playwright_proxy
from src.Application.Services.marketplace_spy.mining_page_parse import (
    candidates_from_magalu_walk,
    candidates_from_shopee_hrefs,
    candidates_from_shopee_search_items_json,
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
    return max(3, min(30, get_runtime_int("NEXUS_SPY_ITEMS_PER_CHANNEL", 25)))


def _timeout_ms() -> int:
    return max(10_000, min(120_000, get_runtime_int("NEXUS_SPY_HTTP_TIMEOUT_SEC", 45) * 1000))


def _meli_list_slug() -> str:
    """Slug do segmento de URL lista.mercadolivre.com.br/{slug}/mais-vendidos."""
    q = get_runtime_str("NEXUS_SPY_MELI_QUERY", "celulares-telefones").strip().lower()
    s = re.sub(r"[^a-z0-9-]+", "-", q).strip("-")
    return s or "celulares-telefones"


def _new_context(browser: Any, **extra: Any) -> Any:
    kwargs: Dict[str, Any] = {
        "user_agent": _DEFAULT_UA,
        "locale": "pt-BR",
        "viewport": {"width": 1280, "height": 800},
    }
    kwargs.update(extra)
    pxy = pick_playwright_proxy()
    if pxy:
        kwargs["proxy"] = pxy
        logger.debug("playwright: contexto com proxy %s", pxy.get("server"))
    return browser.new_context(**kwargs)


def _collect_meli(browser: Any, lim: int, timeout_ms: int) -> List[MarketplaceTrendCandidate]:
    lista_url = get_runtime_str("NEXUS_SPY_MELI_LISTA_URL", "").strip()
    if not lista_url:
        lista_url = f"https://lista.mercadolivre.com.br/{_meli_list_slug()}/mais-vendidos"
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
    kw = get_runtime_str("NEXUS_SPY_SHOPEE_QUERY", "").strip() or "celular"
    url = f"https://shopee.com.br/search?keyword={quote_plus(kw)}&sortBy=sales"
    ctx = _new_context(
        browser,
        viewport={"width": 1280, "height": 900},
        extra_http_headers={
            "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8",
            "Referer": "https://shopee.com.br/",
        },
    )
    page = ctx.new_page()
    api_bodies: List[Dict[str, Any]] = []

    def _on_response(response: Any) -> None:
        try:
            if response.status != 200:
                return
            if "shopee.com.br" not in response.url:
                return
            try:
                j = response.json()
            except Exception:
                return
            if not isinstance(j, dict):
                return
            items = j.get("items")
            if items is None:
                items = (j.get("data") or {}).get("items")
            if not isinstance(items, list) or not items:
                return
            if not isinstance(items[0], dict):
                return
            if "item_basic" not in items[0] and "itemid" not in items[0] and "item_id" not in items[0]:
                return
            api_bodies.append(j)
        except Exception:
            pass

    try:
        page.on("response", _on_response)
        page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(2500)
        sel_timeout = min(28000, max(8000, int(timeout_ms * 0.55)))
        try:
            page.wait_for_selector('a[href*="-i."]', timeout=sel_timeout)
        except Exception:
            logger.info("playwright shopee_br: links -i. ainda não visíveis; tenta XHR + scroll")
        for _ in range(5):
            page.evaluate("window.scrollBy(0, 1600)")
            page.wait_for_timeout(800)
        page.wait_for_timeout(2000)

        for body in api_bodies:
            got = candidates_from_shopee_search_items_json(body, lim)
            if got:
                logger.info("playwright shopee_br: API search_items devolveu %s candidatos", len(got))
                return got

        hrefs = page.evaluate(
            """() => {
                const s = new Set();
                for (const a of document.querySelectorAll('a[href*="-i."]')) {
                  try { s.add(new URL(a.href).href.split('#')[0]); } catch (e) {}
                }
                return [...s];
            }"""
        )
        got = []
        if isinstance(hrefs, list) and hrefs:
            got = candidates_from_shopee_hrefs(hrefs, limit=lim)
        if got:
            logger.info("playwright shopee_br: DOM devolveu %s candidatos", len(got))
            return got
        html = page.content()
        got = parse_shopee_search_html(html, limit=lim)
        if got:
            logger.info("playwright shopee_br: parse HTML devolveu %s candidatos", len(got))
            return got

        try:
            r_api = page.context.request.get(
                "https://shopee.com.br/api/v4/search/search_items",
                params={
                    "by": "sales",
                    "keyword": kw,
                    "limit": str(lim),
                    "newest": "0",
                    "page_type": "search",
                    "scenario": "PAGE_GLOBAL_SEARCH",
                },
                headers={
                    "Referer": url,
                    "x-requested-with": "XMLHttpRequest",
                    "Accept": "application/json",
                },
                timeout=timeout_ms,
            )
            if r_api.ok:
                got2 = candidates_from_shopee_search_items_json(r_api.json(), lim)
                if got2:
                    logger.info("playwright shopee_br: GET search_items (cookies do contexto) → %s", len(got2))
                    return got2
        except Exception as e:
            logger.info("playwright shopee_br: fallback API request: %s", e)

        logger.warning(
            "playwright shopee_br: 0 candidatos — Shopee bloqueia muitos IPs/servidores; "
            "tenta rede residencial ou ignora o canal."
        )
        return []
    except Exception as e:
        logger.warning("playwright shopee_br: %s", e)
        return []
    finally:
        ctx.close()


def _collect_amazon(browser: Any, lim: int, timeout_ms: int) -> List[MarketplaceTrendCandidate]:
    custom = get_runtime_str("NEXUS_SPY_AMAZON_URL", "").strip()
    q = get_runtime_str("NEXUS_SPY_AMAZON_QUERY", "").strip()
    if custom:
        url = custom
    elif q:
        url = f"https://www.amazon.com.br/s?k={quote_plus(q)}&s=exact-aware-popularity-rank"
    else:
        url = "https://www.amazon.com.br/gp/bestsellers/"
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
    custom = get_runtime_str("NEXUS_SPY_MAGALU_URL", "").strip()
    q = get_runtime_str("NEXUS_SPY_MAGALU_QUERY", "").strip()
    if custom:
        url = custom
    elif q:
        url = f"https://www.magazineluiza.com.br/busca/{quote_plus(q)}"
    else:
        url = "https://www.magazineluiza.com.br/mais-vendidos/"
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
        if mining_proxy_enabled():
            logger.info("playwright: ENABLE_PROXY ativo — contextos usam proxy de CUSTOM_PROXIES")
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
