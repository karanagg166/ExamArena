"""Provider layer: fallback, retries, circuit breaker, structured validation, adapters."""

import json
from types import SimpleNamespace

import httpx
import pytest
from pydantic import BaseModel

from app.ai.providers import tracing
from app.ai.providers.base import (
    AllProvidersFailed,
    LLMMessage,
    LLMRequest,
    LLMResponse,
    ProviderConfigError,
    ProviderRateLimited,
    ProviderResponseError,
    ProviderTimeout,
    ProviderUnavailable,
    strip_json_fences,
)
from app.ai.providers.circuit import CircuitBreaker
from app.ai.providers.cohere_provider import CohereProvider
from app.ai.providers.factory import build_gateway, build_live_providers, resolve_mode
from app.ai.providers.gateway import LLMGateway
from app.ai.providers.http_providers import GeminiProvider, GroqProvider
from app.ai.providers.stub import StubProvider
from app.core.config import Settings


class Scripted:
    """Provider that replays a script of responses/exceptions."""

    def __init__(self, name, script, configured=True):
        self.name = name
        self.model = f"{name}-model"
        self.script = list(script)
        self.calls = 0
        self.configured = configured

    def is_configured(self):
        return self.configured

    async def generate(self, request, *, timeout):
        self.calls += 1
        item = self.script.pop(0) if self.script else "ok"
        if isinstance(item, Exception):
            raise item
        return LLMResponse(text=item, provider=self.name, model=self.model, input_tokens=5, output_tokens=5)


async def no_sleep(_):
    return None


def req(**kw):
    return LLMRequest(messages=[LLMMessage("user", "hi")], **kw)


@pytest.mark.asyncio
async def test_retryable_error_retries_same_provider_then_succeeds():
    first = Scripted("groq", [ProviderUnavailable("5xx", provider="groq"), "recovered"])
    gw = LLMGateway([first], max_retries=1, sleep=no_sleep)
    response = await gw.generate(req())
    assert response.text == "recovered" and first.calls == 2


@pytest.mark.asyncio
async def test_rate_limit_falls_back_without_retry():
    first = Scripted("groq", [ProviderRateLimited("429", provider="groq")])
    second = Scripted("gemini", ["from gemini"])
    gw = LLMGateway([first, second], max_retries=2, sleep=no_sleep)
    response = await gw.generate(req())
    assert response.provider == "gemini" and first.calls == 1


@pytest.mark.asyncio
async def test_unconfigured_and_config_error_providers_are_skipped():
    missing = Scripted("groq", [], configured=False)
    broken = Scripted("gemini", [ProviderConfigError("401", provider="gemini")])
    good = Scripted("cohere", ["ok"])
    gw = LLMGateway([missing, broken, good], sleep=no_sleep)
    assert (await gw.generate(req())).provider == "cohere"
    assert missing.calls == 0 and broken.calls == 1


@pytest.mark.asyncio
async def test_all_providers_failing_raises_with_attempt_trail():
    gw = LLMGateway(
        [Scripted("groq", [ProviderResponseError("400", provider="groq")]),
         Scripted("gemini", [ProviderTimeout("t", provider="gemini")] * 3)],
        max_retries=1, sleep=no_sleep,
    )
    with pytest.raises(AllProvidersFailed) as info:
        await gw.generate(req())
    assert [name for name, _ in info.value.attempts] == ["groq", "gemini"]


@pytest.mark.asyncio
async def test_slow_provider_hits_gateway_deadline_and_falls_back():
    class Slow(Scripted):
        async def generate(self, request, *, timeout):
            import asyncio

            await asyncio.sleep(1)

    gw = LLMGateway([Slow("groq", []), Scripted("gemini", ["fast"])], timeout=0.05, max_retries=0)
    assert (await gw.generate(req())).provider == "gemini"


@pytest.mark.asyncio
async def test_circuit_opens_after_threshold_and_half_opens_after_cooldown():
    now = [0.0]
    breaker = CircuitBreaker(failure_threshold=2, cooldown_seconds=10, clock=lambda: now[0])
    failing = Scripted("groq", [ProviderUnavailable("x", provider="groq")] * 10)
    backup = Scripted("gemini", ["ok"] * 10)
    gw = LLMGateway([failing, backup], max_retries=0, breaker=breaker, sleep=no_sleep)
    await gw.generate(req())
    await gw.generate(req())
    assert breaker.state("groq") == "open"
    calls = failing.calls
    await gw.generate(req())
    assert failing.calls == calls  # skipped while open
    now[0] = 11
    assert breaker.state("groq") == "half_open"
    await gw.generate(req())
    assert failing.calls == calls + 1 and breaker.state("groq") == "open"
    breaker.record_success("groq")
    assert breaker.state("groq") == "closed"


class Answer(BaseModel):
    answer: int


@pytest.mark.asyncio
async def test_invalid_structured_output_falls_back_to_next_provider():
    bad = Scripted("groq", ['{"answer": "not a number"}'])
    good = Scripted("gemini", ['{"answer": 5}'])
    gw = LLMGateway([bad, good], sleep=no_sleep)
    parsed, response = await gw.generate_structured(req(), Answer)
    assert parsed.answer == 5 and response.provider == "gemini"


@pytest.mark.asyncio
async def test_extract_structured_json_is_grading_compatible():
    gw = LLMGateway([Scripted("groq", ["not json", '{"a": 1}'])], max_retries=0, sleep=no_sleep)
    with pytest.raises(AllProvidersFailed):
        await gw.extract_structured_json([{"role": "user", "content": "x"}], {"type": "object"})
    gw = LLMGateway([Scripted("groq", ['{"a": 1}'])], sleep=no_sleep)
    text, usage = await gw.extract_structured_json([{"role": "user", "content": "x"}], {"type": "object"})
    assert json.loads(text) == {"a": 1} and usage["provider"] == "groq"


def test_resolve_mode_prefers_stub_offline():
    assert resolve_mode(Settings(ENVIRONMENT="ci", AI_PROVIDER_MODE="auto")) == "stub"
    # AI_PROVIDER_MODE is pinned so the ambient env (tests force "stub") can't leak in.
    dev = {"ENVIRONMENT": "development", "AI_PROVIDER_MODE": "auto"}
    assert resolve_mode(Settings(**dev, COHERE_STUB_MODE=True)) == "stub"
    assert resolve_mode(Settings(**dev, COHERE_STUB_MODE=False)) == "live"
    assert resolve_mode(Settings(ENVIRONMENT="ci", AI_PROVIDER_MODE="live")) == "live"
    assert build_gateway(Settings(ENVIRONMENT="ci", AI_PROVIDER_MODE="auto")).provider_names == ["stub"]


def test_provider_order_and_gemini_key_alias():
    config = Settings(AI_PROVIDER_ORDER="cohere,gemini", GEMINI_API_KEY="g", GOOGLE_API_KEY=None)
    providers = build_live_providers(config)
    assert [p.name for p in providers] == ["cohere", "gemini"]
    assert providers[1].is_configured()


def _transport(status, body):
    seen = {}

    def handler(request: httpx.Request):
        seen["url"] = str(request.url)
        seen["headers"] = dict(request.headers)
        seen["json"] = json.loads(request.content)
        return httpx.Response(status, json=body)

    return httpx.MockTransport(handler), seen


@pytest.mark.asyncio
async def test_groq_adapter_parses_and_requests_json_mode():
    transport, seen = _transport(200, {
        "choices": [{"message": {"content": '```json\n{"answer": 5}\n```'}}],
        "usage": {"prompt_tokens": 7, "completion_tokens": 3},
    })
    async with httpx.AsyncClient(transport=transport) as client:
        provider = GroqProvider("secret-key", "openai/gpt-oss-120b", client)
        response = await provider.generate(req(json_schema={"type": "object"}), timeout=5)
    assert json.loads(response.text) == {"answer": 5}
    assert response.total_tokens == 10
    assert seen["json"]["response_format"] == {"type": "json_object"}
    assert seen["headers"]["authorization"] == "Bearer secret-key"


@pytest.mark.asyncio
@pytest.mark.parametrize("status,error", [
    (429, ProviderRateLimited), (401, ProviderConfigError), (503, ProviderUnavailable), (400, ProviderResponseError),
])
async def test_http_status_mapping(status, error):
    transport, _ = _transport(status, {"error": "nope"})
    async with httpx.AsyncClient(transport=transport) as client:
        with pytest.raises(error) as info:
            await GeminiProvider("k", "gemini-3.8-flash", client).generate(req(), timeout=5)
    assert "nope" not in str(info.value)  # bodies never surface in errors


@pytest.mark.asyncio
async def test_gemini_adapter_maps_system_prompt_and_skips_thoughts():
    transport, seen = _transport(200, {
        "candidates": [{"content": {"parts": [{"text": "thinking", "thought": True}, {"text": "pong"}]}}],
        "usageMetadata": {"promptTokenCount": 4, "candidatesTokenCount": 1},
    })
    async with httpx.AsyncClient(transport=transport) as client:
        request = LLMRequest(messages=[LLMMessage("system", "be brief"), LLMMessage("user", "ping")])
        response = await GeminiProvider("k", "gemini-3.8-flash", client).generate(request, timeout=5)
    assert response.text == "pong"
    assert seen["json"]["systemInstruction"]["parts"][0]["text"] == "be brief"
    assert seen["headers"]["x-goog-api-key"] == "k"


@pytest.mark.asyncio
async def test_invalid_model_name_is_config_error():
    with pytest.raises(ProviderConfigError):
        await GroqProvider("k", "../etc/passwd", None).generate(req(), timeout=1)
    with pytest.raises(ProviderConfigError):
        await GroqProvider(None, "m", None).generate(req(), timeout=1)


@pytest.mark.asyncio
async def test_cohere_adapter_uses_injected_sdk():
    calls = {}

    class FakeSDK:
        def chat(self, **kwargs):
            calls.update(kwargs)
            usage = SimpleNamespace(tokens=SimpleNamespace(input_tokens=3, output_tokens=2))
            return SimpleNamespace(message=SimpleNamespace(content=[SimpleNamespace(text='{"answer": 5}')]), usage=usage)

    provider = CohereProvider(None, "command-r", client=FakeSDK())
    response = await provider.generate(req(json_schema={"type": "object", "properties": {"a": {"minimum": 1}}}), timeout=5)
    assert response.total_tokens == 5
    assert "minimum" not in json.dumps(calls["response_format"])


@pytest.mark.asyncio
async def test_stub_is_deterministic_and_follows_hints():
    stub = StubProvider()
    request = LLMRequest(
        messages=[LLMMessage("user", "x")], purpose="agent_step",
        metadata={"suggested_tools": [{"name": "t1", "args": {"a": 1}}], "called": [], "facts": []},
    )
    first = await stub.generate(request, timeout=1)
    assert json.loads(first.text) == {"action": "call_tool", "tool": "t1", "args": {"a": 1}}
    request.metadata["called"] = ["t1"]
    request.metadata["facts"] = ["fact one"]
    final = json.loads((await stub.generate(request, timeout=1)).text)
    assert final["action"] == "final" and "fact one" in final["answer"]


def test_strip_json_fences():
    assert strip_json_fences('```json\n{"a":1}\n```') == '{"a":1}'


@pytest.mark.asyncio
async def test_tracing_is_off_without_flag_and_never_sends_text(monkeypatch):
    sent = []
    monkeypatch.setattr(tracing.settings, "LANGSMITH_API_KEY", "k")
    monkeypatch.setattr(tracing.settings, "LANGSMITH_TRACING", "")
    assert not tracing.tracing_enabled()
    monkeypatch.setattr(tracing.settings, "LANGSMITH_TRACING", "true")
    assert tracing.tracing_enabled()

    async def capture(run):
        sent.append(run)

    monkeypatch.setattr(tracing, "_post_run", capture)
    from datetime import UTC, datetime

    tracing.trace_llm_call(purpose="tutor", provider="groq", model="m", started=datetime.now(UTC), outcome="ok")
    import asyncio

    await asyncio.sleep(0)
    assert sent and set(sent[0]["inputs"]) == {"purpose"}
