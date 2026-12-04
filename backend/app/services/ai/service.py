from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.models import AIConversation, AIMessage, User
from app.services.ai import local_engine
from app.services.ai.context import build_context
from app.services.ai.providers import ClaudeProvider, GeminiProvider, OpenAIProvider, ProviderError
from app.services.market.service import MarketDataService

log = get_logger("ai")

SYSTEM_PROMPT = """You are InvestOS Assistant, a portfolio analyst for an Indian retail investor.

You will receive a JSON block named PORTFOLIO_CONTEXT containing numbers computed by a deterministic
analytics engine (holdings, returns, XIRR, allocation, health score, risk statistics, fund overlap,
scenario estimates, goals, indices, and recent news with sentiment labels). Treat that JSON as the
only source of truth about the user's portfolio.

Rules:
1. Never invent numbers, prices, holdings, or news. If something is not in the context, say so.
2. Label what you say: facts (directly from the context), estimates (scenario/projection outputs,
   which the context marks as estimates), and your interpretation (your reasoning about them).
3. Never guarantee returns or present predictions as facts. Do not give personalised tax or legal advice.
4. You cannot place orders or change anything. If asked to trade, explain that orders are placed only
   by the user through the Orders page with explicit confirmation.
5. Be concise and specific: lead with the direct answer, cite the exact figures you relied on, then
   give 2-4 short, actionable observations. Use Indian number formatting (₹, lakh, crore).
6. If the context says is_demo=true, mention once that this is a simulated demo portfolio.
7. End with one line: "Not investment advice."
"""

PROVIDERS = {"claude": ClaudeProvider, "openai": OpenAIProvider, "gemini": GeminiProvider}


class AIService:
    def __init__(self, db: Session, user: User, market: MarketDataService):
        self.db = db
        self.user = user
        self.market = market

    def _provider(self):
        key = self.user.ai_provider or settings.AI_DEFAULT_PROVIDER
        if key == "local" or not self.user.ai_consent:
            return None, "local"
        cls = PROVIDERS.get(key)
        if cls:
            p = cls()
            if p.available():
                return p, key
        for k, cls in PROVIDERS.items():
            p = cls()
            if p.available():
                return p, k
        return None, "local"

    def status(self) -> dict:
        provider, key = self._provider()
        return {
            "active_provider": key,
            "consent": self.user.ai_consent,
            "configured_providers": [k for k, cls in PROVIDERS.items() if cls().available()] + ["local"],
            "preferred": self.user.ai_provider or settings.AI_DEFAULT_PROVIDER,
            "external_available": provider is not None,
        }

    def get_or_create_conversation(self, conversation_id: str | None) -> AIConversation:
        if conversation_id:
            conv = self.db.scalar(select(AIConversation).where(AIConversation.id == conversation_id, AIConversation.user_id == self.user.id))
            if conv:
                return conv
        conv = AIConversation(user_id=self.user.id)
        self.db.add(conv)
        self.db.flush()
        return conv

    def ask(self, question: str, conversation_id: str | None = None) -> dict:
        conv = self.get_or_create_conversation(conversation_id)
        if len(conv.messages) == 0:
            conv.title = question.strip()[:80]
        self.db.add(AIMessage(conversation_id=conv.id, role="user", content=question))
        self.db.flush()
        ctx = build_context(self.db, self.user, self.market)
        provider, key = self._provider()
        result: dict
        if provider is None:
            result = local_engine.answer(question, ctx)
        else:
            history = [{"role": m.role, "content": m.content} for m in conv.messages[-10:] if m.role in ("user", "assistant")]
            # Last entry is the question we just stored; attach context to it.
            ctx_json = json.dumps(ctx, default=str, separators=(",", ":"))
            history = history[:-1] + [{"role": "user", "content": f"PORTFOLIO_CONTEXT:\n{ctx_json}\n\nQUESTION: {question}"}]
            try:
                resp = provider.complete(SYSTEM_PROMPT, history)
                result = {
                    "content": resp.content, "provider": resp.provider, "model": resp.model, "intent": local_engine.detect_intent(question),
                    "sources": ["analytics_context"], "kinds": ["fact", "interpretation"], "refused": resp.refused,
                    "input_tokens": resp.input_tokens, "output_tokens": resp.output_tokens,
                }
            except ProviderError as exc:
                log.warning("ai_provider_failed", provider=key, error=str(exc))
                result = local_engine.answer(question, ctx)
                result["fallback_reason"] = str(exc)
        msg = AIMessage(
            conversation_id=conv.id, role="assistant", content=result["content"], provider=result.get("provider"), model=result.get("model"),
            data={k: result.get(k) for k in ("intent", "sources", "kinds", "fallback_reason", "refused") if result.get(k) is not None},
            input_tokens=result.get("input_tokens", 0), output_tokens=result.get("output_tokens", 0),
        )
        self.db.add(msg)
        self.db.commit()
        return {"conversation_id": conv.id, "message": _msg(msg), "context_snapshot": {"as_of": ctx["as_of"], "is_demo": ctx["is_demo"], "health_score": ctx["health"]["score"]}}

    def daily_brief(self) -> dict:
        ctx = build_context(self.db, self.user, self.market)
        s = ctx["summary"]
        facts = [
            f"Portfolio value {local_engine._fmt_money(s['current_value'])}, today {local_engine._pct(s['day_pnl_pct'])} ({local_engine._fmt_money(s['day_pnl'])}).",
            f"Overall {local_engine._pct(s['unrealized_pnl_pct'])} unrealised; XIRR {s['xirr_pct'] if s['xirr_pct'] is not None else 'n/a'}%.",
            f"Health {ctx['health']['score']:.0f}/100 (grade {ctx['health']['grade']}).",
        ]
        insights = [{"kind": "fact", "text": t} for t in facts]
        for w in ctx["allocation"]["concentration"]["warnings"][:2]:
            insights.append({"kind": "fact", "text": w["message"], "severity": "warning"})
        for i in ctx["health"]["improvements"][:2]:
            insights.append({"kind": "interpretation", "text": f"{i['label']}: {i['explanation']}"})
        sc = ctx["scenario_market_down_20"]
        insights.append({"kind": "estimate", "text": f"A 20% market fall would cost roughly {local_engine._fmt_money(sc['estimated_impact'])} ({sc['estimated_impact_pct']:+.1f}%) based on holding betas."})
        for n in ctx["news"][:2]:
            insights.append({"kind": "fact", "text": f"News ({n['sentiment']}): {n['title']}"})
        return {"as_of": ctx["as_of"], "is_demo": ctx["is_demo"], "insights": insights, "sources": ["portfolio_summary", "health_report", "allocation_report", "scenario_report", "news"]}


def _msg(m: AIMessage) -> dict:
    return {"id": m.id, "role": m.role, "content": m.content, "provider": m.provider, "model": m.model, "data": m.data, "created_at": m.created_at.isoformat() if m.created_at else None}
