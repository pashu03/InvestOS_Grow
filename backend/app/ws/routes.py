"""WebSocket endpoints.

/ws/market  : price ticks for subscribed symbols (demo: deterministic wobble;
              connected: polled broker LTP, since the SDK feed runs on a thread).
/ws/notify  : pushes unread notification counts and new notifications.

Authentication reuses the access cookie; one connection per tab, 1 tick/2s,
bounded subscriptions (max 60 symbols) to keep CPU low on small devices.
"""
from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import func, select

from app.api.deps import ACCESS_COOKIE
from app.core.database import SessionLocal
from app.core.security import decode_token
from app.models import BrokerConnection, Instrument, Notification, User
from app.services.market.service import MarketDataService

ws_router = APIRouter()
MAX_SUBS = 60


def _auth(ws: WebSocket) -> str | None:
    token = ws.cookies.get(ACCESS_COOKIE) or ws.query_params.get("token")
    payload = decode_token(token, "access") if token else None
    return payload["sub"] if payload else None


@ws_router.websocket("/ws/market")
async def market_ws(ws: WebSocket):
    user_id = _auth(ws)
    if not user_id:
        await ws.close(code=4401)
        return
    await ws.accept()
    subs: set[str] = set()
    loop = asyncio.get_running_loop()

    async def recv_loop():
        try:
            while True:
                raw = await ws.receive_text()
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if msg.get("type") == "subscribe":
                    for s in msg.get("symbols", [])[:MAX_SUBS]:
                        if len(subs) < MAX_SUBS:
                            subs.add(str(s).upper())
                elif msg.get("type") == "unsubscribe":
                    for s in msg.get("symbols", []):
                        subs.discard(str(s).upper())
                elif msg.get("type") == "ping":
                    await ws.send_text(json.dumps({"type": "pong"}))
        except WebSocketDisconnect:
            raise
        except Exception:
            return

    def fetch_ticks(symbols: list[str]) -> list[dict]:
        db = SessionLocal()
        try:
            user = db.get(User, user_id)
            adapter = None
            if user and user.data_mode == "connected":
                conn = db.scalar(select(BrokerConnection).where(BrokerConnection.user_id == user_id, BrokerConnection.status == "connected"))
                if conn:
                    try:
                        from app.services.sync import adapter_for

                        adapter = adapter_for(conn)
                    except Exception:
                        adapter = None
            market = MarketDataService(db, adapter)
            insts = db.scalars(select(Instrument).where(Instrument.symbol.in_(symbols))).all()
            if adapter is not None:
                live = market.ltp_map(insts, live=True)
            ticks = []
            for i in insts:
                q = market.quote(i, live=adapter is not None)
                ticks.append({"symbol": i.symbol, "ltp": q.get("last_price"), "change": q.get("day_change"), "change_pct": q.get("day_change_pct"), "source": q.get("source"), "is_live": q.get("is_live", False)})
            return ticks
        finally:
            db.close()

    recv_task = asyncio.create_task(recv_loop())
    try:
        while not recv_task.done():
            if subs:
                ticks = await loop.run_in_executor(None, fetch_ticks, sorted(subs))
                await ws.send_text(json.dumps({"type": "ticks", "at": datetime.now(UTC).isoformat(), "ticks": ticks}))
            await asyncio.sleep(2.0)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        recv_task.cancel()


@ws_router.websocket("/ws/notify")
async def notify_ws(ws: WebSocket):
    user_id = _auth(ws)
    if not user_id:
        await ws.close(code=4401)
        return
    await ws.accept()
    loop = asyncio.get_running_loop()
    last_seen: datetime | None = None

    def poll():
        nonlocal last_seen
        db = SessionLocal()
        try:
            unread = db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user_id, Notification.read == False)) or 0  # noqa: E712
            q = select(Notification).where(Notification.user_id == user_id).order_by(Notification.created_at.desc()).limit(5)
            rows = db.scalars(q).all()
            new = [r for r in rows if last_seen is None or r.created_at.replace(tzinfo=UTC) > last_seen] if last_seen else []
            if rows:
                last_seen = max(r.created_at.replace(tzinfo=UTC) for r in rows)
            return unread, [{"id": n.id, "category": n.category, "severity": n.severity, "title": n.title, "body": n.body, "created_at": n.created_at.isoformat()} for n in new]
        finally:
            db.close()

    try:
        while True:
            unread, new = await loop.run_in_executor(None, poll)
            await ws.send_text(json.dumps({"type": "notifications", "unread": unread, "new": new}))
            try:
                await asyncio.wait_for(ws.receive_text(), timeout=15.0)
            except asyncio.TimeoutError:
                pass
    except (WebSocketDisconnect, RuntimeError):
        pass
