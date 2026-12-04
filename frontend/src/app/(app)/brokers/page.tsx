"use client";

import { useState } from "react";
import { CheckCircle2, Link2, RefreshCw, ShieldCheck, Unplug, XCircle } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/finance/widgets";
import { keys, useBrokers, useConnections, useInvalidate } from "@/lib/queries";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/stores/auth";
import type { BrokerConnection } from "@/lib/types";
import { formatDate, timeAgo } from "@/lib/utils";

const CAP_LABELS: Record<string, string> = { holdings: "Holdings", positions: "Positions", orders: "Orders", margins: "Margins", live_quotes: "Live quotes", historical: "History", mutual_funds: "Mutual funds", websocket_feed: "Streaming", place_orders: "Order placement" };

function ConnectDialog({ broker, open, onOpenChange }: { broker: { key: string; name: string; auth_methods: string[] }; open: boolean; onOpenChange: (o: boolean) => void }) {
  const invalidate = useInvalidate();
  const { bootstrap } = useAuth();
  const [method, setMethod] = useState(broker.auth_methods[0] ?? "totp");
  const [apiKey, setApiKey] = useState("");
  const [secret, setSecret] = useState("");
  const [totp, setTotp] = useState("");
  const [loading, setLoading] = useState(false);
  const submit = async () => {
    setLoading(true);
    try {
      await api("/brokers/connections", { body: { broker: broker.key, auth_method: method, api_key: apiKey, api_secret: secret || undefined, totp_secret: totp || undefined } });
      toast.success(`${broker.name} connected`);
      invalidate(keys.connections);
      await bootstrap();
      onOpenChange(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Connection failed");
    } finally {
      setLoading(false);
    }
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader><DialogTitle>Connect {broker.name}</DialogTitle><DialogDescription>Create API credentials at groww.in/trade-api/api-keys. We never ask for your Groww password; keys are encrypted at rest and can be revoked here any time.</DialogDescription></DialogHeader>
        <Tabs value={method} onValueChange={setMethod}><TabsList className="w-full">{broker.auth_methods.includes("totp") && <TabsTrigger value="totp" className="flex-1">TOTP (recommended)</TabsTrigger>}{broker.auth_methods.includes("api_secret") && <TabsTrigger value="api_secret" className="flex-1">API key + secret</TabsTrigger>}</TabsList></Tabs>
        <div className="space-y-3">
          <div className="space-y-1"><Label>API key</Label><Input value={apiKey} onChange={(e) => setApiKey(e.target.value)} autoComplete="off" spellCheck={false} /></div>
          {method === "totp" ? <div className="space-y-1"><Label>TOTP secret</Label><Input value={totp} onChange={(e) => setTotp(e.target.value)} autoComplete="off" spellCheck={false} /><p className="text-[11px] text-muted-foreground">Found under the dropdown next to “Generate API key”. TOTP tokens do not need daily re-approval.</p></div> : <div className="space-y-1"><Label>API secret</Label><Input type="password" value={secret} onChange={(e) => setSecret(e.target.value)} autoComplete="off" /><p className="text-[11px] text-muted-foreground">Groww requires you to approve this key on their website every trading day.</p></div>}
        </div>
        <DialogFooter><Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button><Button onClick={submit} loading={loading} disabled={!apiKey || (method === "totp" ? !totp : !secret)}>Verify & connect</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function ConnectionCard({ c }: { c: BrokerConnection }) {
  const invalidate = useInvalidate();
  const { bootstrap } = useAuth();
  const [busy, setBusy] = useState("");
  const act = async (what: "sync" | "reconnect" | "disconnect") => {
    setBusy(what);
    try {
      if (what === "disconnect") {
        if (!confirm("Disconnect and delete the stored credentials? Synced holdings are kept unless you purge them.")) return;
        await api(`/brokers/connections/${c.id}?purge_data=false`, { method: "DELETE" });
        toast.success("Disconnected; credentials destroyed");
      } else {
        const r = await api<{ stats?: Record<string, number> }>(`/brokers/connections/${c.id}/${what}`, { method: "POST" });
        toast.success(what === "sync" ? `Synced: ${r.stats?.holdings ?? 0} holdings, ${r.stats?.trades_imported ?? 0} new trades` : "Token refreshed");
      }
      invalidate(keys.connections, keys.summary, keys.holdings);
      await bootstrap();
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    } finally {
      setBusy("");
    }
  };
  const ok = c.status === "connected";
  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between gap-2">
        <div><CardTitle className="flex items-center gap-2 capitalize">{c.label || c.broker} {ok ? <CheckCircle2 className="h-4 w-4 text-gain" /> : <XCircle className="h-4 w-4 text-loss" />}</CardTitle><CardDescription>Key {c.api_key_masked} · {c.auth_method === "totp" ? "TOTP" : "API secret"} · connected {formatDate(c.created_at)}</CardDescription></div>
        <Badge variant={ok ? "gain" : c.status === "expired" ? "warning" : "loss"} className="capitalize">{c.status}</Badge>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
          <div><p className="text-muted-foreground">Last sync</p><p className="font-medium">{c.last_sync_at ? timeAgo(c.last_sync_at) : "Never"}</p></div>
          <div><p className="text-muted-foreground">Sync status</p><p className="font-medium capitalize">{c.last_sync_status ?? "—"}</p></div>
          <div><p className="text-muted-foreground">Token expires</p><p className="font-medium">{c.token_expires_at ? timeAgo(c.token_expires_at).replace("ago", "") : "—"}</p></div>
          <div><p className="text-muted-foreground">Holdings synced</p><p className="font-medium tabular">{String(c.sync_stats.holdings ?? "—")}</p></div>
        </div>
        {c.last_error && <p className="rounded-md bg-loss-soft px-3 py-2 text-xs text-loss">{c.last_error}</p>}
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => act("sync")} loading={busy === "sync"} disabled={!ok}><RefreshCw /> Sync now</Button>
          <Button size="sm" variant="outline" onClick={() => act("reconnect")} loading={busy === "reconnect"}><Link2 /> Reconnect</Button>
          <Button size="sm" variant="ghost" className="text-loss" onClick={() => act("disconnect")} loading={busy === "disconnect"}><Unplug /> Disconnect</Button>
        </div>
      </CardContent>
    </Card>
  );
}

export default function BrokersPage() {
  const brokers = useBrokers();
  const conns = useConnections();
  const [connecting, setConnecting] = useState<{ key: string; name: string; auth_methods: string[] } | null>(null);
  const connectedKeys = new Set(conns.data?.items.map((c) => c.broker));
  return (
    <>
      <PageHeader title="Broker Integrations" description="Connect brokers through their official APIs. Credentials are encrypted and never leave the server." />
      {brokers.data && !brokers.data.connected_mode_enabled && (
        <div className="mb-4 rounded-lg border border-warning/40 bg-[color-mix(in_oklab,var(--warning)_10%,transparent)] px-3 py-2 text-xs"><strong>Server is in demo mode.</strong> You can connect and verify credentials, but synchronisation needs <code className="font-mono">APP_MODE=connected</code> in the server environment.</div>
      )}
      {conns.isLoading ? <Skeleton className="h-40" /> : conns.data?.items.length ? <div className="grid gap-4 lg:grid-cols-2">{conns.data.items.map((c) => <ConnectionCard key={c.id} c={c} />)}</div> : null}
      <h3 className="mb-3 mt-6 text-sm font-semibold">Available brokers</h3>
      <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-4">
        {brokers.isLoading ? Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-48" />) : brokers.data?.brokers.map((b) => (
          <Card key={b.key} className={b.available ? "" : "opacity-70"}>
            <CardHeader><CardTitle className="flex items-center justify-between">{b.name}{connectedKeys.has(b.key) ? <Badge variant="gain">Connected</Badge> : b.available ? <Badge variant="info">Available</Badge> : <Badge variant="muted">Planned</Badge>}</CardTitle><CardDescription>{String(b.capabilities.notes ?? "")}</CardDescription></CardHeader>
            <CardContent className="space-y-3">
              <ul className="grid grid-cols-2 gap-1 text-[11px]">
                {Object.entries(CAP_LABELS).map(([k, label]) => <li key={k} className="flex items-center gap-1.5">{b.capabilities[k] ? <CheckCircle2 className="h-3 w-3 text-gain" /> : <XCircle className="h-3 w-3 text-muted-foreground/50" />}<span className={b.capabilities[k] ? "" : "text-muted-foreground"}>{label}</span></li>)}
              </ul>
              <Button size="sm" className="w-full" disabled={!b.available} onClick={() => setConnecting(b)}>{connectedKeys.has(b.key) ? "Update credentials" : "Connect"}</Button>
            </CardContent>
          </Card>
        ))}
      </div>
      <Card className="mt-6">
        <CardHeader><CardTitle className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-gain" /> How your credentials are handled</CardTitle></CardHeader>
        <CardContent className="grid gap-2 text-xs text-muted-foreground sm:grid-cols-2">
          <p>• API keys and TOTP secrets are encrypted with a server-side key (AES, Fernet) before they touch the database.</p>
          <p>• Access tokens are short-lived and refreshed by a background worker; expiry triggers a reminder.</p>
          <p>• Disconnecting destroys stored credentials immediately. Every connect, sync and disconnect is written to your audit log.</p>
          <p>• Live order placement is disabled by default and requires server-side authorisation plus explicit confirmation per order.</p>
        </CardContent>
      </Card>
      {connecting && <ConnectDialog key={connecting.key} broker={connecting} open onOpenChange={(o) => !o && setConnecting(null)} />}
    </>
  );
}
