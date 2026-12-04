"""OpenAI provider via the Responses API over HTTPS (no extra SDK dependency)."""
from __future__ import annotations

import httpx

from app.core.config import settings
from app.services.ai.providers.base import AIProvider, AIResponse, ProviderError


class OpenAIProvider(AIProvider):
    key = "openai"

    def available(self) -> bool:
        return bool(settings.OPENAI_API_KEY)

    def complete(self, system: str, messages: list[dict], max_tokens: int = 1500) -> AIResponse:
        body = {
            "model": settings.OPENAI_MODEL,
            "instructions": system,
            "input": [{"role": m["role"], "content": m["content"]} for m in messages],
            "max_output_tokens": max_tokens,
        }
        try:
            r = httpx.post(
                "https://api.openai.com/v1/responses",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}", "Content-Type": "application/json"},
                json=body, timeout=90,
            )
            r.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"OpenAI API error {exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach the OpenAI API.") from exc
        data = r.json()
        text = data.get("output_text")
        if not text:
            chunks = []
            for item in data.get("output", []):
                for c in item.get("content", []) or []:
                    if c.get("type") in ("output_text", "text"):
                        chunks.append(c.get("text", ""))
            text = "".join(chunks)
        usage = data.get("usage", {}) or {}
        return AIResponse(content=(text or "").strip(), model=data.get("model", settings.OPENAI_MODEL), provider=self.key, input_tokens=usage.get("input_tokens", 0), output_tokens=usage.get("output_tokens", 0))
