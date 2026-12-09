"""AI provider adapters behind one interface.

Keys are read from server settings only and never logged or returned.
Each adapter returns raw text plus token usage; validation happens in the
service layer so every provider is held to the same output contract.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx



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
