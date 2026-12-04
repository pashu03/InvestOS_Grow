"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { FileSpreadsheet, FileText, Plus, RotateCcw, Upload, X } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { PageHeader, StatTile } from "@/components/finance/widgets";
import { OrderDialog } from "@/components/finance/order-dialog";
import { keys, useInvalidate, useOrderMode, useOrders, useTransactions } from "@/lib/queries";
import { api, ApiError } from "@/lib/api";
import type { Instrument } from "@/lib/types";
import { assetLabel, formatDate, formatINR, formatNumber } from "@/lib/utils";

const STATUS_VARIANT: Record<string, "gain" | "loss" | "info" | "muted" | "warning"> = { EXECUTED: "gain", COMPLETED: "gain", OPEN: "info", NEW: "info", TRIGGER_PENDING: "warning", CANCELLED: "muted", REJECTED: "loss", FAILED: "loss" };

function NewOrderButton() {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Instrument[]>([]);
  const [picked, setPicked] = useState<Instrument | null>(null);
  useEffect(() => {
    if (!q) return setResults([]);
    const t = setTimeout(() => api<{ items: Instrument[] }>(`/market/search?q=${encodeURIComponent(q)}`).then((r) => setResults(r.items.filter((i) => i.instrument_type !== "MF"))).catch(() => undefined), 150);
    return () => clearTimeout(t);
  }, [q]);
  return (
    <>
      <Button size="sm" onClick={() => setOpen(true)}><Plus /> New order</Button>
      {open && !picked && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 p-0 sm:items-center sm:p-4" onClick={() => setOpen(false)}>
          <div className="w-full max-w-md rounded-t-2xl bg-card p-5 sm:rounded-xl" onClick={(e) => e.stopPropagation()}>
            <div className="mb-3 flex items-center justify-between"><p className="font-semibold">Choose an instrument</p><Button variant="ghost" size="icon-sm" onClick={() => setOpen(false)} aria-label="Close"><X /></Button></div>
            <Input autoFocus placeholder="Search stocks and ETFs" value={q} onChange={(e) => setQ(e.target.value)} />
            <ul className="mt-2 max-h-64 overflow-y-auto divide-y divide-border">{results.map((r) => <li key={r.id}><button type="button" className="flex w-full items-center gap-2 py-2 text-left text-sm hover:bg-accent px-2 rounded" onClick={() => setPicked(r)}><b className="w-28 shrink-0 font-mono text-xs">{r.symbol}</b><span className="truncate">{r.name}</span></button></li>)}</ul>
          </div>
        </div>
      )}
      {picked && <OrderDialog open onOpenChange={(o) => { if (!o) { setPicked(null); setOpen(false); } }} instrument={picked} side="BUY" />}
    </>
  );
}

function ImportPanel() {
  const invalidate = useInvalidate();
  const csvRef = useRef<HTMLInputElement>(null);
  const casRef = useRef<HTMLInputElement>(null);
  const [instType, setInstType] = useState("EQ");
  const [password, setPassword] = useState("");
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState<"csv" | "cas" | null>(null);
  const upload = async (kind: "csv" | "cas", file: File, dry: boolean) => {
    setLoading(kind);
    const fd = new FormData();
    fd.append("file", file);
    fd.append("dry_run", String(dry));
    if (kind === "csv") fd.append("instrument_type", instType);
    if (kind === "cas" && password) fd.append("password", password);
    try {
      const r = await api<Record<string, unknown>>(`/transactions/import/${kind}`, { body: fd });
      setResult({ ...r, _kind: kind, _file: file });
      if (!dry) {
        toast.success(`Imported ${r.imported} transactions (${r.skipped_duplicates} duplicates skipped)`);
        invalidate(["transactions"], keys.holdings, keys.summary, keys.mf);
      }
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Import failed");
    } finally {
      setLoading(null);
    }
  };
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2"><FileSpreadsheet className="h-4 w-4" /> CSV / Excel statement</CardTitle><CardDescription>Groww order history exports, broker contract notes, or our template. Columns are detected automatically.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          <div className="space-y-1"><Label>These are</Label><Select value={instType} onValueChange={setInstType}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent><SelectItem value="EQ">Stocks / ETFs</SelectItem><SelectItem value="MF">Mutual fund units</SelectItem></SelectContent></Select></div>
          <input ref={csvRef} type="file" accept=".csv,.xlsx,.xls" className="hidden" onChange={(e) => e.target.files?.[0] && upload("csv", e.target.files[0], true)} />
          <Button variant="outline" className="w-full" onClick={() => csvRef.current?.click()} loading={loading === "csv"}><Upload /> Choose file & preview</Button>
          <p className="text-[11px] text-muted-foreground"><a href="/templates/transactions-template.csv" download className="underline">Download the CSV template</a>. Columns: Symbol, ISIN (optional), Type (BUY/SELL/SIP/DIVIDEND), Quantity, Price, Date, Fees. Duplicates are skipped automatically.</p>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2"><FileText className="h-4 w-4" /> CAS PDF (CAMS / KFintech)</CardTitle><CardDescription>Detailed consolidated account statement for all your mutual fund folios. Password is used once to open the file and never stored.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          <div className="space-y-1"><Label>PDF password (usually PAN)</Label><Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="off" /></div>
          <input ref={casRef} type="file" accept=".pdf" className="hidden" onChange={(e) => e.target.files?.[0] && upload("cas", e.target.files[0], true)} />
          <Button variant="outline" className="w-full" onClick={() => casRef.current?.click()} loading={loading === "cas"}><Upload /> Choose PDF & preview</Button>
        </CardContent>
      </Card>
      {result && (
        <Card className="lg:col-span-2">
          <CardHeader className="flex-row items-start justify-between gap-2">
            <div><CardTitle>Preview</CardTitle><CardDescription>{String(result.parsed)} rows parsed{Array.isArray(result.errors) && result.errors.length ? ` · ${result.errors.length} row errors` : ""}{result.imported ? ` · ${String(result.imported)} imported` : ""}</CardDescription></div>
            {!result.imported && Number(result.parsed) > 0 && <Button onClick={() => upload(result._kind as "csv" | "cas", result._file as File, false)} loading={!!loading}>Import {String(result.parsed)} rows</Button>}
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader><TableRow>{Object.keys((result.preview as Record<string, unknown>[])[0] ?? {}).map((k) => <TableHead key={k} className="capitalize">{k}</TableHead>)}</TableRow></TableHeader>
              <TableBody>{(result.preview as Record<string, unknown>[]).map((r, i) => <TableRow key={i}>{Object.values(r).map((v, j) => <TableCell key={j} className="text-xs">{String(v)}</TableCell>)}</TableRow>)}</TableBody>
            </Table>
            {Array.isArray(result.errors) && result.errors.length > 0 && <ul className="mt-3 space-y-1 text-xs text-destructive">{(result.errors as { row: number; error: string }[]).slice(0, 5).map((e, i) => <li key={i}>Row {e.row}: {e.error}</li>)}</ul>}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function OrdersInner() {
  const params = useSearchParams();
  const router = useRouter();
  const tab = params.get("tab") ?? "orders";
  const [page, setPage] = useState(1);
  const [txnType, setTxnType] = useState("");
  const orders = useOrders({ page_size: 50 });
  const txns = useTransactions({ page, page_size: 25, txn_type: txnType || undefined });
  const mode = useOrderMode();
  const invalidate = useInvalidate();
  const cancel = async (id: string) => {
    try {
      await api(`/orders/${id}/cancel`, { method: "POST" });
      invalidate(["orders"]);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    }
  };
  const resetPaper = async () => {
    await api("/orders/paper/reset", { method: "POST" });
    invalidate(keys.orderMode, keys.summary);
    toast.success("Paper cash reset to ₹2,00,000");
  };
  const executed = orders.data?.items.filter((o) => o.status === "EXECUTED") ?? [];

  return (
    <>
      <PageHeader title="Orders & Transactions" description="Paper and live orders, your full ledger, and statement imports." actions={<><Button variant="outline" size="sm" onClick={resetPaper}><RotateCcw /> Reset paper cash</Button><NewOrderButton /></>} />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <StatTile label="Trading mode" loading={mode.isLoading} value={mode.data?.effective_mode.replace("_", " ")} sub={mode.data?.live_allowed ? "Live trading permitted" : "Live trading disabled on server"} className="capitalize" />
        <StatTile label="Paper cash" loading={mode.isLoading} value={formatINR(mode.data?.paper_cash)} sub="Simulated balance" />
        <StatTile label="Orders" loading={orders.isLoading} value={orders.data?.total ?? 0} sub={`${executed.length} executed`} />
        <StatTile label="Ledger entries" loading={txns.isLoading} value={txns.data?.total ?? 0} sub="Buys, sells, SIPs, dividends" />
      </div>
      <Tabs value={tab} onValueChange={(v) => router.replace(`/orders?tab=${v}`)} className="mt-4">
        <TabsList><TabsTrigger value="orders">Orders</TabsTrigger><TabsTrigger value="transactions">Transactions</TabsTrigger><TabsTrigger value="import">Import</TabsTrigger></TabsList>
        <TabsContent value="orders">
          <Card>
            <CardHeader><CardTitle>Order book</CardTitle><CardDescription>Resting paper orders fill when the price condition is met.</CardDescription></CardHeader>
            <CardContent>
              {orders.isLoading ? <SkeletonRows /> : orders.isError ? <ErrorState error={orders.error} onRetry={() => orders.refetch()} /> : !orders.data?.items.length ? <EmptyState title="No orders yet" description="Place a paper order to try the flow without real money." action={<NewOrderButton />} /> : (
                <Table>
                  <TableHeader><TableRow><TableHead>Placed</TableHead><TableHead>Instrument</TableHead><TableHead>Side</TableHead><TableHead className="text-right">Qty</TableHead><TableHead className="text-right hidden sm:table-cell">Price</TableHead><TableHead className="text-right">Fill</TableHead><TableHead>Status</TableHead><TableHead className="hidden lg:table-cell">Ref</TableHead><TableHead /></TableRow></TableHeader>
                  <TableBody>
                    {orders.data.items.map((o) => (
                      <TableRow key={o.id}>
                        <TableCell className="text-xs text-muted-foreground">{formatDate(o.placed_at ?? o.created_at)}<br />{formatDate(o.placed_at ?? o.created_at, "time")}</TableCell>
                        <TableCell><span className="font-medium">{o.symbol}</span> <Badge variant={o.mode === "live" ? "loss" : "muted"} className="ml-1 uppercase">{o.mode}</Badge></TableCell>
                        <TableCell><Badge variant={o.side === "BUY" ? "gain" : "loss"}>{o.side}</Badge> <span className="text-xs text-muted-foreground">{o.order_type}</span></TableCell>
                        <TableCell className="text-right">{o.filled_quantity}/{o.quantity}</TableCell>
                        <TableCell className="text-right hidden sm:table-cell">{o.price ? formatINR(o.price, { decimals: true }) : "MKT"}</TableCell>
                        <TableCell className="text-right">{o.average_fill_price ? formatINR(o.average_fill_price, { decimals: true }) : "—"}</TableCell>
                        <TableCell><Badge variant={STATUS_VARIANT[o.status] ?? "muted"}>{o.status.replace("_", " ")}</Badge></TableCell>
                        <TableCell className="hidden lg:table-cell font-mono text-xs text-muted-foreground">{o.reference_id}</TableCell>
                        <TableCell>{["OPEN", "NEW", "TRIGGER_PENDING", "ACKED"].includes(o.status) && <Button size="sm" variant="ghost" onClick={() => cancel(o.id)}>Cancel</Button>}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="transactions">
          <Card>
            <CardHeader className="sm:flex-row sm:items-center sm:justify-between">
              <div><CardTitle>Ledger</CardTitle><CardDescription>{txns.data?.total ?? 0} entries</CardDescription></div>
              <Select value={txnType || "all"} onValueChange={(v) => { setTxnType(v === "all" ? "" : v); setPage(1); }}><SelectTrigger className="sm:w-40"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="all">All types</SelectItem>{["buy", "sell", "sip", "dividend", "split", "bonus"].map((t) => <SelectItem key={t} value={t} className="capitalize">{t}</SelectItem>)}</SelectContent></Select>
            </CardHeader>
            <CardContent>
              {txns.isLoading ? <SkeletonRows rows={10} /> : !txns.data?.items.length ? <EmptyState title="No transactions" /> : (
                <>
                  <Table>
                    <TableHeader><TableRow><TableHead>Date</TableHead><TableHead>Instrument</TableHead><TableHead>Type</TableHead><TableHead className="text-right">Qty</TableHead><TableHead className="text-right hidden sm:table-cell">Price</TableHead><TableHead className="text-right">Amount</TableHead><TableHead className="text-right hidden md:table-cell">Fees</TableHead><TableHead className="hidden lg:table-cell">Source</TableHead></TableRow></TableHeader>
                    <TableBody>
                      {txns.data.items.map((t) => (
                        <TableRow key={t.id}>
                          <TableCell className="text-xs">{formatDate(t.date)}</TableCell>
                          <TableCell><span className="font-medium">{t.symbol}</span><span className="ml-2 hidden text-xs text-muted-foreground xl:inline">{t.name}</span> <Badge variant="muted" className="ml-1 hidden sm:inline-flex">{assetLabel(t.asset_class)}</Badge></TableCell>
                          <TableCell><Badge variant={t.type === "sell" ? "loss" : t.type === "dividend" ? "gain" : "info"} className="uppercase">{t.type}</Badge></TableCell>
                          <TableCell className="text-right">{formatNumber(t.quantity, 3)}</TableCell>
                          <TableCell className="text-right hidden sm:table-cell">{formatINR(t.price, { decimals: true })}</TableCell>
                          <TableCell className="text-right font-medium">{formatINR(t.amount)}</TableCell>
                          <TableCell className="text-right hidden md:table-cell text-muted-foreground">{formatINR(t.fees, { decimals: true })}</TableCell>
                          <TableCell className="hidden lg:table-cell text-xs text-muted-foreground">{t.source}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                  <div className="mt-3 flex items-center justify-between text-xs text-muted-foreground"><span>Page {txns.data.page} of {Math.max(1, Math.ceil(txns.data.total / txns.data.page_size))}</span><div className="flex gap-2"><Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button><Button size="sm" variant="outline" disabled={page * txns.data.page_size >= txns.data.total} onClick={() => setPage((p) => p + 1)}>Next</Button></div></div>
                </>
              )}
            </CardContent>
          </Card>
        </TabsContent>
        <TabsContent value="import"><ImportPanel /></TabsContent>
      </Tabs>
    </>
  );
}

export default function OrdersPage() {
  return (
    <Suspense>
      <OrdersInner />
    </Suspense>
  );
}
