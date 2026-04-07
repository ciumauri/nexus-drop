"""Coleta de candidatos via Playwright (Chromium) — um browser por tick."""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Set
from urllib.parse import quote_plus, urlparse

from src.Application.Schemas.reverse_mining import MarketplaceTrendCandidate
from src.Application.Services.marketplace_spy.mining_proxy import mining_proxy_enabled, pick_playwright_proxy
from src.Application.Services.marketplace_spy.adapters import (
    collect_amazon_br_candidates_from_html,
    candidates_from_magalu_walk,
    candidates_from_shopee_dom_rows,
    candidates_from_shopee_hrefs,
    candidates_from_shopee_search_items_json,
    magalu_next_from_html,
    magalu_walk_legacy,
    parse_magalu_next_any_products,
    parse_magalu_product_links_html,
    parse_meli_lista_html,
    parse_shopee_search_html,
)
from src.Infrastructure.Config.runtime_settings import get_runtime_int, get_runtime_str

logger = logging.getLogger(__name__)

_DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

# Fallback DOM alinhado a scrapers Puppeteer (preço R$ → ancestral → <a> com -i.shopid.itemid).
_SHOPEE_DOM_CARD_EVAL = r"""
async () => {
  const results = [];
  const priceEls = Array.from(document.querySelectorAll("*")).filter(
    (el) => el.textContent && el.textContent.includes("R$") && el.textContent.length < 24
  );
  const cards = new Set();
  for (const priceEl of priceEls) {
    let current = priceEl.parentElement;
    for (let i = 0; i < 6; i++) {
      if (!current) break;
      if (current.tagName === "A" || current.querySelector("a")) {
        cards.add(current);
        if (current.tagName === "A") break;
      }
      current = current.parentElement;
    }
  }
  const seenHref = new Set();
  for (const card of cards) {
    const anchor = (card.tagName === "A" ? card : card.querySelector("a"));
    if (!anchor || !anchor.href) continue;
    if (!/-i\.\d+\.\d+/.test(anchor.href)) continue;
    const clean = anchor.href.split("?")[0].split("#")[0];
    if (seenHref.has(clean)) continue;
    seenHref.add(clean);
    const img = card.querySelector("img");
    const text = card.textContent || "";
    const pm = text.match(/R\$\s*([\d.]+,\d{2})/);
    const priceText = pm ? pm[1].replace(/\./g, "").replace(",", ".") : "0";
    const price = parseFloat(priceText);
    const nameEl = card.querySelector('div[data-sqe="name"]');
    const title =
      (img && img.alt && img.alt.trim()) ||
      (nameEl && nameEl.textContent && nameEl.textContent.trim()) ||
      "Produto sem título";
    const ratingNext = card.querySelector('div[data-sqe="rating"] + div');
    const salesVolume =
      (ratingNext && ratingNext.textContent && ratingNext.textContent.trim()) ||
      ((text.match(/(\d+[kK]?)\s+vendidos/) || [])[1] || "");
    if (price > 0) {
      results.push({
        title,
        price,
        permalink: clean,
        thumbnail: img ? img.src : "",
        salesVolume,
      });
    }
  }
  return results;
}
"""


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
        "viewport": {"width": 1366, "height": 768},
    }
    kwargs.update(extra)
    pxy = pick_playwright_proxy()
    if pxy:
        kwargs["proxy"] = pxy
        logger.debug("playwright: contexto com proxy %s", pxy.get("server"))
    return browser.new_context(**kwargs)


def _meli_list_urls_to_try() -> List[str]:
    """Ordem: override → páginas nacionais «mais vendidos» → slug configurável → lista categoria."""
    custom = get_runtime_str("NEXUS_SPY_MELI_LISTA_URL", "").strip()
    if custom:
        return [custom]
    slug = _meli_list_slug()
    return [
        f"https://lista.mercadolivre.com.br/{slug}_NoIndex_True",
        "https://lista.mercadolivre.com.br/produtos-mais-vendidos",
        "https://www.mercadolivre.com.br/mais-vendidos",
        f"https://lista.mercadolivre.com.br/{slug}/mais-vendidos",
        f"https://lista.mercadolivre.com.br/{slug}",
    ]


def _meli_dismiss_cookies(page: Any) -> None:
    """Banner nordic: ``data-testid`` ou classe do botão «Aceitar cookies»."""
    for sel in (
        '[data-testid="action:understood-button"]',
        '[data-testid="action:key-accept"]',
        "button.cookie-consent-banner-opt-out__action--key-accept",
    ):
        try:
            loc = page.locator(sel).first
            if loc.is_visible(timeout=900):
                loc.click(timeout=3500)
                page.wait_for_timeout(600)
                return
        except Exception:
            continue


def _scroll_page_lazy(page: Any, steps: int = 5, pause_ms: int = 700) -> None:
    for _ in range(steps):
        try:
            page.evaluate("window.scrollBy(0, 1200)")
        except Exception:
            break
        page.wait_for_timeout(pause_ms)


def _collect_meli(browser: Any, lim: int, timeout_ms: int) -> List[MarketplaceTrendCandidate]:
    ctx = _new_context(browser)
    page = ctx.new_page()
    try:
        try:
            page.add_init_script(
                "try { Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); } catch (e) {}"
            )
        except Exception:
            pass
        for lista_url in _meli_list_urls_to_try():
            navigated = False
            for wait_until in ("load", "domcontentloaded"):
                try:
                    page.goto(lista_url, wait_until=wait_until, timeout=timeout_ms)
                    navigated = True
                    break
                except Exception as nav_e:
                    logger.info(
                        "playwright meli_br: goto %s wait=%s — %s",
                        lista_url[:88],
                        wait_until,
                        nav_e,
                    )
            if not navigated:
                continue
            page.wait_for_timeout(1200)
            try:
                page.wait_for_function(
                    r"""() => {
                      const h = document.documentElement.innerHTML || '';
                      return /\/p\/MLB\d+/i.test(h)
                        || /produto\.mercadolivre\.com\.br\/MLB-\d+/i.test(h);
                    }""",
                    timeout=min(22_000, max(7000, int(timeout_ms * 0.5))),
                )
            except Exception:
                pass
            page.wait_for_timeout(800)
            _meli_dismiss_cookies(page)
            try:
                page.wait_for_selector(
                    'a[href*="/p/MLB"], a[href*="MLB-"], a[href*="mercadolivre.com.br"]',
                    timeout=min(12000, max(4000, timeout_ms // 4)),
                )
            except Exception:
                pass
            try:
                page.wait_for_selector(".ui-search-layout__item", timeout=min(15000, timeout_ms // 3))
            except Exception:
                pass
            _scroll_page_lazy(page, steps=5, pause_ms=650)
            page.wait_for_timeout(1200)
            html = page.content()
            got = parse_meli_lista_html(html, limit=lim)
            if got:
                logger.info(
                    "playwright meli_br: %s candidatos (%s)",
                    len(got),
                    lista_url.split("?")[0][:72],
                )
                return got
            logger.info("playwright meli_br: 0 candidatos em %s — tenta URL seguinte", lista_url[:80])
        logger.warning("playwright meli_br: esgotadas URLs de lista; rever NEXUS_SPY_MELI_LISTA_URL ou slug")
        return []
    except Exception as e:
        logger.warning("playwright meli_br: %s", e)
        return []
    finally:
        ctx.close()


def _shopee_api_keyword(kw: str) -> str:
    t = (kw or "").strip() or "celular"
    parts = [p for p in re.split(r"[\s_-]+", t, maxsplit=4) if p]
    if not parts:
        return "Celular"
    return " ".join(p[:1].upper() + p[1:].lower() if len(p) > 1 else p.upper() for p in parts)


def _shopee_list_category_slug(kw: str) -> str:
    """Path tipo /list/Celular (como o site redireciona a busca no PC)."""
    t = (kw or "").strip() or "celular"
    bits = [b for b in re.split(r"[\s_-]+", t) if b]
    if not bits:
        return "Celular"
    return "-".join(b[:1].upper() + b[1:].lower() if len(b) > 1 else b.upper() for b in bits)


def _shopee_search_items_params(*, keyword: str, lim: int, by: str) -> Dict[str, str]:
    """Parâmetros alinhados ao XHR real (rede Shopee BR, `version=2`)."""
    return {
        "by": by,
        "keyword": keyword,
        "limit": str(max(lim, 30)),
        "newest": "0",
        "order": "desc",
        "page_type": "search",
        "scenario": "PAGE_GLOBAL_SEARCH",
        "skip_ads": "1",
        "source": "SRP",
        "version": "2",
    }


def _shopee_dismiss_overlays(page: Any) -> None:
    for label in (
        "Aceitar todos os cookies",
        "Accept All Cookies",
        "Aceitar",
    ):
        try:
            loc = page.get_by_role("button", name=re.compile(re.escape(label), re.I))
            if loc.count() > 0 and loc.first.is_visible(timeout=600):
                loc.first.click(timeout=2500)
                page.wait_for_timeout(600)
                return
        except Exception:
            continue


def _collect_shopee(browser: Any, lim: int, timeout_ms: int) -> List[MarketplaceTrendCandidate]:
    kw_raw = get_runtime_str("NEXUS_SPY_SHOPEE_QUERY", "").strip() or "celular"
    kw_api = _shopee_api_keyword(kw_raw)
    search_url = f"https://shopee.com.br/search?keyword={quote_plus(kw_raw)}"
    list_url = f"https://shopee.com.br/list/{_shopee_list_category_slug(kw_raw)}"
    ctx = _new_context(
        browser,
        viewport={"width": 1366, "height": 768},
        extra_http_headers={
            "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8",
            "Referer": "https://shopee.com.br/",
        },
    )
    page = ctx.new_page()
    try:
        page.add_init_script(
            "try { Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); } catch (e) {}"
        )
    except Exception:
        pass
    api_bodies: List[Dict[str, Any]] = []

    def _on_response(response: Any) -> None:
        try:
            if response.status != 200:
                return
            if "shopee.com.br" not in response.url:
                return
            if "/api/v4/search/search_items" not in response.url:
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
            api_bodies.append(j)
        except Exception:
            pass

    def _run_page_flow(nav_url: str, referer: str) -> List[MarketplaceTrendCandidate]:
        api_bodies.clear()
        page.goto(nav_url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(1200)
        try:
            page.wait_for_load_state("networkidle", timeout=min(35_000, timeout_ms))
        except Exception:
            pass
        _shopee_dismiss_overlays(page)
        if "buyer/login" in (page.url or ""):
            logger.info(
                "playwright shopee_br: página de login (URL) — sem grelha SRP; %s",
                nav_url[:70],
            )
        page.wait_for_timeout(1800)
        sel_timeout = min(28000, max(8000, int(timeout_ms * 0.55)))
        try:
            page.wait_for_selector('a[href*="-i."]', timeout=sel_timeout)
        except Exception:
            logger.info("playwright shopee_br: links -i. ainda não visíveis; tenta XHR + scroll")
        try:
            page.evaluate(
                """async () => {
                  const distance = 200;
                  const maxScroll = 4500;
                  let scrolled = 0;
                  while (scrolled < maxScroll) {
                    window.scrollBy(0, distance);
                    scrolled += distance;
                    await new Promise((r) => setTimeout(r, 80));
                    if (window.innerHeight + window.scrollY >= document.body.scrollHeight - 4) break;
                  }
                }"""
            )
        except Exception:
            for _ in range(5):
                try:
                    page.evaluate("window.scrollBy(0, 1600)")
                except Exception:
                    break
                page.wait_for_timeout(800)
        page.wait_for_timeout(1500)

        for body in api_bodies:
            got = candidates_from_shopee_search_items_json(body, lim)
            if got:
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
        if isinstance(hrefs, list) and hrefs:
            got = candidates_from_shopee_hrefs(hrefs, limit=lim)
            if got:
                return got
        html = page.content()
        got = parse_shopee_search_html(html, limit=lim)
        if got:
            return got

        try:
            rows = page.evaluate(_SHOPEE_DOM_CARD_EVAL)
            if isinstance(rows, list):
                got_dom = candidates_from_shopee_dom_rows(rows, limit=lim)
                if got_dom:
                    logger.info("playwright shopee_br: %s candidatos (DOM card eval)", len(got_dom))
                    return got_dom
        except Exception as e:
            logger.debug("playwright shopee_br: DOM card eval: %s", e)

        for by in ("sales", "relevancy"):
            try:
                r_api = page.context.request.get(
                    "https://shopee.com.br/api/v4/search/search_items",
                    params=_shopee_search_items_params(keyword=kw_api, lim=lim, by=by),
                    headers={
                        "Referer": referer,
                        "x-requested-with": "XMLHttpRequest",
                        "Accept": "application/json",
                    },
                    timeout=timeout_ms,
                )
                if r_api.ok:
                    got2 = candidates_from_shopee_search_items_json(r_api.json(), lim)
                    if got2:
                        logger.info(
                            "playwright shopee_br: GET search_items by=%s → %s candidatos",
                            by,
                            len(got2),
                        )
                        return got2
            except Exception as e:
                logger.info("playwright shopee_br: GET search_items by=%s: %s", by, e)
        return []

    try:
        page.on("response", _on_response)
        try:
            page.goto(
                "https://shopee.com.br/",
                wait_until="domcontentloaded",
                timeout=min(25_000, timeout_ms),
            )
            page.wait_for_timeout(2000)
            _shopee_dismiss_overlays(page)
        except Exception:
            logger.info("playwright shopee_br: warm-up homepage falhou (continua para busca)")

        for label, nav, ref in (
            ("search", search_url, search_url),
            ("list", list_url, list_url),
        ):
            try:
                got = _run_page_flow(nav, ref)
                if got:
                    logger.info("playwright shopee_br: %s candidatos (%s)", len(got), label)
                    return got
            except Exception as e:
                logger.info("playwright shopee_br: fluxo %s: %s", label, e)

        logger.warning(
            "playwright shopee_br: 0 candidatos — HTML sem links -i.*, XHR search_items sem items "
            "(ex. erro 90309999) ou fluxo terminou em /buyer/login; ambiente de automação diferente do browser."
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
        return collect_amazon_br_candidates_from_html(html, limit=lim)
    except Exception as e:
        logger.warning("playwright amazon_com_br: %s", e)
        return []
    finally:
        ctx.close()


def _magalu_urls_to_try() -> List[str]:
    custom = get_runtime_str("NEXUS_SPY_MAGALU_URL", "").strip()
    q = get_runtime_str("NEXUS_SPY_MAGALU_QUERY", "").strip()
    if custom:
        return [custom]
    fb = get_runtime_str("NEXUS_SPY_MAGALU_FALLBACK_QUERY", "").strip() or "celular"
    primary = q or fb
    urls: List[str] = [
        f"https://www.magazineluiza.com.br/busca/{quote_plus(primary)}",
    ]
    if q and fb.lower() != q.lower():
        urls.append(f"https://www.magazineluiza.com.br/busca/{quote_plus(fb)}")
    urls.append("https://www.magazineluiza.com.br/")
    urls.append("https://www.magazineluiza.com.br/mais-vendidos/")
    return urls


def _collect_magalu(browser: Any, lim: int, timeout_ms: int) -> List[MarketplaceTrendCandidate]:
    ctx = _new_context(browser)
    page = ctx.new_page()
    try:
        for url in _magalu_urls_to_try():
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            except Exception as nav_e:
                logger.info("playwright magalu_br: goto %s — %s", url[:80], nav_e)
                continue
            page.wait_for_timeout(1500)
            try:
                page.wait_for_selector("#__NEXT_DATA__", timeout=min(20_000, max(8000, timeout_ms // 2)))
            except Exception:
                pass
            _pu = urlparse(url)
            if _pu.netloc.endswith("magazineluiza.com.br") and _pu.path in ("", "/"):
                try:
                    page.wait_for_selector('a[href*="/p/"]', timeout=min(14_000, timeout_ms // 3))
                except Exception:
                    pass
            page.wait_for_timeout(1200)
            _scroll_page_lazy(page, steps=7, pause_ms=500)
            page.wait_for_timeout(1000)
            html = page.content()
            nx = magalu_next_from_html(html)
            if nx:
                got = parse_magalu_next_any_products(nx, limit=lim)
                if got:
                    logger.info(
                        "playwright magalu_br: %s candidatos (__NEXT_DATA__ %s)",
                        len(got),
                        url.split("?")[0][:64],
                    )
                    return got
                raw_list = magalu_walk_legacy(nx)
                got = candidates_from_magalu_walk(raw_list, limit=lim)
                if got:
                    logger.info(
                        "playwright magalu_br: %s candidatos (walk %s)",
                        len(got),
                        url.split("?")[0][:64],
                    )
                    return got
            got = parse_magalu_product_links_html(html, limit=lim)
            if got:
                logger.info(
                    "playwright magalu_br: %s candidatos (HTML %s)",
                    len(got),
                    url.split("?")[0][:64],
                )
                return got
            try:
                hrefs = page.evaluate(
                    """() => {
                      const s = new Set();
                      for (const a of document.querySelectorAll('a[href*="/p/"]')) {
                        try {
                          const u = new URL(a.href);
                          if (u.hostname === 'www.magazineluiza.com.br') {
                            s.add(u.origin + u.pathname.split('?')[0]);
                          }
                        } catch (e) {}
                      }
                      return [...s];
                    }"""
                )
                if isinstance(hrefs, list) and hrefs:
                    frag = "\n".join(f'<a href="{h}">' for h in hrefs)
                    got_dom = parse_magalu_product_links_html(frag, limit=lim)
                    if got_dom:
                        logger.info(
                            "playwright magalu_br: %s candidatos (DOM hrefs %s)",
                            len(got_dom),
                            url.split("?")[0][:56],
                        )
                        return got_dom
            except Exception:
                pass
            logger.info("playwright magalu_br: 0 em %s — tenta URL seguinte", url[:72])
        logger.warning("playwright magalu_br: esgotadas URLs (Magalu pode exigir outro URL em NEXUS_SPY_MAGALU_URL)")
        return []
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


def _playwright_channel_order(channel_ids: Set[str]) -> List[str]:
    """ML e Shopee antes de Amazon/Magalu: no mesmo browser, sites pesados podem atrasar ou
    endurecer respostas para o domínio seguinte; ordem alfabética não é requisito funcional."""
    preferred = ("meli_br", "shopee_br", "amazon_com_br", "magalu_br")
    out: List[str] = []
    for p in preferred:
        if p in channel_ids:
            out.append(p)
    for p in sorted(channel_ids):
        if p not in out:
            out.append(p)
    return out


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
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-blink-features=AutomationControlled",
            ],
        )
        try:
            for pid in _playwright_channel_order(channel_ids):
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
