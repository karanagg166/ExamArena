"""Groq (OpenAI-compatible) and Google Gemini REST adapters over httpx.

No SDK dependency: both are single POST endpoints. Keys are sent in headers only and
never logged; error messages carry status codes, never response bodies.
"""

from __future__ import annotations

import re
import time
from typing import Any

import httpx

from app.ai.providers.base import (
    LLMRequest,
    LLMResponse,
    ProviderConfigError,
    ProviderRateLimited,
    ProviderResponseError,
    ProviderTimeout,
    ProviderUnavailable,
    schema_instruction,
    strip_json_fences,
)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
_MODEL_PATTERN = re.compile(r"[A-Za-z0-9_.:/-]{1,100}")


def _check_model(name: str, model: str) -> None:
    if not _MODEL_PATTERN.fullmatch(model) or ".." in model:
        raise ProviderConfigError("Invalid model configuration", provider=name)


def _usage_int(value: Any) -> int:
    return value if isinstance(value, int) and value >= 0 else 0


async def _post(
    name: str,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    timeout: float,
    client: httpx.AsyncClient | None,
) -> dict[str, Any]:
    async def send(http: httpx.AsyncClient) -> httpx.Response:
        return await http.post(url, headers=headers, json=payload, timeout=timeout)

    try:
        if client is not None:
            response = await send(client)
        else:
            async with httpx.AsyncClient(follow_redirects=False, trust_env=False) as http:
                response = await send(http)
    except httpx.TimeoutException as exc:
        raise ProviderTimeout("Provider request timed out", provider=name) from exc
    except httpx.HTTPError as exc:
        raise ProviderUnavailable(f"Provider network error: {type(exc).__name__}", provider=name) from exc

    status = response.status_code
    if status == 429:
        raise ProviderRateLimited("Provider rate limit reached", provider=name)
    if status in (401, 403):
        raise ProviderConfigError(f"Provider rejected credentials ({status})", provider=name)
    if status >= 500:
        raise ProviderUnavailable(f"Provider server error ({status})", provider=name)
    if status >= 400:
        raise ProviderResponseError(f"Provider rejected request ({status})", provider=name)
    try:
        body = response.json()
    except ValueError:
        raise ProviderResponseError("Provider returned invalid JSON", provider=name) from None
    if not isinstance(body, dict):
        raise ProviderResponseError("Provider returned an unexpected body", provider=name)
    return body


class GroqProvider:
    name = "groq"

    def __init__(self, api_key: str | None, model: str, client: httpx.AsyncClient | None = None):
        self._api_key = api_key
        self.model = model
        self._client = client

    def is_configured(self) -> bool:
        return bool(self._api_key)

    async def generate(self, request: LLMRequest, *, timeout: float) -> LLMResponse:
        if not self._api_key:
            raise ProviderConfigError("Groq key unavailable", provider=self.name)
        _check_model(self.name, self.model)
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature,
            "max_completion_tokens": request.max_output_tokens,
        }
        if self.model.startswith("openai/gpt-oss"):
            # Reasoning tokens count against max_completion_tokens; keep them small.
            payload["reasoning_effort"] = "low"
        if request.json_schema is not None:
            if messages and messages[0]["role"] == "system":
                messages[0]["content"] += schema_instruction(request.json_schema)
            else:
                messages.insert(0, {"role": "system", "content": schema_instruction(request.json_schema)})
            payload["response_format"] = {"type": "json_object"}
        started = time.perf_counter()
        body = await _post(
            self.name, GROQ_URL, {"Authorization": f"Bearer {self._api_key}"},
            payload, timeout, self._client,
        )
        try:
            text = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ProviderResponseError("Groq response missing content", provider=self.name) from None
        if not isinstance(text, str) or not text.strip():
            raise ProviderResponseError("Groq returned empty content", provider=self.name)
        usage = body.get("usage") or {}
        return LLMResponse(
            text=strip_json_fences(text) if request.json_schema else text.strip(),
            provider=self.name,
            model=self.model,
            input_tokens=_usage_int(usage.get("prompt_tokens")),
            output_tokens=_usage_int(usage.get("completion_tokens")),
            latency_ms=round((time.perf_counter() - started) * 1000, 1),
        )


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str | None, model: str, client: httpx.AsyncClient | None = None):
        self._api_key = api_key
        self.model = model
        self._client = client

    def is_configured(self) -> bool:
        return bool(self._api_key)

    async def generate(self, request: LLMRequest, *, timeout: float) -> LLMResponse:
        if not self._api_key:
            raise ProviderConfigError("Gemini key unavailable", provider=self.name)
        _check_model(self.name, self.model)
        system = "\n\n".join(m.content for m in request.messages if m.role == "system")
        if request.json_schema is not None:
            system += schema_instruction(request.json_schema)
        contents = [
            {"role": "model" if m.role == "assistant" else "user", "parts": [{"text": m.content}]}
            for m in request.messages
            if m.role != "system"
        ]
        config: dict[str, Any] = {
            "temperature": request.temperature,
            "maxOutputTokens": request.max_output_tokens,
        }
        if request.json_schema is not None:
            config["responseMimeType"] = "application/json"
        payload: dict[str, Any] = {"contents": contents, "generationConfig": config}
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        started = time.perf_counter()
        body = await _post(
            self.name, GEMINI_URL.format(model=self.model), {"x-goog-api-key": self._api_key},
            payload, timeout, self._client,
        )
        try:
            parts = body["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and not p.get("thought"))
        except (KeyError, IndexError, TypeError, AttributeError):
            raise ProviderResponseError("Gemini response missing content", provider=self.name) from None
        if not text.strip():
            raise ProviderResponseError("Gemini returned empty content", provider=self.name)
        usage = body.get("usageMetadata") or {}
        return LLMResponse(
            text=strip_json_fences(text) if request.json_schema else text.strip(),
            provider=self.name,
            model=self.model,
            input_tokens=_usage_int(usage.get("promptTokenCount")),
            output_tokens=_usage_int(usage.get("candidatesTokenCount")),
            latency_ms=round((time.perf_counter() - started) * 1000, 1),
        )
