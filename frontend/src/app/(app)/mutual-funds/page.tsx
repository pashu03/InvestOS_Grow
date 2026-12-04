"use client";

import { useState } from "react";
import Link from "next/link";
import { Pause, Play, Plus, Upload } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { PageHeader, Pnl, StatTile } from "@/components/finance/widgets";
import { HBarList } from "@/components/charts/small-charts";
import { keys, useInvalidate, useMutualFunds, useOverlap } from "@/lib/queries";
import { api, ApiError } from "@/lib/api";
import { formatDate, formatINR, formatNumber } from "@/lib/utils";

function NewSipDialog({ funds, onDone }: { funds: { instrument_id: string; name: string }[]; onDone: () => void }) {
  const [open, setOpen] = useState(false);
  const [instId, setInstId] = useState(funds[0]?.instrument_id ?? "");
  const [amount, setAmount] = useState("5000");
  const [day, setDay] = useState("5");
  const [loading, setLoading] = useState(false);
  const submit = async () => {
    setLoading(true);
    try {
      await api("/transactions/sips", { body: { instrument_id: instId, amount: Number(amount), day_of_month: Number(day) } });
      toast.success("SIP created");
      setOpen(false);
      onDone();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    } finally {
      setLoading(false);
    }
  };
  return (
    <>
      <Button size="sm" onClick={() => setOpen(true)}><Plus /> New SIP</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>Set up a SIP reminder</DialogTitle><DialogDescription>InvestOS tracks the schedule and reminds you; the debit happens at your fund house / broker.</DialogDescription></DialogHeader>
          <div className="grid gap-3">
            <div className="space-y-1"><Label>Scheme</Label>
              <Select value={instId} onValueChange={setInstId}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent>{funds.map((f) => <SelectItem key={f.instrument_id} value={f.instrument_id}>{f.name}</SelectItem>)}</SelectContent></Select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1"><Label>Amount (₹)</Label><Input inputMode="numeric" value={amount} onChange={(e) => setAmount(e.target.value)} /></div>
              <div className="space-y-1"><Label>Day of month</Label><Input inputMode="numeric" value={day} onChange={(e) => setDay(e.target.value)} /></div>
            </div>
          </div>
          <DialogFooter><Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button><Button onClick={submit} loading={loading} disabled={!instId || !Number(amount)}>Create</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

export default function MutualFundsPage() {
  const mf = useMutualFunds();
  const overlap = useOverlap();
  const invalidate = useInvalidate();
  const refresh = () => invalidate(keys.mf, keys.upcoming);
  const toggleSip = async (id: string, status: string) => {
    try {
      await api(`/transactions/sips/${id}?status=${status === "active" ? "paused" : "active"}`, { method: "PATCH" });
      refresh();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const funds = mf.data?.funds ?? [];
  const invested = funds.reduce((a, f) => a + f.invested, 0);
  const value = funds.reduce((a, f) => a + f.current_value, 0);

  return (
    <>
      <PageHeader title="Mutual Funds & SIPs" description="Scheme performance, SIP calendar and holdings overlap." actions={<><Button asChild variant="outline" size="sm"><Link href="/orders?tab=import"><Upload /> Import CAS</Link></Button>{funds.length > 0 && <NewSipDialog funds={funds} onDone={refresh} />}</>} />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <StatTile label="Fund value" loading={mf.isLoading} value={formatINR(value)} delta={value - invested} deltaPct={invested ? ((value - invested) / invested) * 100 : 0} />
        <StatTile label="Invested" loading={mf.isLoading} value={formatINR(invested)} sub={`${funds.length} schemes`} />
        <StatTile label="Monthly SIP" loading={mf.isLoading} value={formatINR(mf.data?.monthly_sip_total)} sub={`${mf.data?.sips.filter((s) => s.status === "active").length ?? 0} active`} />
        <StatTile label="Max fund overlap" loading={overlap.isLoading} value={overlap.data?.matrix.pairs[0] ? `${overlap.data.matrix.pairs[0].overlap_pct.toFixed(0)}%` : "—"} sub={overlap.data?.matrix.pairs[0] ? "Between two of your funds" : "Need 2+ equity funds"} hint="Sum of the smaller weights of common constituents between two funds." />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader><CardTitle>Your schemes</CardTitle><CardDescription>NAV refreshed daily from AMFI via mfapi.in when connected; demo NAVs are simulated.</CardDescription></CardHeader>
          <CardContent>
            {mf.isLoading ? <Skeleton className="h-64" /> : mf.isError ? <ErrorState error={mf.error} onRetry={() => mf.refetch()} /> : funds.length === 0 ? <EmptyState title="No mutual funds yet" description="Import a CAS statement to bring in your folios." action={<Button asChild size="sm"><Link href="/orders?tab=import">Import CAS</Link></Button>} /> : (
              <div className="grid gap-3 lg:grid-cols-2">
                {funds.map((f) => (
                  <Link key={f.id} href={`/stocks/${f.symbol}`} className="rounded-lg border border-border p-4 hover:bg-muted/40">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0"><p className="truncate text-sm font-semibold">{f.name}</p><p className="truncate text-xs text-muted-foreground">{f.amc} · {f.category}</p></div>
                      {f.risk_label && <Badge variant="outline" className="shrink-0">{f.risk_label}</Badge>}
                    </div>
                    <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
                      <div><p className="text-muted-foreground">Value</p><p className="tabular font-medium">{formatINR(f.current_value)}</p></div>
                      <div><p className="text-muted-foreground">Return</p><Pnl value={f.pnl} pct={f.pnl_pct} compact showIcon={false} /></div>
                      <div><p className="text-muted-foreground">NAV</p><p className="tabular font-medium">{formatINR(f.nav, { decimals: true })}<span className="ml-1 text-muted-foreground">{formatDate(f.nav_date, "short")}</span></p></div>
                      <div><p className="text-muted-foreground">Units</p><p className="tabular">{formatNumber(f.quantity, 3)}</p></div>
                      <div><p className="text-muted-foreground">Expense</p><p className="tabular">{f.expense_ratio ?? "—"}%</p></div>
                      <div><p className="text-muted-foreground">AUM</p><p className="tabular">{f.aum_crore ? `₹${formatNumber(f.aum_crore, 0)} Cr` : "—"}</p></div>
                    </div>
                    {f.top_holdings.length > 0 && <p className="mt-2 truncate text-[11px] text-muted-foreground">Top: {f.top_holdings.slice(0, 4).map((h) => `${h.name} ${h.weight_pct}%`).join(" · ")}</p>}
                  </Link>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>SIP calendar</CardTitle><CardDescription>Upcoming debits</CardDescription></CardHeader>
          <CardContent>
            {mf.isLoading ? <Skeleton className="h-48" /> : mf.data?.sips.length ? (
              <ul className="divide-y divide-border">
                {mf.data.sips.map((s) => (
                  <li key={s.id} className="flex items-center gap-2 py-2 text-xs">
                    <div className="min-w-0 flex-1"><p className="truncate font-medium">{s.name}</p><p className="text-muted-foreground">{formatDate(s.next_date)} · day {s.day_of_month}</p></div>
                    <span className="tabular font-medium">{formatINR(s.amount)}</span>
                    <Button variant="ghost" size="icon-sm" aria-label={s.status === "active" ? "Pause SIP" : "Resume SIP"} onClick={() => toggleSip(s.id, s.status)}>{s.status === "active" ? <Pause /> : <Play />}</Button>
                  </li>
                ))}
              </ul>
            ) : <EmptyState title="No SIPs" className="py-6" />}
          </CardContent>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Fund overlap</CardTitle><CardDescription>Pairs of your funds holding the same stocks</CardDescription></CardHeader>
          <CardContent>
            {overlap.isLoading ? <Skeleton className="h-40" /> : overlap.data?.matrix.pairs.length ? <HBarList rows={overlap.data.matrix.pairs.slice(0, 8).map((p) => ({ label: `${p.fund_a.split(" - ")[0]} ↔ ${p.fund_b.split(" - ")[0]}`, value: p.overlap_pct, color: p.overlap_pct > 40 ? "var(--loss)" : p.overlap_pct > 25 ? "var(--warning)" : "var(--series-3)" }))} max={100} format={(v) => `${v.toFixed(0)}%`} /> : <EmptyState title="No overlap to show" className="py-6" />}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Look-through exposure</CardTitle><CardDescription>Largest underlying positions across all funds</CardDescription></CardHeader>
          <CardContent>
            {overlap.isLoading ? <Skeleton className="h-40" /> : overlap.data?.look_through.length ? <HBarList rows={overlap.data.look_through.slice(0, 10).map((r) => ({ label: r.name, value: r.value, pct: r.pct_of_mf }))} /> : <EmptyState title="No constituent data" className="py-6" />}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
