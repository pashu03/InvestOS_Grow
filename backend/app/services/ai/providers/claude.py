"""Claude provider via the official Anthropic SDK.

* Model defaults to `claude-opus-5-5`; adaptive thinking is on by default.
* The stable system prompt is cached (prompt caching); the per-request
  portfolio context lives in the user turn so the cache prefix stays hot.
* `stop_reason == "refusal"` is handled explicitly and surfaced to the user.
* Server-side refusal fallbacks (`fallbacks="default"`) are enabled so a
  classifier refusal is retried on a suitable model automatically.
"""
from __future__ import annotations

from app.core.config import settings
from app.services.ai.providers.base import AIProvider, AIResponse, ProviderError


class ClaudeProvider(AIProvider):
    key = "claude"

    def __init__(self):
        self._client = None

    def available(self) -> bool:
        return bool(settings.ANTHROPIC_API_KEY)

    def _c(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=90.0, max_retries=2)
        return self._client

    def complete(self, system: str, messages: list[dict], max_tokens: int = 1500) -> AIResponse:
        import anthropic

        client = self._c()
        kwargs = dict(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=max_tokens,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=messages,
            output_config={"effort": "medium"},
        )
        try:
            try:
                resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
            except TypeError:
                # Older SDK without fallbacks support
                resp = client.messages.create(**kwargs)
        except anthropic.RateLimitError as exc:
            raise ProviderError("Claude is rate limited right now; try again shortly.") from exc
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"Claude API error: {exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderError("Could not reach the Claude API.") from exc
        if getattr(resp, "stop_reason", None) == "refusal":
            return AIResponse(content="The assistant declined to answer this request.", model=resp.model, provider=self.key, refused=True)
        text = "".join(block.text for block in resp.content if getattr(block, "type", "") == "text")
        usage = getattr(resp, "usage", None)
        return AIResponse(
            content=text.strip(), model=resp.model, provider=self.key,
            input_tokens=getattr(usage, "input_tokens", 0) or 0, output_tokens=getattr(usage, "output_tokens", 0) or 0,
            meta={"cache_read": getattr(usage, "cache_read_input_tokens", 0) or 0, "stop_reason": getattr(resp, "stop_reason", None)},
        )
