"use client";

import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { cn, formatCompactINR, formatINR } from "@/lib/utils";

export function Sparkline({ values, className, height = 36, positive }: { values: number[]; className?: string; height?: number; positive?: boolean }) {
  const data = values.map((v, i) => ({ i, v }));
  const up = positive ?? (values.length > 1 ? values[values.length - 1]! >= values[0]! : true);
  const c = up ? "var(--gain)" : "var(--loss)";
  return (
    <div className={cn("w-full", className)} style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 2, bottom: 2, left: 0, right: 0 }}>
          <defs>
            <linearGradient id={`sp-${up ? "u" : "d"}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={c} stopOpacity={0.25} />
              <stop offset="100%" stopColor={c} stopOpacity={0} />
            </linearGradient>
          </defs>
          <Area type="monotone" dataKey="v" stroke={c} strokeWidth={1.5} fill={`url(#sp-${up ? "u" : "d"})`} dot={false} isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function HealthGauge({ score, grade, size = 140 }: { score: number; grade: string; size?: number }) {
  const r = (size - 14) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, score)) / 100;
  const arc = c * 0.75;
  const color = score >= 80 ? "var(--gain)" : score >= 65 ? "var(--series-1)" : score >= 50 ? "var(--warning)" : "var(--loss)";
  return (
    <div className="relative mx-auto" style={{ width: size, height: size }} role="img" aria-label={`Health score ${score} out of 100, grade ${grade}`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-[135deg]">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--muted)" strokeWidth="10" strokeDasharray={`${arc} ${c}`} strokeLinecap="round" />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth="10" strokeDasharray={`${arc * pct} ${c}`} strokeLinecap="round" style={{ transition: "stroke-dasharray .6s ease" }} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-3xl font-semibold tabular leading-none">{Math.round(score)}</span>
        <span className="mt-1 text-[11px] font-medium text-muted-foreground">Grade {grade}</span>
      </div>
    </div>
  );
}

export function HBarList({ rows, max, color = "var(--series-1)", format = (v: number) => formatINR(v, { compact: true }), className }: { rows: { label: string; value: number; pct?: number; color?: string }[]; max?: number; color?: string; format?: (v: number) => string; className?: string }) {
  const m = max ?? Math.max(...rows.map((r) => Math.abs(r.value)), 1);
  return (
    <ul className={cn("space-y-2", className)}>
      {rows.map((r) => (
        <li key={r.label} className="text-xs">
          <div className="mb-1 flex items-center justify-between gap-2">
            <span className="truncate">{r.label}</span>
            <span className="tabular text-muted-foreground shrink-0">{format(r.value)}{r.pct !== undefined ? ` · ${r.pct.toFixed(1)}%` : ""}</span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
            <div className="h-full rounded-full" style={{ width: `${Math.min(100, (Math.abs(r.value) / m) * 100)}%`, background: r.color ?? color }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

export function SimpleBarChart({ data, x, y, height = 220, color = "var(--series-1)", colorBy, format = formatCompactINR }: { data: Record<string, unknown>[]; x: string; y: string; height?: number; color?: string; colorBy?: (d: Record<string, unknown>) => string; format?: (v: number) => string }) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 4, left: 0, bottom: 0 }} barCategoryGap="25%">
          <CartesianGrid vertical={false} />
          <XAxis dataKey={x} tickLine={false} axisLine={false} minTickGap={16} />
          <YAxis tickFormatter={(v) => format(v).replace("₹", "").replace(" ", "")} tickLine={false} axisLine={false} width={48} />
          <Tooltip cursor={{ fill: "var(--muted)" }} content={({ active, payload, label }) => (active && payload?.length ? <div className="chart-tooltip"><p className="font-medium">{String(label)}</p><p className="tabular">{format(Number(payload[0]!.value))}</p></div> : null)} />
          <Bar dataKey={y} radius={[4, 4, 0, 0]} isAnimationActive={false}>
            {data.map((d, i) => (
              <Cell key={i} fill={colorBy ? colorBy(d) : color} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SimpleLineChart({ data, x, y, height = 200, color = "var(--series-1)", format = (v: number) => v.toFixed(1), domain }: { data: Record<string, unknown>[]; x: string; y: string; height?: number; color?: string; format?: (v: number) => string; domain?: [number | string, number | string] }) {
  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 4, left: 0, bottom: 0 }}>
          <CartesianGrid vertical={false} />
          <XAxis dataKey={x} tickLine={false} axisLine={false} minTickGap={24} />
          <YAxis tickLine={false} axisLine={false} width={36} domain={domain ?? ["auto", "auto"]} />
          <Tooltip content={({ active, payload, label }) => (active && payload?.length ? <div className="chart-tooltip"><p className="font-medium">{String(label)}</p><p className="tabular">{format(Number(payload[0]!.value))}</p></div> : null)} />
          <Line type="monotone" dataKey={y} stroke={color} strokeWidth={2} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
