"use client";

import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { InfoTip } from "@/components/ui/tooltip";
import { cn, formatINR, formatPct, pnlClass } from "@/lib/utils";

export function PageHeader({ title, description, actions, children }: { title: string; description?: string; actions?: React.ReactNode; children?: React.ReactNode }) {
  return (
    <div className="mb-4 sm:mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        <h2 className="text-xl font-semibold sm:text-2xl">{title}</h2>
        {description && <p className="mt-1 text-sm text-muted-foreground">{description}</p>}
        {children}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Pnl({ value, pct, compact, className, showIcon = true, decimals }: { value?: number | null; pct?: number | null; compact?: boolean; className?: string; showIcon?: boolean; decimals?: boolean }) {
  const v = value ?? pct ?? 0;
  const Icon = v > 0 ? ArrowUpRight : v < 0 ? ArrowDownRight : Minus;
  return (
    <span className={cn("inline-flex items-center gap-0.5 tabular whitespace-nowrap", pnlClass(v), className)}>
      {showIcon && <Icon className="h-3.5 w-3.5 shrink-0" />}
      {value !== undefined && value !== null && <span>{formatINR(value, { compact, sign: true, decimals })}</span>}
      {pct !== undefined && pct !== null && <span className={value !== undefined && value !== null ? "opacity-80" : ""}>{value !== undefined && value !== null ? ` (${formatPct(pct)})` : formatPct(pct)}</span>}
    </span>
  );
}

export function StatTile({ label, value, sub, delta, deltaPct, hint, loading, className, accent }: { label: string; value?: string | number | null; sub?: React.ReactNode; delta?: number | null; deltaPct?: number | null; hint?: string; loading?: boolean; className?: string; accent?: "gain" | "loss" | "neutral" }) {
  return (
    <Card className={cn("p-4 sm:p-5 flex flex-col gap-1.5 min-w-0", className)}>
      <div className="flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
        <span className="truncate">{label}</span>
        {hint && <InfoTip text={hint} />}
      </div>
      {loading ? (
        <>
          <Skeleton className="h-7 w-28" />
          <Skeleton className="h-3 w-20" />
        </>
      ) : (
        <>
          <p className={cn("text-xl sm:text-2xl xl:text-[1.35rem] 2xl:text-2xl 3xl:text-3xl font-semibold tabular truncate leading-tight", accent === "gain" && "text-gain", accent === "loss" && "text-loss")} title={typeof value === "string" ? value : undefined}>{value ?? "—"}</p>
          {(delta !== undefined || deltaPct !== undefined) && <Pnl value={delta} pct={deltaPct} compact className="text-xs" />}
          {sub && <div className="text-xs text-muted-foreground truncate">{sub}</div>}
        </>
      )}
    </Card>
  );
}

export const RANGES = ["1D", "1W", "1M", "3M", "6M", "1Y", "3Y", "ALL"] as const;

export function RangeSelector({ value, onChange, options = RANGES as unknown as string[], className }: { value: string; onChange: (r: string) => void; options?: string[]; className?: string }) {
  return (
    <div role="radiogroup" aria-label="Date range" className={cn("inline-flex max-w-full overflow-x-auto no-scrollbar rounded-lg bg-muted p-0.5", className)}>
      {options.map((r) => (
        <button
          key={r}
          type="button"
          role="radio"
          aria-checked={value === r}
          onClick={() => onChange(r)}
          className={cn("min-w-[40px] rounded-md px-2.5 py-1.5 text-[11px] font-semibold transition-colors", value === r ? "bg-card text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground")}
        >
          {r}
        </button>
      ))}
    </div>
  );
}

export function SectionTitle({ children, action, className }: { children: React.ReactNode; action?: React.ReactNode; className?: string }) {
  return (
    <div className={cn("mb-3 flex items-center justify-between gap-2", className)}>
      <h3 className="text-sm font-semibold">{children}</h3>
      {action}
    </div>
  );
}

export function DemoBanner({ show }: { show?: boolean }) {
  if (!show) return null;
  return (
    <div className="mb-4 rounded-lg border border-warning/40 bg-[color-mix(in_oklab,var(--warning)_10%,transparent)] px-3 py-2 text-xs text-foreground/80">
      <strong className="font-semibold">Demo data.</strong> You are looking at a simulated portfolio. Connect your Groww account from <a href="/brokers" className="underline underline-offset-2">Broker Integrations</a> to see real holdings.
    </div>
  );
}
