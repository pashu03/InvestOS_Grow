"use client";

import { useState } from "react";
import Link from "next/link";
import { SlidersHorizontal } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { PageHeader, Pnl } from "@/components/finance/widgets";
import { useScreener } from "@/lib/queries";
import { formatINR, formatNumber } from "@/lib/utils";

export default function StocksPage() {
  const [filters, setFilters] = useState<Record<string, string>>({ sort: "market_cap" });
  const [open, setOpen] = useState(false);
  const screener = useScreener(filters);
  const set = (k: string, v: string) => setFilters((f) => ({ ...f, [k]: v === "any" ? "" : v }));
  const rows = (screener.data?.items ?? []) as Array<Record<string, number | string | null>>;

  const Filters = (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 2xl:grid-cols-7">
      <div className="space-y-1"><Label>Sector</Label>
        <Select value={filters.sector || "any"} onValueChange={(v) => set("sector", v)}>
          <SelectTrigger><SelectValue placeholder="Any" /></SelectTrigger>
          <SelectContent><SelectItem value="any">Any sector</SelectItem>{screener.data?.sectors.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent>
        </Select>
      </div>
      <div className="space-y-1"><Label>Market cap</Label>
        <Select value={filters.market_cap || "any"} onValueChange={(v) => set("market_cap", v)}>
          <SelectTrigger><SelectValue placeholder="Any" /></SelectTrigger>
          <SelectContent><SelectItem value="any">Any</SelectItem><SelectItem value="large">Large cap</SelectItem><SelectItem value="mid">Mid cap</SelectItem><SelectItem value="small">Small cap</SelectItem></SelectContent>
        </Select>
      </div>
      <div className="space-y-1"><Label>Max P/E</Label><Input inputMode="decimal" placeholder="e.g. 30" value={filters.max_pe ?? ""} onChange={(e) => set("max_pe", e.target.value)} /></div>
      <div className="space-y-1"><Label>Min ROE %</Label><Input inputMode="decimal" placeholder="e.g. 15" value={filters.min_roe ?? ""} onChange={(e) => set("min_roe", e.target.value)} /></div>
      <div className="space-y-1"><Label>Max D/E</Label><Input inputMode="decimal" placeholder="e.g. 1" value={filters.max_de ?? ""} onChange={(e) => set("max_de", e.target.value)} /></div>
      <div className="space-y-1"><Label>Min div. yield %</Label><Input inputMode="decimal" placeholder="e.g. 1" value={filters.min_div_yield ?? ""} onChange={(e) => set("min_div_yield", e.target.value)} /></div>
      <div className="space-y-1"><Label>Sort by</Label>
        <Select value={filters.sort} onValueChange={(v) => set("sort", v)}>
          <SelectTrigger><SelectValue /></SelectTrigger>
          <SelectContent><SelectItem value="market_cap">Market cap</SelectItem><SelectItem value="pe">P/E</SelectItem><SelectItem value="roe">ROE</SelectItem><SelectItem value="day_change">Day change</SelectItem><SelectItem value="div_yield">Dividend yield</SelectItem></SelectContent>
        </Select>
      </div>
    </div>
  );

  return (
    <>
      <PageHeader title="Stocks" description="Screen the universe by valuation, quality and leverage." actions={<Button variant="outline" size="sm" className="lg:hidden" onClick={() => setOpen((o) => !o)}><SlidersHorizontal /> Filters</Button>} />
      <Card>
        <CardHeader className={open ? "" : "hidden lg:flex"}>{Filters}</CardHeader>
        <CardContent className={open ? "" : "pt-4 lg:pt-0"}>
          <div className="mb-2 flex items-center justify-between">
            <CardDescription>{rows.length} results {screener.data?.is_demo && <Badge variant="warning" className="ml-1">Demo fundamentals</Badge>}</CardDescription>
          </div>
          {screener.isLoading ? <SkeletonRows rows={8} /> : screener.isError ? <ErrorState error={screener.error} onRetry={() => screener.refetch()} /> : rows.length === 0 ? <EmptyState title="No stocks match these filters" /> : (
            <>
              <div className="grid gap-2 md:hidden">
                {rows.map((r) => (
                  <Link key={String(r.id)} href={`/stocks/${r.symbol}`} className="rounded-lg border border-border p-3">
                    <div className="flex items-start justify-between gap-2"><div className="min-w-0"><p className="font-semibold">{String(r.symbol)}</p><p className="truncate text-xs text-muted-foreground">{String(r.name)}</p></div><Pnl pct={r.day_change_pct as number} className="text-xs" /></div>
                    <div className="mt-2 grid grid-cols-4 gap-1 text-[11px] text-muted-foreground"><span>LTP <b className="text-foreground tabular">{formatINR(r.last_price as number, { decimals: true })}</b></span><span>P/E <b className="text-foreground tabular">{formatNumber(r.pe as number, 1)}</b></span><span>ROE <b className="text-foreground tabular">{formatNumber(r.roe as number, 1)}%</b></span><span>D/E <b className="text-foreground tabular">{formatNumber(r.debt_to_equity as number, 2)}</b></span></div>
                  </Link>
                ))}
              </div>
              <div className="hidden md:block">
                <Table>
                  <TableHeader><TableRow><TableHead>Company</TableHead><TableHead className="hidden lg:table-cell">Sector</TableHead><TableHead className="text-right">LTP</TableHead><TableHead className="text-right">Day</TableHead><TableHead className="text-right">Mkt cap (Cr)</TableHead><TableHead className="text-right">P/E</TableHead><TableHead className="text-right hidden xl:table-cell">P/B</TableHead><TableHead className="text-right">ROE %</TableHead><TableHead className="text-right hidden xl:table-cell">D/E</TableHead><TableHead className="text-right hidden xl:table-cell">Div %</TableHead><TableHead className="text-right hidden 2xl:table-cell">Beta</TableHead></TableRow></TableHeader>
                  <TableBody>
                    {rows.map((r) => (
                      <TableRow key={String(r.id)}>
                        <TableCell><Link href={`/stocks/${r.symbol}`} className="hover:underline"><span className="font-medium">{String(r.symbol)}</span><span className="ml-2 text-xs text-muted-foreground hidden xl:inline">{String(r.name)}</span></Link></TableCell>
                        <TableCell className="hidden lg:table-cell text-xs text-muted-foreground">{String(r.sector ?? "")}</TableCell>
                        <TableCell className="text-right">{formatINR(r.last_price as number, { decimals: true })}</TableCell>
                        <TableCell className="text-right"><Pnl pct={r.day_change_pct as number} /></TableCell>
                        <TableCell className="text-right">{formatNumber(r.market_cap_crore as number, 0)}</TableCell>
                        <TableCell className="text-right">{formatNumber(r.pe as number, 1)}</TableCell>
                        <TableCell className="text-right hidden xl:table-cell">{formatNumber(r.pb as number, 1)}</TableCell>
                        <TableCell className="text-right">{formatNumber(r.roe as number, 1)}</TableCell>
                        <TableCell className="text-right hidden xl:table-cell">{formatNumber(r.debt_to_equity as number, 2)}</TableCell>
                        <TableCell className="text-right hidden xl:table-cell">{formatNumber(r.dividend_yield as number, 1)}</TableCell>
                        <TableCell className="text-right hidden 2xl:table-cell">{formatNumber(r.beta as number, 2)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </>
  );
}
