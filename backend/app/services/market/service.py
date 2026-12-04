"""MarketDataService: one entry point for quotes, history and fund NAVs.

Resolution order:
  1. Demo mode or no broker  -> stored PriceBars (synthetic) with an intraday
     deterministic wobble so the UI feels alive. Labelled `source="demo"`.
  2. Connected mode           -> Groww live quote / LTP, cached for
     MARKET_DATA_CACHE_SECONDS. Labelled `source="groww", is_live=True`.
  3. Mutual funds             -> mfapi.in public NAV API (free, delayed EOD).
"""
from __future__ import annotations

import math
import time
from datetime import UTC, date, datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import cache
from app.core.config import settings
from app.core.logging import get_logger
from app.models import Instrument, MutualFundScheme, PriceBar

log = get_logger("market")


class MarketDataService:
    def __init__(self, db: Session, adapter=None):
        self.db = db
        self.adapter = adapter  # BrokerAdapter or None

    # ---- helpers ---------------------------------------------------------
    def _last_bars(self, instrument_id: str, n: int = 2) -> list[PriceBar]:
        return list(
            self.db.scalars(
                select(PriceBar).where(PriceBar.instrument_id == instrument_id).order_by(PriceBar.bar_date.desc()).limit(n)
            )
        )[::-1]

    @staticmethod
    def _intraday_wobble(symbol: str, base: float) -> float:
        """Deterministic slow sine wobble (+-0.6%) keyed on time so demo prices tick."""
        t = time.time() / 180.0
        phase = sum(ord(c) for c in symbol) % 17
        return round(base * (1 + 0.006 * math.sin(t + phase)), 2)

    # ---- quotes ----------------------------------------------------------
    def quote(self, inst: Instrument, live: bool = False) -> dict:
        key = f"quote:{inst.exchange}:{inst.symbol}"
        cached = cache.get(key)
        if cached:
            return cached
        q: dict | None = None
        if live and self.adapter is not None and inst.instrument_type in ("EQ", "ETF"):
            try:
                q = self.adapter.get_quote(inst.symbol, inst.exchange)
                q["as_of"] = datetime.now(UTC).isoformat()
            except Exception as exc:  # fall back to stored bars
                log.warning("live_quote_failed", symbol=inst.symbol, error=str(exc))
                q = None
        if q is None:
            bars = self._last_bars(inst.id, 2)
            if bars:
                last = bars[-1]
                prev = bars[-2].close if len(bars) > 1 else last.open
                ltp = self._intraday_wobble(inst.symbol, last.close) if inst.instrument_type != "MF" else last.close
                q = {
                    "symbol": inst.symbol, "exchange": inst.exchange, "last_price": ltp,
                    "day_change": round(ltp - prev, 2), "day_change_pct": round((ltp - prev) / prev * 100, 2) if prev else 0.0,
                    "open": last.open, "high": max(last.high, ltp), "low": min(last.low, ltp), "close": prev, "volume": last.volume,
                    "week_52_high": None, "week_52_low": None, "market_cap": inst.meta.get("market_cap"),
                    "source": "demo" if last.source == "demo" else "eod", "is_live": False,
                    "as_of": datetime.combine(last.bar_date, datetime.min.time(), tzinfo=UTC).isoformat(),
                }
                hist = self._last_bars(inst.id, 252)
                if hist:
                    q["week_52_high"] = max(b.high for b in hist)
                    q["week_52_low"] = min(b.low for b in hist)
            else:
                q = {"symbol": inst.symbol, "exchange": inst.exchange, "last_price": None, "source": "none", "is_live": False}
        cache.set(key, q, settings.MARKET_DATA_CACHE_SECONDS)
        return q

    def ltp_map(self, instruments: list[Instrument], live: bool = False) -> dict[str, tuple[float, float]]:
        """{instrument_id: (ltp, previous_close)}"""
        out: dict[str, tuple[float, float]] = {}
        if live and self.adapter is not None:
            eq = [(i.exchange, i.symbol) for i in instruments if i.instrument_type in ("EQ", "ETF")]
            try:
                ltps = self.adapter.get_ltp(eq)
            except Exception as exc:
                log.warning("live_ltp_failed", error=str(exc))
                ltps = {}
            for i in instruments:
                v = ltps.get(f"{i.exchange}:{i.symbol}")
                bars = self._last_bars(i.id, 2)
                prev = bars[-1].close if bars else (v or 0.0)
                if v is not None:
                    out[i.id] = (float(v), prev)
        for i in instruments:
            if i.id in out:
                continue
            q = self.quote(i, live=False)
            out[i.id] = (q.get("last_price") or 0.0, q.get("close") or 0.0)
        return out

    # ---- history ---------------------------------------------------------
    def history(self, inst: Instrument, start: date, end: date | None = None) -> list[dict]:
        end = end or date.today()
        bars = self.db.scalars(
            select(PriceBar).where(PriceBar.instrument_id == inst.id, PriceBar.bar_date >= start, PriceBar.bar_date <= end).order_by(PriceBar.bar_date)
        ).all()
        if not bars and self.adapter is not None and inst.instrument_type in ("EQ", "ETF"):
            try:
                rows = self.adapter.get_historical(inst.symbol, inst.exchange, datetime.combine(start, datetime.min.time()), datetime.combine(end, datetime.max.time()))
                for r in rows:
                    if r["time"] is None:
                        continue
                    self.db.merge(PriceBar(instrument_id=inst.id, bar_date=r["time"].date(), open=r["open"], high=r["high"], low=r["low"], close=r["close"], volume=r["volume"] or 0, source="groww"))
                self.db.commit()
                bars = self.db.scalars(select(PriceBar).where(PriceBar.instrument_id == inst.id, PriceBar.bar_date >= start).order_by(PriceBar.bar_date)).all()
            except Exception as exc:
                log.warning("history_fetch_failed", symbol=inst.symbol, error=str(exc))
        return [{"time": b.bar_date.isoformat(), "open": b.open, "high": b.high, "low": b.low, "close": b.close, "volume": b.volume} for b in bars]

    # ---- mutual funds ----------------------------------------------------
    def refresh_mf_nav(self, scheme: MutualFundScheme) -> bool:
        """Pull latest NAV from mfapi.in when a scheme code is known. Safe to call often (cached)."""
        if not scheme.scheme_code or not scheme.scheme_code.isdigit():
            return False
        key = f"nav:{scheme.scheme_code}"
        if cache.get(key):
            return False
        try:
            r = httpx.get(f"{settings.MFAPI_BASE_URL}/mf/{scheme.scheme_code}/latest", timeout=6)
            r.raise_for_status()
            data = r.json().get("data") or []
            if data:
                scheme.nav = float(data[0]["nav"])
                scheme.nav_date = datetime.strptime(data[0]["date"], "%d-%m-%Y").date()
                self.db.merge(PriceBar(instrument_id=scheme.instrument_id, bar_date=scheme.nav_date, open=scheme.nav, high=scheme.nav, low=scheme.nav, close=scheme.nav, volume=0, source="mfapi"))
                self.db.commit()
                cache.set(key, True, 3600)
                return True
        except Exception as exc:
            log.warning("mf_nav_refresh_failed", scheme=scheme.scheme_code, error=str(exc))
        return False

    def search_mf(self, query: str) -> list[dict]:
        try:
            r = httpx.get(f"{settings.MFAPI_BASE_URL}/mf/search", params={"q": query}, timeout=6)
            r.raise_for_status()
            return [{"scheme_code": str(x["schemeCode"]), "name": x["schemeName"]} for x in r.json()[:20]]
        except Exception:
            return []

    # ---- indices ---------------------------------------------------------
    def indices(self, live: bool = False) -> list[dict]:
        rows = []
        for inst in self.db.scalars(select(Instrument).where(Instrument.instrument_type == "INDEX").order_by(Instrument.symbol)).all():
            q = self.quote(inst, live=live)
            rows.append({"symbol": inst.symbol, "name": inst.name, **{k: q.get(k) for k in ("last_price", "day_change", "day_change_pct", "source", "is_live", "as_of")}})
        return rows


def get_market_service(db: Session, adapter=None) -> MarketDataService:
    return MarketDataService(db, adapter)


def days_for_range(rng: str) -> int:
    return {"1D": 1, "1W": 7, "1M": 30, "3M": 91, "6M": 182, "1Y": 365, "3Y": 1095, "ALL": 3650}.get(rng.upper(), 365)


def start_for_range(rng: str, today: date | None = None) -> date:
    today = today or date.today()
    return today - timedelta(days=days_for_range(rng))
