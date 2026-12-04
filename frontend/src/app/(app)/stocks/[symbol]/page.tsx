"use client";

import { useMemo, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Bell, ShoppingCart, Star } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { SourceBadge } from "@/components/ui/misc";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PageHeader, Pnl, RangeSelector } from "@/components/finance/widgets";
import { CandlestickChart } from "@/components/charts/candlestick-chart";
import { SimpleLineChart } from "@/components/charts/small-charts";
import { OrderDialog } from "@/components/finance/order-dialog";
import { useHistory, useHoldings, useInstrument, useInvalidate, useWatchlists, keys } from "@/lib/queries";
import { api } from "@/lib/api";
import { formatDate, formatINR, formatNumber } from "@/lib/utils";
import { useTicker } from "@/lib/use-ticker";

const FUND_LABELS: Record<string, string> = { pe: "P/E", pb: "P/B", roe: "ROE %", debt_to_equity: "Debt / Equity", dividend_yield: "Dividend yield %", market_cap: "Market cap (₹ Cr)", beta: "Beta (1Y)" };

export default function StockDetailPage() {
  const { symbol } = useParams<{ symbol: string }>();
  const sym = decodeURIComponent(symbol).toUpperCase();
  const [range, setRange] = useState("1Y");
  const [orderOpen, setOrderOpen] = useState<"BUY" | "SELL" | null>(null);
  const inst = useInstrument(sym);
  const hist = useHistory(sym, range);
  const holdings = useHoldings();
  const wls = useWatchlists();
  const invalidate = useInvalidate();
  const { ticks } = useTicker([sym]);
  const tick = ticks[sym];
  const quote = inst.data?.quote as Record<string, number | string | null> | undefined;
  const ltp = tick?.ltp ?? (quote?.last_price as number | null);
  const held = holdings.data?.items.find((h) => h.symbol === sym);
  const inWatchlist = wls.data?.watchlists.some((w) => w.items.some((i) => i.symbol === sym));
  const indicators = useMemo(() => (hist.data?.indicators ?? {}) as Record<string, (number | null)[] | { upper: (number | null)[]; lower: (number | null)[] } | undefined>, [hist.data]);
  const overlays = useMemo(() => {
    const out: { name: string; color: string; values: (number | null)[] }[] = [];
    if (Array.isArray(indicators.sma_50)) out.push({ name: "SMA 50", color: "var(--series-2)", values: indicators.sma_50 });
    if (Array.isArray(indicators.sma_200)) out.push({ name: "SMA 200", color: "var(--series-7)", values: indicators.sma_200 });
    return out;
  }, [indicators]);
  const rsiData = useMemo(() => (hist.data?.bars ?? []).map((b, i) => ({ t: b.time.slice(5), rsi: (indicators.rsi_14 as (number | null)[] | undefined)?.[i] ?? null })).filter((d) => d.rsi !== null), [hist.data, indicators]);
  const macdData = useMemo(() => (hist.data?.bars ?? []).map((b, i) => ({ t: b.time.slice(5), macd: (indicators.macd as (number | null)[] | undefined)?.[i] ?? null })).filter((d) => d.macd !== null), [hist.data, indicators]);

  const addToWatchlist = async () => {
    const wl = wls.data?.watchlists[0];
    if (!wl || !inst.data) return;
    try {
      await api(`/watchlist/${wl.id}/items`, { body: { instrument_id: inst.data.instrument.id } });
      toast.success(`${sym} added to ${wl.name}`);
      invalidate(keys.watchlists);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  if (inst.isError) return <ErrorState error={inst.error} onRetry={() => inst.refetch()} />;
  const i = inst.data?.instrument;
  const isFund = i?.instrument_type === "MF";

  return (
    <>
      <Link href={isFund ? "/mutual-funds" : "/stocks"} className="mb-2 inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"><ArrowLeft className="h-3.5 w-3.5" /> Back</Link>
      <PageHeader
        title={i ? `${i.symbol}` : sym}
        description={i ? `${i.name} · ${i.sector ?? ""}${i.industry ? ` · ${i.industry}` : ""}` : undefined}
        actions={
          <>
            <Button variant="outline" size="sm" onClick={addToWatchlist} disabled={inWatchlist}><Star className={inWatchlist ? "fill-current" : ""} /> {inWatchlist ? "Watching" : "Watch"}</Button>
            <Button asChild variant="outline" size="sm"><Link href={`/watchlist?alert=${sym}`}><Bell /> Alert</Link></Button>
            {!isFund && <Button size="sm" variant="gain" onClick={() => setOrderOpen("BUY")}><ShoppingCart /> Buy</Button>}
            {!isFund && held && <Button size="sm" variant="loss" onClick={() => setOrderOpen("SELL")}>Sell</Button>}
          </>
        }
      >
        {inst.isLoading ? <Skeleton className="mt-2 h-8 w-40" /> : (
          <div className="mt-2 flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <span className="text-2xl font-semibold tabular sm:text-3xl">{formatINR(ltp, { decimals: true })}</span>
            <Pnl value={tick?.change ?? (quote?.day_change as number)} pct={tick?.change_pct ?? (quote?.day_change_pct as number)} decimals />
            <SourceBadge source={tick?.source ?? (quote?.source as string)} isLive={tick?.is_live ?? Boolean(quote?.is_live)} asOf={quote?.as_of as string} />
          </div>
        )}
      </PageHeader>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader className="flex-row items-center justify-between gap-2">
            <div><CardTitle>{isFund ? "NAV history" : "Price chart"}</CardTitle><CardDescription>{hist.data ? `${hist.data.bars.length} bars · ${hist.data.source}` : ""}</CardDescription></div>
            <RangeSelector value={range} onChange={setRange} options={["1M", "3M", "6M", "1Y", "3Y", "ALL"]} />
          </CardHeader>
          <CardContent>
            {hist.isLoading ? <Skeleton className="h-[360px]" /> : hist.isError ? <ErrorState error={hist.error} compact /> : hist.data!.bars.length ? (
              <>
                <CandlestickChart bars={hist.data!.bars} overlays={isFund ? [] : overlays} showVolume={!isFund} height={340} />
                {!isFund && <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-muted-foreground"><span className="flex items-center gap-1"><span className="h-0.5 w-4 bg-series-2" />SMA 50</span><span className="flex items-center gap-1"><span className="h-0.5 w-4 bg-series-7" />SMA 200</span></div>}
              </>
            ) : <p className="py-10 text-center text-xs text-muted-foreground">No price history.</p>}
          </CardContent>
        </Card>

        <div className="space-y-4">
          {held && (
            <Card>
              <CardHeader><CardTitle>Your position</CardTitle></CardHeader>
              <CardContent className="grid grid-cols-2 gap-3 text-xs">
                <div><p className="text-muted-foreground">Quantity</p><p className="tabular font-medium">{formatNumber(held.quantity, 3)}</p></div>
                <div><p className="text-muted-foreground">Avg price</p><p className="tabular font-medium">{formatINR(held.average_price, { decimals: true })}</p></div>
                <div><p className="text-muted-foreground">Invested</p><p className="tabular font-medium">{formatINR(held.invested)}</p></div>
                <div><p className="text-muted-foreground">Value</p><p className="tabular font-medium">{formatINR(held.current_value)}</p></div>
                <div className="col-span-2"><p className="text-muted-foreground">P&L</p><Pnl value={held.pnl} pct={held.pnl_pct} className="font-medium" /></div>
              </CardContent>
            </Card>
          )}
          <Card>
            <CardHeader><CardTitle>{isFund ? "Scheme details" : "Fundamentals"}</CardTitle><CardDescription>{inst.data?.is_demo_fundamentals ? <Badge variant="warning">Illustrative demo values</Badge> : "Latest available"}</CardDescription></CardHeader>
            <CardContent>
              {inst.isLoading ? <Skeleton className="h-40" /> : isFund && inst.data?.scheme ? (
                <dl className="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
                  {[["AMC", inst.data.scheme.amc], ["Category", inst.data.scheme.category], ["NAV", formatINR(inst.data.scheme.nav as number, { decimals: true })], ["NAV date", formatDate(inst.data.scheme.nav_date as string)], ["Expense ratio", `${inst.data.scheme.expense_ratio}%`], ["AUM (₹ Cr)", formatNumber(inst.data.scheme.aum_crore as number, 0)], ["Risk", inst.data.scheme.risk_label], ["Benchmark", inst.data.scheme.benchmark]].map(([k, v]) => (
                    <div key={String(k)}><dt className="text-muted-foreground">{String(k)}</dt><dd className="font-medium truncate">{String(v ?? "—")}</dd></div>
                  ))}
                </dl>
              ) : (
                <dl className="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
                  {Object.entries(inst.data?.fundamentals ?? {}).filter(([k]) => FUND_LABELS[k]).map(([k, v]) => (
                    <div key={k}><dt className="text-muted-foreground">{FUND_LABELS[k]}</dt><dd className="font-medium tabular">{v === null || v === undefined ? "—" : k === "market_cap" ? formatNumber(v, 0) : formatNumber(v, 2)}</dd></div>
                  ))}
                  <div><dt className="text-muted-foreground">52W high</dt><dd className="font-medium tabular">{formatINR(quote?.week_52_high as number, { decimals: true })}</dd></div>
                  <div><dt className="text-muted-foreground">52W low</dt><dd className="font-medium tabular">{formatINR(quote?.week_52_low as number, { decimals: true })}</dd></div>
                  <div><dt className="text-muted-foreground">Day range</dt><dd className="font-medium tabular">{formatNumber(quote?.low as number)} – {formatNumber(quote?.high as number)}</dd></div>
                  <div><dt className="text-muted-foreground">Volume</dt><dd className="font-medium tabular">{formatNumber(quote?.volume as number, 0)}</dd></div>
                </dl>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {!isFund && (
        <Card className="mt-4">
          <CardHeader><CardTitle>Technical indicators</CardTitle><CardDescription>Computed from stored daily closes</CardDescription></CardHeader>
          <CardContent>
            <Tabs defaultValue="rsi">
              <TabsList><TabsTrigger value="rsi">RSI (14)</TabsTrigger><TabsTrigger value="macd">MACD</TabsTrigger></TabsList>
              <TabsContent value="rsi">{rsiData.length ? <SimpleLineChart data={rsiData} x="t" y="rsi" domain={[0, 100]} color="var(--series-7)" /> : <p className="text-xs text-muted-foreground">Not enough data.</p>}</TabsContent>
              <TabsContent value="macd">{macdData.length ? <SimpleLineChart data={macdData} x="t" y="macd" color="var(--series-3)" /> : <p className="text-xs text-muted-foreground">Not enough data.</p>}</TabsContent>
            </Tabs>
          </CardContent>
        </Card>
      )}

      {isFund && inst.data?.scheme && Array.isArray((inst.data.scheme as { constituents?: unknown[] }).constituents) && (
        <Card className="mt-4">
          <CardHeader><CardTitle>Top holdings</CardTitle></CardHeader>
          <CardContent>
            <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {((inst.data.scheme as { constituents: { name: string; weight_pct: number; sector: string | null }[] }).constituents).sort((a, b) => b.weight_pct - a.weight_pct).map((c) => (
                <li key={c.name} className="flex items-center justify-between rounded-md border border-border px-3 py-2 text-xs"><span className="truncate">{c.name}<span className="ml-1 text-muted-foreground">{c.sector ?? ""}</span></span><span className="tabular font-medium">{c.weight_pct.toFixed(1)}%</span></li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      {inst.data?.corporate_actions.length ? (
        <Card className="mt-4">
          <CardHeader><CardTitle>Corporate actions</CardTitle></CardHeader>
          <CardContent>
            <ul className="divide-y divide-border text-sm">
              {inst.data.corporate_actions.map((a, idx) => <li key={idx} className="flex items-center justify-between py-2"><span><Badge variant="outline" className="mr-2 capitalize">{a.type}</Badge>{a.details.label}</span><span className="text-xs text-muted-foreground">Ex {formatDate(a.ex_date)}</span></li>)}
            </ul>
          </CardContent>
        </Card>
      ) : null}

      {inst.data && orderOpen && <OrderDialog open onOpenChange={(o) => !o && setOrderOpen(null)} instrument={{ id: inst.data.instrument.id, symbol: inst.data.instrument.symbol, name: inst.data.instrument.name }} side={orderOpen} />}
    </>
  );
}
