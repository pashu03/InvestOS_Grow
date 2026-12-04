"use client";

import { useEffect, useRef, useState } from "react";
import { WS_URL } from "@/lib/api";

export interface Tick {
  symbol: string;
  ltp: number | null;
  change: number | null;
  change_pct: number | null;
  source: string;
  is_live: boolean;
}

/**
 * Subscribes to live price ticks over WebSocket for the given symbols.
 * Reconnects with backoff; pauses while the tab is hidden to save battery.
 */
export function useTicker(symbols: string[]) {
  const [ticks, setTicks] = useState<Record<string, Tick>>({});
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const key = symbols.slice().sort().join(",");

  useEffect(() => {
    if (!key) return;
    let attempt = 0;
    let closed = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const connect = () => {
      if (closed || document.hidden) return;
      const ws = new WebSocket(`${WS_URL}/ws/market`);
      wsRef.current = ws;
      ws.onopen = () => {
        attempt = 0;
        setConnected(true);
        ws.send(JSON.stringify({ type: "subscribe", symbols: key.split(",") }));
      };
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.type === "ticks") {
            setTicks((prev) => {
              const next = { ...prev };
              for (const t of msg.ticks as Tick[]) next[t.symbol] = t;
              return next;
            });
          }
        } catch {
          /* ignore */
        }
      };
      ws.onclose = () => {
        setConnected(false);
        if (closed) return;
        attempt += 1;
        timer = setTimeout(connect, Math.min(15000, 1000 * 2 ** attempt));
      };
      ws.onerror = () => ws.close();
    };

    const onVisibility = () => {
      if (document.hidden) wsRef.current?.close();
      else if (!wsRef.current || wsRef.current.readyState === WebSocket.CLOSED) connect();
    };
    document.addEventListener("visibilitychange", onVisibility);
    connect();
    return () => {
      closed = true;
      document.removeEventListener("visibilitychange", onVisibility);
      if (timer) clearTimeout(timer);
      wsRef.current?.close();
    };
  }, [key]);

  return { ticks, connected };
}
