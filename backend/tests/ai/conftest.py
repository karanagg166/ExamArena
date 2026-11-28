"""AI test fixtures. Every AI test runs against the deterministic stub provider only."""

import pytest

import app.ai.providers.factory as provider_factory
from app.ai.providers.factory import build_gateway
from app.core.config import settings
from tests.dummy_data.users import make_fake_user


@pytest.fixture(autouse=True)
def force_stub_gateway(monkeypatch):
    """Guarantee no live LLM call even if real keys are present in ../.env."""
    original = provider_factory.get_llm_gateway
    monkeypatch.setattr(settings, "AI_PROVIDER_MODE", "stub")
    original.cache_clear()
    gateway = build_gateway(settings, mode="stub")
    monkeypatch.setattr(provider_factory, "get_llm_gateway", lambda: gateway)
    monkeypatch.setattr("app.ai.service.get_llm_gateway", lambda: gateway)
    yield gateway
    original.cache_clear()


@pytest.fixture
def fake_user():
    def _make(role: str = "TEACHER", **overrides):
        return make_fake_user({"role": role, **overrides})

    return _make
