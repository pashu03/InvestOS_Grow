"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Bell, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { SourceBadge } from "@/components/ui/misc";
import { PageHeader, Pnl } from "@/components/finance/widgets";
import { keys, useAlerts, useInvalidate, useWatchlists } from "@/lib/queries";
import { api, ApiError } from "@/lib/api";
import { useTicker } from "@/lib/use-ticker";
import { formatINR } from "@/lib/utils";
import type { Instrument } from "@/lib/types";

function InstrumentPicker({ value, onChange }: { value: Instrument | null; onChange: (i: Instrument | null) => void }) {
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Instrument[]>([]);
  useEffect(() => {
    if (q.length < 1) return setResults([]);
    const t = setTimeout(() => api<{ items: Instrument[] }>(`/market/search?q=${encodeURIComponent(q)}`).then((r) => setResults(r.items)).catch(() => setResults([])), 150);
    return () => clearTimeout(t);
  }, [q]);
  if (value) return <div className="flex items-center justify-between rounded-md border border-border px-3 py-2 text-sm"><span><b>{value.symbol}</b> <span className="text-muted-foreground">{value.name}</span></span><Button variant="ghost" size="sm" onClick={() => onChange(null)}>Change</Button></div>;
  return (
    <div className="space-y-1">
      <Input placeholder="Search symbol or name" value={q} onChange={(e) => setQ(e.target.value)} autoFocus />
      {results.length > 0 && <ul className="max-h-48 overflow-y-auto rounded-md border border-border">{results.map((r) => <li key={r.id}><button type="button" onClick={() => onChange(r)} className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm hover:bg-accent"><b className="w-28 shrink-0 font-mono text-xs">{r.symbol}</b><span className="truncate">{r.name}</span></button></li>)}</ul>}
    </div>
  );
}

function WatchlistInner() {
  const params = useSearchParams();
  const wls = useWatchlists();
  const alerts = useAlerts();
  const invalidate = useInvalidate();
  const [addOpen, setAddOpen] = useState(false);
  const [alertOpen, setAlertOpen] = useState(!!params.get("alert"));
  const [picked, setPicked] = useState<Instrument | null>(null);
  const [target, setTarget] = useState("");
  const [cond, setCond] = useState<"above" | "below">("above");
  const [threshold, setThreshold] = useState("");
  const [active, setActive] = useState<string | null>(null);
  const list = useMemo(() => wls.data?.watchlists.find((w) => w.id === active) ?? wls.data?.watchlists[0], [wls.data, active]);
  const { ticks } = useTicker((list?.items ?? []).map((i) => i.symbol));

  useEffect(() => {
    const sym = params.get("alert");
    if (sym && !picked) api<{ items: Instrument[] }>(`/market/search?q=${sym}`).then((r) => setPicked(r.items.find((i) => i.symbol === sym.toUpperCase()) ?? null)).catch(() => undefined);
  }, [params, picked]);

  const addItem = async () => {
    if (!picked || !list) return;
    try {
      await api(`/watchlist/${list.id}/items`, { body: { instrument_id: picked.id, target_price: Number(target) || undefined } });
      toast.success(`${picked.symbol} added`);
      setAddOpen(false);
      setPicked(null);
      setTarget("");
      invalidate(keys.watchlists);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    }
  };
  const addAlert = async () => {
    if (!picked || !Number(threshold)) return;
    try {
      await api("/watchlist/alerts", { body: { instrument_id: picked.id, condition: cond, threshold: Number(threshold) } });
      toast.success("Alert created");
      setAlertOpen(false);
      setPicked(null);
      setThreshold("");
      invalidate(keys.alerts);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    }
  };
  const remove = async (itemId: string) => {
    if (!list) return;
    await api(`/watchlist/${list.id}/items/${itemId}`, { method: "DELETE" });
    invalidate(keys.watchlists);
  };
  const removeAlert = async (id: string) => {
    await api(`/watchlist/alerts/${id}`, { method: "DELETE" });
    invalidate(keys.alerts);
  };

  return (
    <>
      <PageHeader title="Watchlist" description="Track ideas with live prices and price alerts." actions={<><Button variant="outline" size="sm" onClick={() => { setPicked(null); setAlertOpen(true); }}><Bell /> New alert</Button><Button size="sm" onClick={() => { setPicked(null); setAddOpen(true); }}><Plus /> Add</Button></>} />
      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader className="flex-row items-center justify-between gap-2">
            <div><CardTitle>{list?.name ?? "Watchlist"}</CardTitle><CardDescription>{list?.items.length ?? 0} instruments</CardDescription></div>
            {wls.data && wls.data.watchlists.length > 1 && (
              <Select value={list?.id} onValueChange={setActive}><SelectTrigger className="w-44"><SelectValue /></SelectTrigger><SelectContent>{wls.data.watchlists.map((w) => <SelectItem key={w.id} value={w.id}>{w.name}</SelectItem>)}</SelectContent></Select>
            )}
          </CardHeader>
          <CardContent>
            {wls.isLoading ? <SkeletonRows /> : wls.isError ? <ErrorState error={wls.error} onRetry={() => wls.refetch()} /> : !list?.items.length ? <EmptyState title="Watchlist is empty" description="Add stocks or funds to follow their prices here." action={<Button size="sm" onClick={() => setAddOpen(true)}><Plus /> Add instrument</Button>} /> : (
              <Table>
                <TableHeader><TableRow><TableHead>Instrument</TableHead><TableHead className="text-right">LTP</TableHead><TableHead className="text-right">Day</TableHead><TableHead className="text-right hidden md:table-cell">52W range</TableHead><TableHead className="text-right hidden sm:table-cell">Target</TableHead><TableHead className="w-10" /></TableRow></TableHeader>
                <TableBody>
                  {list.items.map((it) => {
                    const t = ticks[it.symbol];
                    const ltp = t?.ltp ?? it.last_price;
                    const pct = t?.change_pct ?? it.day_change_pct;
                    const toTarget = it.target_price && ltp ? ((it.target_price - ltp) / ltp) * 100 : null;
                    return (
                      <TableRow key={it.id}>
                        <TableCell><Link href={`/stocks/${it.symbol}`} className="hover:underline"><span className="font-medium">{it.symbol}</span><span className="ml-2 hidden text-xs text-muted-foreground lg:inline">{it.name}</span></Link><div className="mt-0.5"><SourceBadge source={t?.source ?? it.source} isLive={t?.is_live} /></div></TableCell>
                        <TableCell className="text-right font-medium">{formatINR(ltp, { decimals: true })}</TableCell>
                        <TableCell className="text-right"><Pnl pct={pct} /></TableCell>
                        <TableCell className="text-right hidden md:table-cell text-xs text-muted-foreground">{it.week_52_low && it.week_52_high ? <>{formatINR(it.week_52_low, { decimals: true })} – {formatINR(it.week_52_high, { decimals: true })}</> : "—"}</TableCell>
                        <TableCell className="text-right hidden sm:table-cell">{it.target_price ? <span className="text-xs">{formatINR(it.target_price, { decimals: true })} <Badge variant={toTarget != null && toTarget <= 0 ? "gain" : "muted"} className="ml-1">{toTarget != null ? `${toTarget >= 0 ? "+" : ""}${toTarget.toFixed(1)}%` : ""}</Badge></span> : <span className="text-xs text-muted-foreground">—</span>}</TableCell>
                        <TableCell><Button variant="ghost" size="icon-sm" aria-label="Remove" onClick={() => remove(it.id)}><Trash2 /></Button></TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Price alerts</CardTitle><CardDescription>Evaluated every 30 minutes during market hours</CardDescription></CardHeader>
          <CardContent>
            {alerts.isLoading ? <SkeletonRows rows={3} /> : !alerts.data?.items.length ? <EmptyState title="No alerts" className="py-6" /> : (
              <ul className="divide-y divide-border">
                {alerts.data.items.map((a) => (
                  <li key={a.id} className="flex items-center gap-2 py-2 text-xs">
                    <div className="min-w-0 flex-1"><p className="font-medium">{a.symbol} <span className="text-muted-foreground">{a.condition}</span> {formatINR(a.threshold, { decimals: true })}</p><p className="text-muted-foreground">Now {formatINR(a.last_price, { decimals: true })}{a.note ? ` · ${a.note}` : ""}</p></div>
                    <Badge variant={a.status === "triggered" ? "gain" : a.status === "active" ? "info" : "muted"} className="capitalize">{a.status}</Badge>
                    <Button variant="ghost" size="icon-sm" aria-label="Delete alert" onClick={() => removeAlert(a.id)}><Trash2 /></Button>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>Add to watchlist</DialogTitle><DialogDescription>Search for a stock, ETF or fund.</DialogDescription></DialogHeader>
          <div className="space-y-3"><InstrumentPicker value={picked} onChange={setPicked} /><div className="space-y-1"><Label>Target price (optional)</Label><Input inputMode="decimal" value={target} onChange={(e) => setTarget(e.target.value)} /></div></div>
          <DialogFooter><Button variant="outline" onClick={() => setAddOpen(false)}>Cancel</Button><Button onClick={addItem} disabled={!picked}>Add</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={alertOpen} onOpenChange={setAlertOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>New price alert</DialogTitle><DialogDescription>You will get a notification when the condition is met.</DialogDescription></DialogHeader>
          <div className="space-y-3">
            <InstrumentPicker value={picked} onChange={setPicked} />
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1"><Label>Condition</Label><Select value={cond} onValueChange={(v) => setCond(v as "above" | "below")}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent><SelectItem value="above">Price above</SelectItem><SelectItem value="below">Price below</SelectItem></SelectContent></Select></div>
              <div className="space-y-1"><Label>Price (₹)</Label><Input inputMode="decimal" value={threshold} onChange={(e) => setThreshold(e.target.value)} /></div>
            </div>
          </div>
          <DialogFooter><Button variant="outline" onClick={() => setAlertOpen(false)}>Cancel</Button><Button onClick={addAlert} disabled={!picked || !Number(threshold)}>Create alert</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

export default function WatchlistPage() {
  return (
    <Suspense>
      <WatchlistInner />
    </Suspense>
  );
}
