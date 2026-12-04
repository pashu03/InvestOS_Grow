"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { ArrowUpDown, Download, Upload } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Skeleton, SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { DemoBanner, PageHeader, Pnl, StatTile } from "@/components/finance/widgets";
import { AllocationDonut } from "@/components/charts/allocation-donut";
import { useAllocation, useDividends, useHoldings, useOverlap, useSummary, useTax } from "@/lib/queries";
import { assetLabel, cn, formatINR, formatNumber, formatPct } from "@/lib/utils";
import type { HoldingRow } from "@/lib/types";
import { downloadFile } from "@/lib/api";
import { useTicker } from "@/lib/use-ticker";

type SortKey = keyof Pick<HoldingRow, "symbol" | "current_value" | "invested" | "pnl" | "pnl_pct" | "day_change_pct" | "weight_pct" | "quantity">;

function HoldingCard({ h }: { h: HoldingRow }) {
  return (
    <Link href={`/stocks/${h.symbol}`} className="block rounded-lg border border-border bg-card p-3 active:bg-muted/50">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold">{h.symbol}</p>
          <p className="truncate text-xs text-muted-foreground">{h.name}</p>
        </div>
        <Badge variant="muted">{assetLabel(h.asset_class)}</Badge>
      </div>
      <div className="mt-2 grid grid-cols-3 gap-2 text-xs">
        <div><p className="text-muted-foreground">Value</p><p className="tabular font-medium">{formatINR(h.current_value, { compact: true })}</p></div>
        <div><p className="text-muted-foreground">P&L</p><Pnl value={h.pnl} pct={h.pnl_pct} compact showIcon={false} /></div>
        <div><p className="text-muted-foreground">Today</p><Pnl pct={h.day_change_pct} /></div>
      </div>
    </Link>
  );
}

export default function PortfolioPage() {
  const summary = useSummary();
  const holdings = useHoldings();
  const alloc = useAllocation();
  const dividends = useDividends();
  const tax = useTax();
  const overlap = useOverlap();
  const [filter, setFilter] = useState("all");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; dir: "asc" | "desc" }>({ key: "current_value", dir: "desc" });
  const symbols = useMemo(() => (holdings.data?.items ?? []).filter((h) => h.instrument_type !== "MF").map((h) => h.symbol), [holdings.data]);
  const { ticks } = useTicker(symbols);

  const rows = useMemo(() => {
    let r = holdings.data?.items ?? [];
    if (filter !== "all") r = r.filter((h) => h.asset_class === filter);
    if (q) r = r.filter((h) => h.symbol.toLowerCase().includes(q.toLowerCase()) || h.name.toLowerCase().includes(q.toLowerCase()));
    r = r.map((h) => {
      const t = ticks[h.symbol];
      if (!t?.ltp) return h;
      const cv = t.ltp * h.quantity;
      return { ...h, current_price: t.ltp, current_value: cv, pnl: cv - h.invested, pnl_pct: h.invested ? ((cv - h.invested) / h.invested) * 100 : 0, day_change_pct: t.change_pct ?? h.day_change_pct, day_change: (t.change ?? 0) * h.quantity };
    });
    return [...r].sort((a, b) => {
      const av = a[sort.key], bv = b[sort.key];
      const cmp = typeof av === "string" ? String(av).localeCompare(String(bv)) : Number(av) - Number(bv);
      return sort.dir === "asc" ? cmp : -cmp;
    });
  }, [holdings.data, filter, q, sort, ticks]);

  const toggleSort = (key: SortKey) => setSort((s) => ({ key, dir: s.key === key && s.dir === "desc" ? "asc" : "desc" }));
  const classes = Array.from(new Set((holdings.data?.items ?? []).map((h) => h.asset_class)));
  const s = summary.data;
  const Th = ({ k, children, className }: { k: SortKey; children: React.ReactNode; className?: string }) => (
    <TableHead className={className}>
      <button type="button" onClick={() => toggleSort(k)} className={cn("inline-flex items-center gap-1 hover:text-foreground", sort.key === k && "text-foreground")}>{children}<ArrowUpDown className="h-3 w-3" /></button>
    </TableHead>
  );

  return (
    <>
      <PageHeader title="My Portfolio" description="Every holding across stocks, ETFs and mutual funds." actions={
        <>
          <Button asChild variant="outline" size="sm"><Link href="/orders?tab=import"><Upload /> Import</Link></Button>
          <Button variant="outline" size="sm" onClick={() => downloadFile("/reports/holdings?format=xlsx", "investos-holdings.xlsx")}><Download /> Export</Button>
        </>
      } />
      <DemoBanner show={s?.is_demo} />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <StatTile label="Current value" loading={summary.isLoading} value={formatINR(s?.current_value)} delta={s?.day_pnl} deltaPct={s?.day_pnl_pct} />
        <StatTile label="Total P&L" loading={summary.isLoading} value={formatINR(s?.total_pnl, { sign: true })} sub="Unrealised + realised + dividends" accent={s ? (s.total_pnl >= 0 ? "gain" : "loss") : undefined} />
        <StatTile label="Dividends (FY)" loading={dividends.isLoading} value={formatINR(dividends.data?.this_fy)} sub={`Lifetime ${formatINR(dividends.data?.total, { compact: true })}`} />
        <StatTile label="Est. tax if sold today" loading={tax.isLoading} value={formatINR(tax.data?.unrealised_if_sold_today?.estimated_total_tax as number)} sub="LTCG/STCG estimate" hint="Based on FIFO lots and current Indian equity tax rates; excludes surcharge and cess." />
      </div>

      <Card className="mt-4">
        <CardHeader className="gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div><CardTitle>Holdings</CardTitle><CardDescription>{rows.length} of {holdings.data?.count ?? 0} positions</CardDescription></div>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <Input placeholder="Filter by symbol or name" value={q} onChange={(e) => setQ(e.target.value)} className="sm:w-56" />
            <Tabs value={filter} onValueChange={setFilter}>
              <TabsList>
                <TabsTrigger value="all">All</TabsTrigger>
                {classes.map((c) => <TabsTrigger key={c} value={c}>{assetLabel(c)}</TabsTrigger>)}
              </TabsList>
            </Tabs>
          </div>
        </CardHeader>
        <CardContent>
          {holdings.isLoading ? <SkeletonRows rows={8} /> : holdings.isError ? <ErrorState error={holdings.error} onRetry={() => holdings.refetch()} /> : rows.length === 0 ? <EmptyState title="No holdings match" description="Try another filter, import a statement, or connect your broker." /> : (
            <>
              {/* Card list on phones */}
              <div className="grid gap-2 md:hidden">{rows.map((h) => <HoldingCard key={h.id} h={h} />)}</div>
              {/* Table from tablet up */}
              <div className="hidden md:block">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <Th k="symbol">Instrument</Th>
                      <Th k="quantity" className="text-right hidden lg:table-cell">Qty</Th>
                      <TableHead className="text-right hidden lg:table-cell">Avg price</TableHead>
                      <TableHead className="text-right hidden lg:table-cell">LTP</TableHead>
                      <Th k="invested" className="text-right hidden xl:table-cell">Invested</Th>
                      <Th k="current_value" className="text-right">Value</Th>
                      <Th k="pnl" className="text-right">P&L</Th>
                      <Th k="day_change_pct" className="text-right">Today</Th>
                      <Th k="weight_pct" className="text-right hidden lg:table-cell">Weight</Th>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {rows.map((h) => (
                      <TableRow key={h.id}>
                        <TableCell>
                          <Link href={`/stocks/${h.symbol}`} className="block min-w-0 max-w-[260px] hover:underline">
                            <span className="font-medium">{h.symbol}</span>
                            <span className="ml-2 text-xs text-muted-foreground truncate hidden xl:inline">{h.name}</span>
                            <Badge variant="muted" className="ml-2 align-middle">{assetLabel(h.asset_class)}</Badge>
                          </Link>
                        </TableCell>
                        <TableCell className="text-right hidden lg:table-cell">{formatNumber(h.quantity, 3)}</TableCell>
                        <TableCell className="text-right hidden lg:table-cell">{formatINR(h.average_price, { decimals: true })}</TableCell>
                        <TableCell className="text-right hidden lg:table-cell">{formatINR(h.current_price, { decimals: true })}</TableCell>
                        <TableCell className="text-right hidden xl:table-cell">{formatINR(h.invested)}</TableCell>
                        <TableCell className="text-right font-medium">{formatINR(h.current_value)}</TableCell>
                        <TableCell className="text-right"><Pnl value={h.pnl} pct={h.pnl_pct} showIcon={false} /></TableCell>
                        <TableCell className="text-right"><Pnl pct={h.day_change_pct} /></TableCell>
                        <TableCell className="text-right hidden lg:table-cell">
                          <div className="flex items-center justify-end gap-2">
                            <span className="h-1.5 w-16 rounded-full bg-muted overflow-hidden"><span className="block h-full bg-primary" style={{ width: `${Math.min(100, h.weight_pct * 2)}%` }} /></span>
                            {formatPct(h.weight_pct, { sign: false, digits: 1 })}
                          </div>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Allocation by sector</CardTitle></CardHeader>
          <CardContent>{alloc.isLoading ? <Skeleton className="h-48" /> : alloc.data ? <AllocationDonut rows={alloc.data.by_sector} labelMap={(k) => k} height={180} className="sm:grid-cols-1" /> : null}</CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Market cap mix</CardTitle><CardDescription>Direct equity only</CardDescription></CardHeader>
          <CardContent>{alloc.isLoading ? <Skeleton className="h-48" /> : alloc.data ? <AllocationDonut rows={alloc.data.by_market_cap} labelMap={(k) => (k === "Unclassified" ? "Funds / other" : `${k[0]!.toUpperCase()}${k.slice(1)} cap`)} height={180} className="sm:grid-cols-1" /> : null}</CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Direct + fund exposure</CardTitle><CardDescription>Stocks held both directly and through funds</CardDescription></CardHeader>
          <CardContent>
            {overlap.isLoading ? <Skeleton className="h-48" /> : overlap.data?.double_exposure.length ? (
              <ul className="divide-y divide-border text-xs">
                {overlap.data.double_exposure.slice(0, 8).map((d) => (
                  <li key={d.symbol} className="flex items-center justify-between py-2">
                    <span className="font-medium">{d.symbol}</span>
                    <span className="tabular text-muted-foreground">{formatINR(d.direct_value, { compact: true })} + {formatINR(d.via_funds_value, { compact: true })}</span>
                    <span className="tabular font-medium">{formatINR(d.total, { compact: true })}</span>
                  </li>
                ))}
              </ul>
            ) : <EmptyState title="No double exposure" className="py-6" />}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
