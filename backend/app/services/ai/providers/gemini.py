"""Google Gemini provider via the Generative Language REST API."""
from __future__ import annotations

import httpx

from app.core.config import settings
from app.services.ai.providers.base import AIProvider, AIResponse, ProviderError


class GeminiProvider(AIProvider):
    key = "gemini"

    def available(self) -> bool:
        return bool(settings.GEMINI_API_KEY)

    def complete(self, system: str, messages: list[dict], max_tokens: int = 1500) -> AIResponse:
        contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]} for m in messages]
        body = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.3},
        }
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
        try:
            r = httpx.post(url, params={"key": settings.GEMINI_API_KEY}, json=body, timeout=90)
            r.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Gemini API error {exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach the Gemini API.") from exc
        data = r.json()
        cands = data.get("candidates") or []
        text = ""
        if cands:
            text = "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", []))
        usage = data.get("usageMetadata", {}) or {}
        return AIResponse(content=text.strip(), model=settings.GEMINI_MODEL, provider=self.key, input_tokens=usage.get("promptTokenCount", 0), output_tokens=usage.get("candidatesTokenCount", 0))
