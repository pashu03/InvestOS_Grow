"""Deterministic, rule-based answer engine.

Used when no AI provider is configured or the user has not consented to send
data externally. Every answer is derived purely from the analytics context.
"""
from __future__ import annotations

import re


def _fmt_money(v: float | None) -> str:
    if v is None:
        return "n/a"
    sign = "-" if v < 0 else ""
    v = abs(v)
    if v >= 1e7:
        return f"{sign}₹{v/1e7:.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v/1e5:.2f} L"
    return f"{sign}₹{v:,.0f}"


def _pct(v: float | None) -> str:
    return "n/a" if v is None else f"{v:+.2f}%"


INTENTS = [
    ("why_falling", r"(why|what).*(fall|down|drop|red|loss|losing|decline)|falling|dropped"),
    ("underperforming", r"underperform|worst|laggard|losing|bad investments"),
    ("diversified", r"diversif|concentrat|spread"),
    ("sector_exposure", r"sector|overexpos|exposure"),
    ("mf_overlap", r"overlap|same stocks|duplicate|mutual fund"),
    ("scenario", r"(fall|crash|drop|down).*(\d+)\s*%|what happens if|market (falls|crash)"),
    ("benchmark", r"nifty|sensex|benchmark|index|compar"),
    ("improve", r"improve|rebalanc|allocation|suggest|optimi|what should i"),
    ("summary", r"summary|overview|how am i doing|status|performance"),
    ("goals", r"goal|retire|target|emergency"),
    ("health", r"health|score|grade|risk level"),
    ("news", r"news|headline|sentiment"),
]


def detect_intent(question: str) -> str:
    q = question.lower()
    for intent, pattern in INTENTS:
        if re.search(pattern, q):
            return intent
    return "summary"


def answer(question: str, ctx: dict) -> dict:
    intent = detect_intent(question)
    s = ctx["summary"]
    label = "(demo data) " if ctx.get("is_demo") else ""
    sources: list[str] = []
    kinds: list[str] = []
    parts: list[str] = []

    if intent == "why_falling":
        losers = ctx["movers"]["day_losers"]
        sources += ["portfolio_summary", "top_movers", "news"]
        parts.append(f"{label}Today your portfolio moved {_pct(s['day_pnl_pct'])} ({_fmt_money(s['day_pnl'])}).")
        if losers:
            parts.append("Largest drags: " + ", ".join(f"{l['symbol']} ({_pct(l['day_change_pct'])}, {_fmt_money(l['day_change'])})" for l in losers[:3]) + ".")
        neg_news = [n for n in ctx["news"] if n["sentiment"] == "negative"]
        if neg_news:
            parts.append("Related negative headlines: " + "; ".join(f"\"{n['title']}\" ({n['source']})" for n in neg_news[:3]) + ".")
            kinds.append("interpretation")
        idx = [i for i in ctx["indices"] if i["symbol"] in ("NIFTY", "SENSEX")]
        if idx:
            parts.append("Broader market: " + ", ".join(f"{i['name']} {_pct(i.get('day_change_pct'))}" for i in idx) + ".")
        kinds.append("fact")
    elif intent == "underperforming":
        under = ctx["movers"]["underperformers"]
        sources += ["holding_rows", "top_movers"]
        parts.append(f"{label}Your weakest holdings by overall return: " + ", ".join(f"{u['symbol']} ({_pct(u['pnl_pct'])})" for u in under[:5]) + ".")
        parts.append("Compare each against its sector peers and your original thesis before deciding; a low return alone is not a sell signal.")
        kinds += ["fact", "interpretation"]
    elif intent in ("diversified", "sector_exposure"):
        a = ctx["allocation"]
        c = a["concentration"]
        sources += ["allocation_report", "concentration"]
        top_sectors = ", ".join(f"{r['label']} {r['pct']:.1f}%" for r in a["by_sector"][:4])
        parts.append(f"{label}Diversification score is {a['diversification']['score']:.0f}/100 with ~{a['diversification']['components']['effective_positions']:.0f} effective positions across {a['diversification']['components']['effective_sectors']:.0f} effective sectors.")
        parts.append(f"Top sectors: {top_sectors}. Top-5 holdings make up {c['top_n_pct']:.1f}% of value.")
        if c["warnings"]:
            parts.append("Flags: " + " ".join(w["message"] for w in c["warnings"]))
        else:
            parts.append("No single position or sector breaches the 20% / 35% guardrails.")
        kinds.append("fact")
    elif intent == "mf_overlap":
        o = ctx["mf_overlap"]
        sources += ["mf_overlap_report"]
        if o["pairs"]:
            parts.append(f"{label}Most overlapping fund pairs: " + "; ".join(f"{p['fund_a']} vs {p['fund_b']} - {p['overlap_pct']:.0f}%" for p in o["pairs"][:3]) + ".")
        if o["double_exposure"]:
            parts.append("Stocks held both directly and via funds: " + ", ".join(f"{d['symbol']} ({_fmt_money(d['total'])} total)" for d in o["double_exposure"][:5]) + ".")
        if not o["pairs"] and not o["double_exposure"]:
            parts.append("No mutual fund overlap detected (fewer than two equity funds with constituent data).")
        kinds.append("fact")
    elif intent == "scenario":
        m = re.search(r"(\d+)\s*%", question)
        pct = float(m.group(1)) if m else 20.0
        sc = ctx["scenario_market_down_20"]
        scale = pct / 20.0
        sources += ["scenario_report(beta-based)"]
        parts.append(f"{label}If the market fell {pct:.0f}%, the beta-weighted estimate is a {sc['estimated_impact_pct']*scale:+.1f}% move, about {_fmt_money(sc['estimated_impact']*scale)}.")
        parts.append("Most exposed: " + ", ".join(f"{w['symbol']} ({w['impact_pct']*scale:+.1f}%)" for w in sc["worst"][:4]) + ".")
        parts.append("This is an estimate from historical betas; real drawdowns can be larger and uneven.")
        kinds += ["estimate"]
    elif intent == "benchmark":
        comp = ctx["performance"]["comparison"]
        sources += ["performance_series", "benchmark.compare"]
        if comp:
            p = comp["portfolio"]["return_pct"]
            parts.append(f"{label}Over the last year your portfolio returned {_pct(p)} versus " + ", ".join(f"{k} {_pct(v['return_pct'])} (alpha {_pct(v['alpha_pct'])})" for k, v in comp["benchmarks"].items()) + ".")
            cap = ctx["performance"].get("capture") or {}
            if cap.get("up_capture") is not None:
                parts.append(f"Up-capture {cap['up_capture']:.0f}%, down-capture {cap['down_capture']:.0f}% versus NIFTY 50.")
        else:
            parts.append("Not enough history yet for a benchmark comparison.")
        kinds.append("fact")
    elif intent == "improve":
        h = ctx["health"]
        sources += ["health_report", "allocation_report"]
        parts.append(f"{label}Health score {h['score']:.0f}/100 (grade {h['grade']}). Biggest improvement areas: " + "; ".join(f"{i['label']} ({i['score']:.0f}) - {i['explanation']}" for i in h["improvements"]) + ".")
        parts.append("Use Portfolio Rebalancing to generate a trade list toward a target mix; it includes estimated charges and tax so you can judge whether the drift is worth correcting.")
        kinds += ["fact", "interpretation"]
    elif intent == "goals":
        g = ctx["goals"]
        sources += ["project_goal"]
        if g:
            parts.append(f"{label}" + " ".join(f"{x['name']}: {x['progress_pct']:.0f}% funded, projected {_fmt_money(x['projected_value'])} vs target {_fmt_money(x['target_amount'])} - {'on track' if x['on_track'] else f'needs about {_fmt_money(x['required_monthly'])}/month'}." for x in g[:4]))
        else:
            parts.append("You have no active goals. Create one in Financial Goals to get projections.")
        kinds.append("estimate")
    elif intent == "health":
        h = ctx["health"]
        sources += ["health_report"]
        parts.append(f"{label}Portfolio health is {h['score']:.0f}/100 (grade {h['grade']}, risk level {h['risk_level'].replace('_',' ')}). " + " ".join(f"{f['label']}: {f['score']:.0f}." for f in h["factors"]))
        kinds.append("fact")
    elif intent == "news":
        sources += ["news"]
        if ctx["news"]:
            parts.append(f"{label}Recent headlines touching your holdings: " + "; ".join(f"\"{n['title']}\" ({n['sentiment']})" for n in ctx["news"][:5]) + ".")
        else:
            parts.append("No recent news matched your holdings.")
        kinds.append("fact")
    else:
        sources += ["portfolio_summary", "health_report"]
        parts.append(f"{label}Portfolio value {_fmt_money(s['current_value'])} on {_fmt_money(s['total_invested'])} invested ({_pct(s['unrealized_pnl_pct'])} unrealised, XIRR {s['xirr_pct'] if s['xirr_pct'] is not None else 'n/a'}%). Today {_pct(s['day_pnl_pct'])}.")
        parts.append(f"Health score {ctx['health']['score']:.0f}/100, risk level {ctx['health']['risk_level'].replace('_',' ')}.")
        kinds.append("fact")

    parts.append("Not investment advice. Figures come from InvestOS calculations on your ledger and market data.")
    return {"content": " ".join(parts), "intent": intent, "sources": sorted(set(sources)), "kinds": sorted(set(kinds)), "provider": "local", "model": "rules-v1"}
