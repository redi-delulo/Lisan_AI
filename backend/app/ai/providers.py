"""AI provider adapters behind one interface.

Keys are read from server settings only and never logged or returned.
Each adapter returns raw text plus token usage; validation happens in the
service layer so every provider is held to the same output contract.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import Settings


@dataclass
class ChatTurn:
    role: str  # "user" | "assistant"
    content: str


@dataclass
class ProviderResult:
    text: str
    input_tokens: int | None
    output_tokens: int | None


class ProviderError(Exception):
    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


class Provider(Protocol):
    name: str
    model: str

    def complete(self, system: str, turns: list[ChatTurn], *, json_mode: bool, max_tokens: int) -> ProviderResult: ...


def _status_code(exc: httpx.HTTPStatusError) -> str:
    code = exc.response.status_code
    if code in (401, 403):
        return "auth_failed"
    if code == 404:
        return "model_not_found"
    if code == 429:
        return "rate_limited"
    return f"http_{code}"


class GeminiProvider:
    name = "gemini"
    base_url = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, api_key: str, model: str, timeout: float, client: httpx.Client | None = None) -> None:
        self._key = api_key
        self.model = model
        self._client = client or httpx.Client(timeout=timeout)

    def complete(self, system: str, turns: list[ChatTurn], *, json_mode: bool, max_tokens: int) -> ProviderResult:
        body: dict = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [
                {"role": "model" if t.role == "assistant" else "user", "parts": [{"text": t.content}]} for t in turns
            ],
            "generationConfig": {"temperature": 0.6, "maxOutputTokens": max_tokens},
        }
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        try:
            resp = self._client.post(
                f"{self.base_url}/models/{self.model}:generateContent",
                headers={"x-goog-api-key": self._key},
                json=body,
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(_status_code(exc)) from None
        except httpx.HTTPError:
            raise ProviderError("network_error") from None
        data = resp.json()
        try:
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError, TypeError):
            raise ProviderError("empty_response") from None
        usage = data.get("usageMetadata", {})
        return ProviderResult(text, usage.get("promptTokenCount"), usage.get("candidatesTokenCount"))


class OpenAICompatibleProvider:
    """Groq, OpenRouter and OpenAI all expose the Chat Completions format."""

    def __init__(self, name: str, base_url: str, api_key: str, model: str, timeout: float, client: httpx.Client | None = None) -> None:
        self.name = name
        self.model = model
        self._base = base_url
        self._key = api_key
        self._client = client or httpx.Client(timeout=timeout)

    def complete(self, system: str, turns: list[ChatTurn], *, json_mode: bool, max_tokens: int) -> ProviderResult:
        body: dict = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}] + [{"role": t.role, "content": t.content} for t in turns],
            "temperature": 0.6,
            "max_tokens": max_tokens,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        try:
            resp = self._client.post(
                f"{self._base}/chat/completions",
                headers={"Authorization": f"Bearer {self._key}"},
                json=body,
            )
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(_status_code(exc)) from None
        except httpx.HTTPError:
            raise ProviderError("network_error") from None
        data = resp.json()
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise ProviderError("empty_response") from None
        usage = data.get("usage") or {}
        return ProviderResult(text, usage.get("prompt_tokens"), usage.get("completion_tokens"))


def build_providers(settings: Settings) -> list[Provider]:
    """Providers in the configured fallback order; unconfigured ones are skipped."""
    t = settings.ai_timeout_seconds
    available: dict[str, Provider] = {}
    if settings.gemini_api_key and settings.gemini_model:
        available["gemini"] = GeminiProvider(settings.gemini_api_key.get_secret_value(), settings.gemini_model, t)
    if settings.groq_api_key and settings.groq_model:
        available["groq"] = OpenAICompatibleProvider("groq", "https://api.groq.com/openai/v1", settings.groq_api_key.get_secret_value(), settings.groq_model, t)
    if settings.openrouter_api_key and settings.openrouter_model:
        available["openrouter"] = OpenAICompatibleProvider("openrouter", "https://openrouter.ai/api/v1", settings.openrouter_api_key.get_secret_value(), settings.openrouter_model, t)
    if settings.openai_api_key and settings.openai_model:
        available["openai"] = OpenAICompatibleProvider("openai", "https://api.openai.com/v1", settings.openai_api_key.get_secret_value(), settings.openai_model, t)
    order = [name.strip() for name in settings.ai_provider_order.split(",") if name.strip()]
    return [available[name] for name in order if name in available]
