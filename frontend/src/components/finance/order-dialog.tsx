"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { api, ApiError } from "@/lib/api";
import { keys, useInvalidate, useOrderMode } from "@/lib/queries";
import type { OrderPreview } from "@/lib/types";
import { cn, formatINR } from "@/lib/utils";

interface Props {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  instrument: { id: string; symbol: string; name: string };
  side: "BUY" | "SELL";
  defaultQty?: number;
}

/**
 * Two-step order flow: preview (server computes charges + risk checks and signs a token)
 * -> explicit confirm -> place. Live mode additionally requires a typed confirmation.
 */
export function OrderDialog({ open, onOpenChange, instrument, side: initialSide, defaultQty = 1 }: Props) {
  const [side, setSide] = useState(initialSide);
  const [qty, setQty] = useState(String(defaultQty));
  const [type, setType] = useState("MARKET");
  const [price, setPrice] = useState("");
  const [trigger, setTrigger] = useState("");
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [loading, setLoading] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [typed, setTyped] = useState("");
  const mode = useOrderMode();
  const invalidate = useInvalidate();

  useEffect(() => {
    setPreview(null);
    setConfirm(false);
  }, [qty, type, price, trigger, side]);

  const body = () => ({ instrument_id: instrument.id, side, quantity: Number(qty), order_type: type, price: ["LIMIT", "SL"].includes(type) ? Number(price) || undefined : undefined, trigger_price: ["SL", "SL_M"].includes(type) ? Number(trigger) || undefined : undefined });

  const doPreview = async () => {
    setLoading(true);
    try {
      setPreview(await api<OrderPreview>("/orders/preview", { body: body() }));
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Preview failed");
    } finally {
      setLoading(false);
    }
  };

  const place = async () => {
    if (!preview) return;
    setLoading(true);
    try {
      const o = await api<{ status: string; reference_id: string; average_fill_price: number | null }>("/orders", { body: { ...body(), preview_token: preview.preview_token, confirm: true, idempotency_key: preview.preview_token } });
      toast.success(`${preview.mode === "live" ? "Live" : "Paper"} order ${o.reference_id}: ${o.status}${o.average_fill_price ? ` @ ${formatINR(o.average_fill_price, { decimals: true })}` : ""}`);
      invalidate(["orders"], keys.holdings, keys.summary, keys.orderMode);
      onOpenChange(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Order failed");
    } finally {
      setLoading(false);
    }
  };

  const isLive = preview?.mode === "live";
  const canPlace = preview?.can_place && confirm && (!isLive || typed === "CONFIRM");

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">{side === "BUY" ? "Buy" : "Sell"} {instrument.symbol} <Badge variant={mode.data?.effective_mode === "live" ? "loss" : "info"} className="uppercase">{mode.data?.effective_mode?.replace("_", " ") ?? "…"}</Badge></DialogTitle>
          <DialogDescription>{instrument.name}</DialogDescription>
        </DialogHeader>
        {mode.data?.effective_mode === "read_only" ? (
          <p className="rounded-md border border-warning/40 bg-[color-mix(in_oklab,var(--warning)_10%,transparent)] p-3 text-sm">Trading is in read-only mode. Enable paper trading in Settings to simulate orders.</p>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3">
              <div className="col-span-2 inline-flex rounded-lg bg-muted p-0.5">
                {(["BUY", "SELL"] as const).map((s) => <button key={s} type="button" onClick={() => setSide(s)} className={cn("flex-1 rounded-md py-2 text-sm font-semibold", side === s ? (s === "BUY" ? "bg-gain text-white" : "bg-loss text-white") : "text-muted-foreground")}>{s}</button>)}
              </div>
              <div className="space-y-1"><Label>Quantity</Label><Input inputMode="numeric" value={qty} onChange={(e) => setQty(e.target.value.replace(/\D/g, ""))} /></div>
              <div className="space-y-1"><Label>Order type</Label>
                <Select value={type} onValueChange={setType}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent><SelectItem value="MARKET">Market</SelectItem><SelectItem value="LIMIT">Limit</SelectItem><SelectItem value="SL">Stop-loss limit</SelectItem><SelectItem value="SL_M">Stop-loss market</SelectItem></SelectContent></Select>
              </div>
              {["LIMIT", "SL"].includes(type) && <div className="space-y-1"><Label>Limit price</Label><Input inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} /></div>}
              {["SL", "SL_M"].includes(type) && <div className="space-y-1"><Label>Trigger price</Label><Input inputMode="decimal" value={trigger} onChange={(e) => setTrigger(e.target.value)} /></div>}
            </div>

            {preview ? (
              <div className="space-y-3 rounded-lg border border-border bg-muted/40 p-3 text-sm">
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div><p className="text-muted-foreground">Reference price</p><p className="tabular font-medium">{formatINR(preview.reference_price, { decimals: true })} <span className="text-muted-foreground">({preview.ltp_source})</span></p></div>
                  <div><p className="text-muted-foreground">Order value</p><p className="tabular font-medium">{formatINR(preview.estimated_value)}</p></div>
                  <div><p className="text-muted-foreground">Est. charges</p><p className="tabular font-medium">{formatINR(preview.charges.total, { decimals: true })}</p></div>
                  <div><p className="text-muted-foreground">Net {side === "BUY" ? "debit" : "credit"}</p><p className="tabular font-semibold">{formatINR(preview.charges.net_amount)}</p></div>
                  <div className="col-span-2"><p className="text-muted-foreground">Available cash</p><p className="tabular font-medium">{formatINR(preview.available_cash)}</p></div>
                </div>
                <ul className="space-y-1">
                  {preview.checks.map((c) => (
                    <li key={c.name} className="flex items-start gap-2 text-xs">
                      {c.ok ? <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gain" /> : c.blocking ? <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-loss" /> : <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning" />}
                      <span className={c.ok ? "text-muted-foreground" : ""}>{c.detail}</span>
                    </li>
                  ))}
                </ul>
                <p className={cn("rounded-md px-2 py-1.5 text-xs font-medium", isLive ? "bg-loss-soft text-loss" : "bg-accent text-accent-foreground")}>{preview.warning}</p>
                <label className="flex items-center gap-2 text-xs"><Switch checked={confirm} onCheckedChange={setConfirm} /> I have reviewed this order and want to place it.</label>
                {isLive && <div className="space-y-1"><Label>Type CONFIRM to place a real-money order</Label><Input value={typed} onChange={(e) => setTyped(e.target.value.toUpperCase())} placeholder="CONFIRM" /></div>}
              </div>
            ) : null}

            <DialogFooter>
              <Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button>
              {!preview ? <Button onClick={doPreview} loading={loading} disabled={!Number(qty)}>Preview order</Button> : <Button variant={side === "BUY" ? "gain" : "loss"} onClick={place} loading={loading} disabled={!canPlace}>{isLive ? "Place live order" : "Place paper order"}</Button>}
            </DialogFooter>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
