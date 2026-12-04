"use client";

import { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/states";
import { PageHeader } from "@/components/finance/widgets";
import { keys, useInvalidate, useProposals, useRebalanceModels } from "@/lib/queries";
import { api, ApiError } from "@/lib/api";
import type { RebalanceProposal } from "@/lib/types";
import { assetLabel, cn, formatINR, formatNumber } from "@/lib/utils";

const CLASSES = ["equity", "mutual_fund", "etf", "debt", "gold", "cash"];

export default function RebalancePage() {
  const models = useRebalanceModels();
  const proposals = useProposals();
  const invalidate = useInvalidate();
  const [target, setTarget] = useState<Record<string, number>>({});
  const [model, setModel] = useState<string | null>(null);
  const [drift, setDrift] = useState("2");
  const [extra, setExtra] = useState("0");
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState<RebalanceProposal | null>(null);

  useEffect(() => {
    if (models.data && !Object.keys(target).length) setTarget(Object.fromEntries(CLASSES.map((c) => [c, Math.round(models.data!.current[c] ?? 0)])));
  }, [models.data, target]);
  useEffect(() => {
    if (proposals.data?.items.length && !selected) setSelected(proposals.data.items[0]!);
  }, [proposals.data, selected]);

  const sum = Object.values(target).reduce((a, b) => a + b, 0);
  const create = async () => {
    setLoading(true);
    try {
      const p = await api<RebalanceProposal>("/rebalance/proposals", { body: { name: model ? `${model[0]!.toUpperCase()}${model.slice(1)} model` : "Custom target", target, drift_threshold: Number(drift) || 2, extra_cash: Number(extra) || 0 } });
      setSelected(p);
      invalidate(keys.proposals);
      toast.success(`Proposal created with ${p.trades.length} trades`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    } finally {
      setLoading(false);
    }
  };
  const del = async (id: string) => {
    await api(`/rebalance/proposals/${id}`, { method: "DELETE" });
    if (selected?.id === id) setSelected(null);
    invalidate(keys.proposals);
  };

  return (
    <>
      <PageHeader title="Portfolio Rebalancing" description="Set a target mix and get a concrete trade list with estimated charges and tax." />
      <div className="grid gap-4 xl:grid-cols-[380px_1fr]">
        <Card>
          <CardHeader><CardTitle>Target allocation</CardTitle><CardDescription>Pick a model or set your own. Current mix shown in grey.</CardDescription></CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap gap-1.5">
              {Object.entries(models.data?.models ?? {}).map(([k, v]) => <Button key={k} size="sm" variant={model === k ? "default" : "outline"} onClick={() => { setModel(k); setTarget({ ...Object.fromEntries(CLASSES.map((c) => [c, 0])), ...v }); }} className="capitalize">{k}</Button>)}
            </div>
            {models.isLoading ? <Skeleton className="h-48" /> : (
              <div className="space-y-3">
                {CLASSES.map((c) => (
                  <div key={c} className="space-y-1">
                    <Label className="flex justify-between"><span>{assetLabel(c)}</span><span className="tabular"><span className="text-muted-foreground">now {formatNumber(models.data?.current[c] ?? 0, 1)}%</span> → <b>{target[c] ?? 0}%</b></span></Label>
                    <input type="range" min={0} max={100} value={target[c] ?? 0} onChange={(e) => { setModel(null); setTarget((t) => ({ ...t, [c]: Number(e.target.value) })); }} className="w-full accent-[var(--primary)]" aria-label={`${assetLabel(c)} target`} />
                  </div>
                ))}
                <p className={cn("text-xs tabular", Math.abs(sum - 100) > 0.5 ? "text-warning" : "text-muted-foreground")}>Total {sum}% {Math.abs(sum - 100) > 0.5 && "(will be normalised to 100%)"}</p>
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1"><Label>Ignore drift below %</Label><Input inputMode="decimal" value={drift} onChange={(e) => setDrift(e.target.value)} /></div>
              <div className="space-y-1"><Label>Fresh cash to deploy ₹</Label><Input inputMode="numeric" value={extra} onChange={(e) => setExtra(e.target.value)} /></div>
            </div>
            <Button className="w-full" onClick={create} loading={loading}>Generate proposal</Button>
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader className="flex-row items-start justify-between gap-2">
              <div><CardTitle>{selected?.name ?? "Proposal"}</CardTitle><CardDescription>{selected ? selected.rationale : "Generate a proposal to see trades."}</CardDescription></div>
              {selected && <div className="flex shrink-0 gap-3 text-xs text-right"><div><p className="text-muted-foreground">Charges</p><p className="tabular font-medium">{formatINR(selected.estimated_charges)}</p></div><div><p className="text-muted-foreground">Est. tax</p><p className="tabular font-medium">{formatINR(selected.estimated_tax)}</p></div></div>}
            </CardHeader>
            <CardContent>
              {proposals.isLoading ? <Skeleton className="h-48" /> : !selected ? <EmptyState title="No proposal yet" description="Proposals are suggestions only. Execute trades yourself from the Orders page with full confirmation." /> : selected.trades.length === 0 ? <EmptyState title="Already on target" description="No asset class drifts beyond your threshold." /> : (
                <>
                  <div className="grid gap-2 md:hidden">
                    {selected.trades.map((t, i) => (
                      <div key={i} className="rounded-lg border border-border p-3 text-xs">
                        <div className="flex items-center justify-between"><span><Badge variant={t.action === "SELL" ? "loss" : "gain"} className="mr-2">{t.action}</Badge><b>{t.symbol || t.name}</b></span><span className="tabular font-medium">{formatINR(t.value)}</span></div>
                        <p className="mt-1 text-muted-foreground">{t.quantity ? `${formatNumber(t.quantity, 3)} @ ${formatINR(t.price, { decimals: true })} · ` : ""}{t.reason}</p>
                      </div>
                    ))}
                  </div>
                  <div className="hidden md:block">
                    <Table>
                      <TableHeader><TableRow><TableHead>Action</TableHead><TableHead>Instrument</TableHead><TableHead className="text-right">Qty</TableHead><TableHead className="text-right">Price</TableHead><TableHead className="text-right">Value</TableHead><TableHead className="text-right hidden lg:table-cell">Charges</TableHead><TableHead className="text-right hidden lg:table-cell">Tax</TableHead><TableHead className="hidden xl:table-cell">Reason</TableHead></TableRow></TableHeader>
                      <TableBody>
                        {selected.trades.map((t, i) => (
                          <TableRow key={i}>
                            <TableCell><Badge variant={t.action === "SELL" ? "loss" : "gain"}>{t.action}</Badge></TableCell>
                            <TableCell><span className="font-medium">{t.symbol || "—"}</span><span className="ml-2 text-xs text-muted-foreground">{t.name}</span></TableCell>
                            <TableCell className="text-right">{t.quantity != null ? formatNumber(t.quantity, 3) : "—"}</TableCell>
                            <TableCell className="text-right">{t.price != null ? formatINR(t.price, { decimals: true }) : "—"}</TableCell>
                            <TableCell className="text-right font-medium">{formatINR(t.value)}</TableCell>
                            <TableCell className="text-right hidden lg:table-cell">{formatINR(t.charges, { decimals: true })}</TableCell>
                            <TableCell className="text-right hidden lg:table-cell">{formatINR(t.estimated_tax)}</TableCell>
                            <TableCell className="hidden xl:table-cell text-xs text-muted-foreground whitespace-normal max-w-xs">{t.reason}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                  <p className="mt-3 text-[11px] text-muted-foreground">Proposals never execute automatically. Place each trade from the Orders page (paper or live) after reviewing the preview.</p>
                </>
              )}
            </CardContent>
          </Card>
          {proposals.data && proposals.data.items.length > 0 && (
            <Card>
              <CardHeader><CardTitle>Saved proposals</CardTitle></CardHeader>
              <CardContent>
                <ul className="divide-y divide-border">
                  {proposals.data.items.map((p) => (
                    <li key={p.id} className="flex items-center gap-2 py-2 text-sm">
                      <button type="button" onClick={() => setSelected(p)} className={cn("min-w-0 flex-1 text-left hover:underline", selected?.id === p.id && "font-semibold")}>{p.name} <span className="text-xs text-muted-foreground">· {p.trades.length} trades · {new Date(p.created_at).toLocaleDateString("en-IN")}</span></button>
                      <Button variant="ghost" size="icon-sm" aria-label="Delete proposal" onClick={() => del(p.id)}><Trash2 /></Button>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
