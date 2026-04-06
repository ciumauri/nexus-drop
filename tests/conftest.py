"""Fixtures globais: testes sem chamadas reais a APIs (chaves via ambiente)."""

import pytest


@pytest.fixture(autouse=True)
def _clear_llm_env(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)


@pytest.fixture(autouse=True)
def _marketplace_spy_stub_mode(monkeypatch):
    """Evita HTTP externo nos testes; providers usam stubs determinísticos."""
    monkeypatch.setenv("NEXUS_MARKETPLACE_SPY_MODE", "stub")


@pytest.fixture(autouse=True)
def _runtime_settings_tests_ignore_db_table(monkeypatch):
    """Evita que linhas reais em `system_runtime_settings` anulem `monkeypatch.setenv` nos testes."""
    monkeypatch.setattr(
        "src.Infrastructure.Config.runtime_settings._load_db_map",
        lambda: {},
    )
    from src.Infrastructure.Config.runtime_settings import invalidate_runtime_settings_cache

    invalidate_runtime_settings_cache()
