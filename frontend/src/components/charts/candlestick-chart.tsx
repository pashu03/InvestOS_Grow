"use client";

import { useEffect, useRef } from "react";
import { useTheme } from "next-themes";
import { ColorType, CrosshairMode, createChart, type IChartApi, type ISeriesApi, type Time } from "lightweight-charts";
import type { Bar } from "@/lib/types";

interface Props {
  bars: Bar[];
  overlays?: { name: string; color: string; values: (number | null)[] }[];
  height?: number;
  showVolume?: boolean;
}

/** Lightweight Charts needs concrete colours; resolve CSS custom properties to their computed value. */
function resolveColor(color: string): string {
  const m = color.match(/^var\((--[\w-]+)\)$/);
  if (!m || typeof window === "undefined") return color;
  const v = getComputedStyle(document.documentElement).getPropertyValue(m[1]!).trim();
  return v || "#888888";
}

/** TradingView Lightweight Charts candlestick with optional moving-average overlays and volume. */
export function CandlestickChart({ bars, overlays = [], height = 360, showVolume = true }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const { resolvedTheme } = useTheme();

  useEffect(() => {
    const el = ref.current;
    if (!el || !bars.length) return;
    const dark = resolvedTheme === "dark";
    const text = dark ? "#a3a29a" : "#52514e";
    const grid = dark ? "#26262a" : "#eceae6";
    const chart = createChart(el, {
      height,
      layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: text, fontFamily: "inherit", fontSize: 11 },
      grid: { vertLines: { color: grid }, horzLines: { color: grid } },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.08, bottom: showVolume ? 0.25 : 0.08 } },
      timeScale: { borderVisible: false, timeVisible: false, rightOffset: 2 },
      handleScroll: { pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
      handleScale: { axisPressedMouseMove: true, mouseWheel: true, pinch: true },
    });
    chartRef.current = chart;
    const candles: ISeriesApi<"Candlestick"> = chart.addCandlestickSeries({
      upColor: dark ? "#2fc02f" : "#0a7f0a",
      downColor: dark ? "#f06b6b" : "#c62f2f",
      wickUpColor: dark ? "#2fc02f" : "#0a7f0a",
      wickDownColor: dark ? "#f06b6b" : "#c62f2f",
      borderVisible: false,
    });
    candles.setData(bars.map((b) => ({ time: b.time as Time, open: b.open, high: b.high, low: b.low, close: b.close })));
    if (showVolume) {
      const vol = chart.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "vol" });
      chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
      vol.setData(bars.map((b) => ({ time: b.time as Time, value: b.volume, color: b.close >= b.open ? (dark ? "rgba(47,192,47,0.35)" : "rgba(10,127,10,0.3)") : dark ? "rgba(240,107,107,0.35)" : "rgba(198,47,47,0.3)" })));
    }
    overlays.forEach((o) => {
      const line = chart.addLineSeries({ color: resolveColor(o.color), lineWidth: 2, priceLineVisible: false, lastValueVisible: false, title: o.name });
      line.setData(bars.map((b, i) => ({ time: b.time as Time, value: o.values[i] })).filter((p): p is { time: Time; value: number } => typeof p.value === "number"));
    });
    chart.timeScale().fitContent();
    const ro = new ResizeObserver(() => chart.applyOptions({ width: el.clientWidth }));
    ro.observe(el);
    chart.applyOptions({ width: el.clientWidth });
    return () => {
      ro.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, [bars, overlays, height, showVolume, resolvedTheme]);

  return <div ref={ref} className="w-full" style={{ height }} />;
}
