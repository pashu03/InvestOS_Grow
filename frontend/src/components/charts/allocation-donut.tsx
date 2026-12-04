"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { AllocationRow } from "@/lib/types";
import { SERIES, assetLabel, cn, formatINR } from "@/lib/utils";

/** Donut + legend list. Caps at 7 slices + "Other" to keep colours distinguishable. */
export function AllocationDonut({ rows, labelMap = assetLabel, height = 200, className, total }: { rows: AllocationRow[]; labelMap?: (k: string) => string; height?: number; className?: string; total?: number }) {
  const top = rows.slice(0, 7);
  const rest = rows.slice(7);
  const data = rest.length ? [...top, { label: "Other", value: rest.reduce((a, r) => a + r.value, 0), pct: rest.reduce((a, r) => a + r.pct, 0) }] : top;
  if (!rows.length) return <div className="flex h-40 items-center justify-center text-xs text-muted-foreground">No holdings yet.</div>;
  return (
    <div className={cn("grid grid-cols-1 items-center gap-4 sm:grid-cols-[minmax(0,180px)_1fr]", className)}>
      <div style={{ height }} className="relative w-full">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} dataKey="value" nameKey="label" innerRadius="62%" outerRadius="92%" paddingAngle={2} stroke="var(--card)" strokeWidth={2} isAnimationActive={false}>
              {data.map((_, i) => (
                <Cell key={i} fill={SERIES[i % SERIES.length]} />
              ))}
            </Pie>
            <Tooltip content={({ active, payload }) => (active && payload?.length ? <div className="chart-tooltip"><p className="font-medium">{labelMap(String(payload[0]!.name))}</p><p className="tabular">{formatINR(Number(payload[0]!.value))} · {(payload[0]!.payload as AllocationRow).pct.toFixed(1)}%</p></div> : null)} />
          </PieChart>
        </ResponsiveContainer>
        {total !== undefined && (
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-[10px] uppercase tracking-wide text-muted-foreground">Total</span>
            <span className="text-sm font-semibold tabular">{formatINR(total, { compact: true })}</span>
          </div>
        )}
      </div>
      <ul className="space-y-1.5 text-xs min-w-0">
        {data.map((r, i) => (
          <li key={r.label} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: SERIES[i % SERIES.length] }} />
            <span className="flex-1 truncate">{labelMap(r.label)}</span>
            <span className="tabular text-muted-foreground">{formatINR(r.value, { compact: true })}</span>
            <span className="w-12 text-right tabular font-medium">{r.pct.toFixed(1)}%</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
