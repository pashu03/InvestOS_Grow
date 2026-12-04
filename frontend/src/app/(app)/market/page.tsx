"use client";

import { useState } from "react";
import Link from "next/link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { SourceBadge } from "@/components/ui/misc";
import { PageHeader, Pnl } from "@/components/finance/widgets";
import { useCalendar, useHeatmap, useIndices, useNews } from "@/lib/queries";
import { cn, formatDate, formatNumber } from "@/lib/utils";

function heatColor(pct: number) {
  const a = Math.min(1, Math.abs(pct) / 3);
  return pct >= 0 ? `color-mix(in oklab, var(--gain) ${15 + a * 55}%, var(--card))` : `color-mix(in oklab, var(--loss) ${15 + a * 55}%, var(--card))`;
}

export default function MarketPage() {
  const indices = useIndices();
  const heat = useHeatmap();
  const cal = useCalendar();
  const news = useNews({ limit: 8 });
  const [tab, setTab] = useState("heatmap");

  return (
    <>
      <PageHeader title="Market Explorer" description="Indices, sector heatmap, calendar and headlines." />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {indices.isLoading ? Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-20" />) : indices.isError ? <ErrorState error={indices.error} compact className="col-span-full" /> : indices.data!.items.map((i) => (
          <Card key={i.symbol} className="p-3 sm:p-4">
            <div className="flex items-center justify-between gap-1">
              <p className="truncate text-xs font-medium text-muted-foreground">{i.name}</p>
              <SourceBadge source={i.source} isLive={i.is_live} asOf={i.as_of} className="hidden sm:inline-flex" />
            </div>
            <p className="mt-1 text-lg font-semibold tabular">{formatNumber(i.last_price, 2)}</p>
            <Pnl value={i.day_change} pct={i.day_change_pct} className="text-xs" decimals />
          </Card>
        ))}
      </div>

      <Tabs value={tab} onValueChange={setTab} className="mt-4">
        <TabsList>
          <TabsTrigger value="heatmap">Sector heatmap</TabsTrigger>
          <TabsTrigger value="calendar">Calendar</TabsTrigger>
          <TabsTrigger value="news">Headlines</TabsTrigger>
        </TabsList>
        <TabsContent value="heatmap">
          <Card>
            <CardHeader><CardTitle>Sector performance today</CardTitle><CardDescription>Tile size reflects market cap; colour reflects day change. {heat.data?.is_demo && <Badge variant="warning" className="ml-1">Demo</Badge>}</CardDescription></CardHeader>
            <CardContent>
              {heat.isLoading ? <Skeleton className="h-72" /> : heat.isError ? <ErrorState error={heat.error} compact /> : (
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4 2xl:grid-cols-6">
                  {heat.data!.sectors.map((s) => (
                    <div key={s.sector} className="rounded-lg border border-border p-3" style={{ background: heatColor(s.change_pct) }}>
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-xs font-semibold leading-tight">{s.sector}</p>
                        <Pnl pct={s.change_pct} className="text-xs font-semibold" showIcon={false} />
                      </div>
                      <ul className="mt-2 space-y-0.5">
                        {s.stocks.slice(0, 4).map((st) => (
                          <li key={st.symbol} className="flex items-center justify-between text-[11px]">
                            <Link href={`/stocks/${st.symbol}`} className="truncate hover:underline">{st.symbol}</Link>
                            <span className={cn("tabular", st.change_pct >= 0 ? "text-gain" : "text-loss")}>{st.change_pct >= 0 ? "+" : ""}{st.change_pct.toFixed(2)}%</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="calendar">
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Corporate actions</CardTitle><CardDescription>Dividends, splits and bonuses</CardDescription></CardHeader>
              <CardContent>
                {cal.isLoading ? <Skeleton className="h-48" /> : (
                  <ul className="divide-y divide-border text-sm">
                    {cal.data?.corporate_actions.map((a, i) => (
                      <li key={i} className="flex items-center justify-between gap-2 py-2">
                        <div className="min-w-0"><Link href={`/stocks/${a.symbol}`} className="font-medium hover:underline">{a.symbol}</Link><p className="truncate text-xs text-muted-foreground">{a.details.label}</p></div>
                        <div className="text-right text-xs"><Badge variant="outline" className="capitalize">{a.type}</Badge><p className="mt-1 text-muted-foreground">Ex {formatDate(a.ex_date)}</p></div>
                      </li>
                    ))}
                    {!cal.data?.corporate_actions.length && <li className="py-6 text-center text-xs text-muted-foreground">No upcoming corporate actions.</li>}
                  </ul>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Earnings calendar</CardTitle><CardDescription>Indicative result dates {cal.data?.is_demo && <Badge variant="warning" className="ml-1">Demo</Badge>}</CardDescription></CardHeader>
              <CardContent>
                {cal.isLoading ? <Skeleton className="h-48" /> : (
                  <ul className="divide-y divide-border text-sm">
                    {cal.data?.earnings.map((e) => (
                      <li key={e.symbol} className="flex items-center justify-between gap-2 py-2">
                        <div className="min-w-0"><Link href={`/stocks/${e.symbol}`} className="font-medium hover:underline">{e.symbol}</Link><p className="truncate text-xs text-muted-foreground">{e.event}</p></div>
                        <span className="text-xs tabular text-muted-foreground">{formatDate(e.date)}</span>
                      </li>
                    ))}
                    {!cal.data?.earnings.length && <li className="py-6 text-center text-xs text-muted-foreground">No results scheduled in this window.</li>}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>
        <TabsContent value="news">
          <Card>
            <CardHeader><CardTitle>Market headlines</CardTitle><CardDescription>Sentiment-tagged; <Link href="/news" className="underline">see all</Link></CardDescription></CardHeader>
            <CardContent>
              {news.isLoading ? <Skeleton className="h-48" /> : (
                <ul className="divide-y divide-border">
                  {news.data?.items.map((n) => (
                    <li key={n.id} className="py-3">
                      <div className="flex items-start gap-2">
                        <Badge variant={n.sentiment_label === "positive" ? "gain" : n.sentiment_label === "negative" ? "loss" : "muted"} className="mt-0.5 shrink-0 capitalize">{n.sentiment_label}</Badge>
                        <div className="min-w-0">
                          <p className="text-sm font-medium leading-snug">{n.title}</p>
                          <p className="mt-0.5 text-xs text-muted-foreground">{n.source} · {formatDate(n.published_at)} {n.tickers.length ? `· ${n.tickers.join(", ")}` : ""}</p>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </>
  );
}
