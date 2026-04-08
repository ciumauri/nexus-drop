"""Proxy opcional para mineração Playwright (variáveis de ambiente — não commits com segredos).

O GET do ML (urllib) usa o mesmo URL que Playwright. Se o proxy exigir autenticação,
use credenciais no URL (senão o túnel HTTPS responde 407), por exemplo:
``http://utilizador:password@host:porta`` em ``CUSTOM_PROXIES`` / ``NEXUS_MINING_PROXY_LIST``.
"""

from __future__ import annotations

import os
import random
from typing import Any, Dict, List, Optional
from urllib.parse import unquote, urlparse


def _proxy_urls_from_env() -> List[str]:
    raw = (os.getenv("CUSTOM_PROXIES") or os.getenv("NEXUS_MINING_PROXY_LIST") or "").strip()
    return [u.strip() for u in raw.split(",") if u.strip()]


def mining_proxy_enabled() -> bool:
    v = (os.getenv("ENABLE_PROXY") or os.getenv("NEXUS_MINING_PROXY_ENABLED") or "").strip().lower()
    return v in ("1", "true", "yes", "on")


def pick_http_proxy_url_for_urllib() -> Optional[str]:
    """URL completo (incl. ``user:pass@`` se existir) para ``urllib.request.ProxyHandler``."""
    if not mining_proxy_enabled():
        return None
    urls = _proxy_urls_from_env()
    return random.choice(urls) if urls else None


def pick_playwright_proxy() -> Optional[Dict[str, Any]]:
    """
    Devolve dict compatível com `browser.new_context(proxy=...)` / `chromium.launch(proxy=...)`.
    Escolhe um URL aleatório da lista (rotação simples entre ticks/canais).
    """
    if not mining_proxy_enabled():
        return None
    urls = _proxy_urls_from_env()
    if not urls:
        return None
    u = random.choice(urls)
    parsed = urlparse(u)
    if not parsed.hostname:
        return None
    scheme = (parsed.scheme or "http").lower()
    port = parsed.port
    if port is None:
        port = 443 if scheme == "https" else 80
    server = f"{scheme}://{parsed.hostname}:{port}"
    cfg: Dict[str, Any] = {"server": server}
    if parsed.username:
        cfg["username"] = unquote(parsed.username)
    if parsed.password:
        cfg["password"] = unquote(parsed.password)
    return cfg
