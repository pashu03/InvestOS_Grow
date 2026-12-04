"use client";

import Link from "next/link";
import { ArrowRight, CalendarClock, Sparkles } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { SourceBadge } from "@/components/ui/misc";
import { DemoBanner, PageHeader, Pnl, RangeSelector, StatTile } from "@/components/finance/widgets";
import { PerformanceChart } from "@/components/charts/performance-chart";
import { AllocationDonut } from "@/components/charts/allocation-donut";
import { HealthGauge, HBarList } from "@/components/charts/small-charts";
import { useAIBrief, useAllocation, useHealth, useMovers, usePerformance, useSummary, useTransactions, useUpcoming } from "@/lib/queries";
import { useUI } from "@/stores/ui";
import { assetLabel, formatDate, formatINR, formatPct, timeAgo } from "@/lib/utils";
import type { HoldingRow } from "@/lib/types";

function MoverList({ rows, title, metric }: { rows?: HoldingRow[]; title: string; metric: "pnl_pct" | "day_change_pct" }) {
  return (
    <div>
      <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">{title}</p>
      {!rows ? <Skeleton className="h-24 w-full" /> : rows.length === 0 ? <p className="text-xs text-muted-foreground">No holdings.</p> : (
        <ul className="divide-y divide-border">
          {rows.map((r) => (
            <li key={r.id} className="flex items-center justify-between gap-2 py-1.5 text-xs">
              <Link href={`/stocks/${r.symbol}`} className="min-w-0 flex-1 truncate font-medium hover:underline">{r.symbol}</Link>
              <span className="tabular text-muted-foreground hidden xs:inline">{formatINR(r.current_value, { compact: true })}</span>
              <Pnl pct={r[metric]} className="w-20 justify-end" />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function OverviewPage() {
  const { range, setRange } = useUI();
  const summary = useSummary();
  const perf = usePerformance(range);
  const alloc = useAllocation();
  const movers = useMovers();
  const health = useHealth();
  const upcoming = useUpcoming();
  const brief = useAIBrief();
  const txns = useTransactions({ page_size: 6 });
  const s = summary.data;

  return (
    <>
      <PageHeader title="Overview" description={s ? <>Updated {timeAgo(s.as_of)} · <SourceBadge source={s.data_source} isLive={!s.is_demo} /></> as unknown as string : undefined} actions={<RangeSelector value={range} onChange={setRange} />} />
      <DemoBanner show={s?.is_demo} />

      {summary.isError ? <ErrorState error={summary.error} onRetry={() => summary.refetch()} compact /> : (
        <div className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 2xl:grid-cols-6">
          <StatTile label="Current value" loading={summary.isLoading} value={formatINR(s?.current_value)} delta={s?.day_pnl} deltaPct={s?.day_pnl_pct} sub="Today" className="col-span-2 md:col-span-1 2xl:col-span-2" />
          <StatTile label="Invested" loading={summary.isLoading} value={formatINR(s?.total_invested)} sub={`${s?.holdings_count ?? 0} holdings`} />
          <StatTile label="Unrealised P&L" loading={summary.isLoading} value={formatINR(s?.unrealized_pnl, { sign: true })} deltaPct={s?.unrealized_pnl_pct} accent={s ? (s.unrealized_pnl >= 0 ? "gain" : "loss") : undefined} />
          <StatTile label="XIRR" loading={summary.isLoading} value={s?.xirr_pct != null ? formatPct(s.xirr_pct, { sign: false }) : "—"} sub={s?.cagr_pct != null ? `CAGR ${formatPct(s.cagr_pct, { sign: false })}` : "Annualised, money-weighted"} hint="Money-weighted annualised return accounting for every cash flow (SIPs, buys, sells, dividends)." />
          <StatTile label="Realised + dividends" loading={summary.isLoading} value={formatINR((s?.realized_pnl ?? 0) + (s?.dividends ?? 0), { sign: true })} sub={`Cash ${formatINR(s?.available_cash, { compact: true })}`} />
        </div>
      )}

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader className="flex-row items-start justify-between gap-2">
            <div>
              <CardTitle>Portfolio performance</CardTitle>
              <CardDescription>
                {perf.data?.comparison?.portfolio.return_pct != null ? (
                  <>
                    {range}: <Pnl pct={perf.data.comparison.portfolio.return_pct} showIcon={false} className="font-medium" /> · NIFTY 50 <Pnl pct={perf.data.comparison.benchmarks["NIFTY 50"]?.return_pct} showIcon={false} /> · Period P&L <Pnl value={perf.data.period_pnl} compact showIcon={false} />
                  </>
                ) : "Value vs invested, with benchmarks"}
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            {perf.isLoading ? <Skeleton className="h-[280px] w-full" /> : perf.isError ? <ErrorState error={perf.error} onRetry={() => perf.refetch()} compact /> : <PerformanceChart series={perf.data!.series} rebased={perf.data!.rebased} height={280} />}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-start justify-between">
            <div>
              <CardTitle>Portfolio health</CardTitle>
              <CardDescription>Explainable score out of 100</CardDescription>
            </div>
            <Button asChild variant="ghost" size="sm"><Link href="/risk">Details <ArrowRight /></Link></Button>
          </CardHeader>
          <CardContent>
            {health.isLoading ? <Skeleton className="mx-auto h-36 w-36 rounded-full" /> : health.isError ? <ErrorState error={health.error} compact /> : (
              <>
                <HealthGauge score={health.data!.score} grade={health.data!.grade} />
                <p className="mt-2 text-center text-xs text-muted-foreground">Risk level: <span className="font-medium capitalize text-foreground">{health.data!.risk_level.replace("_", " ")}</span></p>
                <ul className="mt-4 space-y-2">
                  {health.data!.improvements.slice(0, 3).map((i) => (
                    <li key={i.key} className="rounded-md bg-muted/50 px-3 py-2 text-xs">
                      <div className="flex justify-between font-medium"><span>{i.label}</span><span className="tabular text-muted-foreground">{i.score.toFixed(0)}</span></div>
                      <p className="mt-0.5 text-muted-foreground line-clamp-2">{i.explanation}</p>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Asset allocation</CardTitle><CardDescription>By asset class</CardDescription></CardHeader>
          <CardContent>{alloc.isLoading ? <Skeleton className="h-48 w-full" /> : alloc.isError ? <ErrorState error={alloc.error} compact /> : <AllocationDonut rows={alloc.data!.by_asset_class} total={s?.current_value} height={180} className="sm:grid-cols-1 xl:grid-cols-1" />}</CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Sector exposure</CardTitle><CardDescription>Direct equity and funds</CardDescription></CardHeader>
          <CardContent>
            {alloc.isLoading ? <Skeleton className="h-48 w-full" /> : alloc.data ? (
              <>
                <HBarList rows={alloc.data.by_sector.slice(0, 7).map((r) => ({ label: r.label, value: r.value, pct: r.pct }))} />
                {alloc.data.concentration.warnings.length > 0 && (
                  <div className="mt-3 space-y-1">
                    {alloc.data.concentration.warnings.map((w) => <Badge key={w.label + w.type} variant="warning" className="whitespace-normal text-left">{w.message}</Badge>)}
                  </div>
                )}
              </>
            ) : null}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div><CardTitle className="flex items-center gap-1.5"><Sparkles className="h-3.5 w-3.5 text-primary" /> AI insights</CardTitle><CardDescription>Generated from your numbers</CardDescription></div>
            <Button asChild variant="ghost" size="sm"><Link href="/assistant">Ask <ArrowRight /></Link></Button>
          </CardHeader>
          <CardContent>
            {brief.isLoading ? <Skeleton className="h-40 w-full" /> : brief.isError ? <ErrorState error={brief.error} compact /> : (
              <ul className="space-y-2">
                {brief.data!.insights.slice(0, 6).map((i, idx) => (
                  <li key={idx} className="flex gap-2 text-xs">
                    <Badge variant={i.kind === "fact" ? "info" : i.kind === "estimate" ? "warning" : "muted"} className="h-5 shrink-0 capitalize">{i.kind}</Badge>
                    <span className="leading-5">{i.text}</span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Top & bottom performers</CardTitle><CardDescription>By overall return</CardDescription></CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2 xl:grid-cols-1">
            <MoverList rows={movers.data?.top_performers} title="Top performers" metric="pnl_pct" />
            <MoverList rows={movers.data?.underperformers} title="Underperformers" metric="pnl_pct" />
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="flex items-center gap-1.5"><CalendarClock className="h-3.5 w-3.5" /> Upcoming</CardTitle><CardDescription>SIPs and corporate actions, next 45 days</CardDescription></CardHeader>
          <CardContent>
            {upcoming.isLoading ? <Skeleton className="h-40 w-full" /> : upcoming.data && (upcoming.data.sips.length || upcoming.data.corporate_actions.length) ? (
              <ul className="divide-y divide-border">
                {upcoming.data.sips.map((x) => (
                  <li key={x.id} className="flex items-center justify-between gap-2 py-2 text-xs">
                    <div className="min-w-0"><p className="truncate font-medium">{x.name}</p><p className="text-muted-foreground">SIP · {formatDate(x.next_date)}</p></div>
                    <span className="tabular font-medium">{formatINR(x.amount)}</span>
                  </li>
                ))}
                {upcoming.data.corporate_actions.map((x) => (
                  <li key={x.id} className="flex items-center justify-between gap-2 py-2 text-xs">
                    <div className="min-w-0"><p className="truncate font-medium">{x.symbol} · <span className="capitalize">{x.type}</span></p><p className="truncate text-muted-foreground">{x.details.label ?? ""} · ex {formatDate(x.ex_date)}</p></div>
                    <Badge variant="outline" className="capitalize">{x.type}</Badge>
                  </li>
                ))}
              </ul>
            ) : <EmptyState title="Nothing scheduled" description="Add a SIP or hold dividend-paying stocks to see upcoming events." className="py-6" />}
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div><CardTitle>Recent transactions</CardTitle><CardDescription>Latest ledger entries</CardDescription></div>
            <Button asChild variant="ghost" size="sm"><Link href="/orders?tab=transactions">All <ArrowRight /></Link></Button>
          </CardHeader>
          <CardContent>
            {txns.isLoading ? <Skeleton className="h-40 w-full" /> : txns.data?.items.length ? (
              <ul className="divide-y divide-border">
                {txns.data.items.map((t) => (
                  <li key={t.id} className="flex items-center justify-between gap-2 py-2 text-xs">
                    <div className="min-w-0 flex items-center gap-2">
                      <Badge variant={t.type === "sell" ? "loss" : t.type === "dividend" ? "gain" : "info"} className="w-14 justify-center uppercase">{t.type}</Badge>
                      <div className="min-w-0"><p className="truncate font-medium">{t.symbol}</p><p className="text-muted-foreground">{formatDate(t.date)} · {assetLabel(t.asset_class)}</p></div>
                    </div>
                    <span className="tabular">{formatINR(t.amount)}</span>
                  </li>
                ))}
              </ul>
            ) : <EmptyState title="No transactions yet" className="py-6" />}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
