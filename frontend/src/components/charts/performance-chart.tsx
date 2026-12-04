"use client";

import { useMemo, useState } from "react";
import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { SeriesPoint } from "@/lib/types";
import { cn, formatCompactINR, formatDate, formatINR } from "@/lib/utils";

type Mode = "value" | "rebased";

export function PerformanceChart({ series, rebased, height = 280, className }: { series: SeriesPoint[]; rebased?: { portfolio: number[]; nifty: number[]; sensex: number[] }; height?: number; className?: string }) {
  const [mode, setMode] = useState<Mode>("value");
  const data = useMemo(() => {
    if (mode === "rebased" && rebased) {
      return series.map((s, i) => ({ date: s.date, portfolio: rebased.portfolio[i], nifty: rebased.nifty[i] ?? null, sensex: rebased.sensex[i] ?? null }));
    }
    return series.map((s) => ({ date: s.date, portfolio: s.value, invested: s.invested }));
  }, [series, rebased, mode]);
  const isUp = series.length > 1 && series[series.length - 1]!.value >= series[0]!.value;
  const stroke = isUp ? "var(--gain)" : "var(--loss)";
  const tickEvery = Math.max(1, Math.floor(data.length / 6));
  const canCompare = !!rebased && rebased.nifty.length > 1;

  if (!series.length) {
    return <div className="flex h-48 items-center justify-center text-xs text-muted-foreground">No history for this period.</div>;
  }

  return (
    <div className={cn("w-full", className)}>
      {canCompare && (
        <div className="mb-2 flex justify-end">
          <div className="inline-flex rounded-md bg-muted p-0.5 text-[11px] font-medium">
            {(["value", "rebased"] as Mode[]).map((m) => (
              <button key={m} type="button" onClick={() => setMode(m)} className={cn("rounded px-2 py-1", mode === m ? "bg-card shadow-sm" : "text-muted-foreground")}>{m === "value" ? "Value" : "vs Benchmarks"}</button>
            ))}
          </div>
        </div>
      )}
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="pfFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={stroke} stopOpacity={0.22} />
                <stop offset="100%" stopColor={stroke} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} strokeDasharray="0" />
            <XAxis dataKey="date" tickFormatter={(d) => formatDate(d, "short")} interval={tickEvery} tickLine={false} axisLine={false} minTickGap={24} />
            <YAxis tickFormatter={(v) => (mode === "rebased" ? `${Math.round(v)}` : formatCompactINR(v).replace("₹", "").replace(" ", ""))} tickLine={false} axisLine={false} width={48} domain={["auto", "auto"]} />
            <Tooltip
              content={({ active, payload, label }) => {
                if (!active || !payload?.length) return null;
                return (
                  <div className="chart-tooltip">
                    <p className="mb-1 font-medium">{formatDate(String(label))}</p>
                    {payload.map((p) => (
                      <p key={String(p.dataKey)} className="flex items-center justify-between gap-4 tabular">
                        <span className="flex items-center gap-1.5 text-muted-foreground"><span className="inline-block h-2 w-2 rounded-full" style={{ background: p.color }} />{String(p.name)}</span>
                        <span>{mode === "rebased" ? Number(p.value).toFixed(1) : formatINR(Number(p.value))}</span>
                      </p>
                    ))}
                  </div>
                );
              }}
            />
            {/* Recharts 2 ignores series nested in fragments, so each series is a direct conditional child. */}
            {mode === "value" && <Area type="monotone" dataKey="portfolio" name="Portfolio" stroke={stroke} strokeWidth={2} fill="url(#pfFill)" dot={false} activeDot={{ r: 4 }} isAnimationActive={false} />}
            {mode === "value" && <Line type="monotone" dataKey="invested" name="Invested" stroke="var(--muted-foreground)" strokeWidth={1.5} strokeDasharray="4 3" dot={false} isAnimationActive={false} />}
            {mode === "rebased" && <Line type="monotone" dataKey="portfolio" name="Portfolio" stroke="var(--series-1)" strokeWidth={2} dot={false} isAnimationActive={false} />}
            {mode === "rebased" && <Line type="monotone" dataKey="nifty" name="NIFTY 50" stroke="var(--series-2)" strokeWidth={2} dot={false} isAnimationActive={false} />}
            {mode === "rebased" && <Line type="monotone" dataKey="sensex" name="SENSEX" stroke="var(--series-3)" strokeWidth={2} dot={false} isAnimationActive={false} />}
            <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, paddingTop: 6 }} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
