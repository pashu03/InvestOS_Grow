"use client";

import { useState } from "react";
import { Bell, CheckCheck, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { PageHeader } from "@/components/finance/widgets";
import { useInvalidate, useNotifPrefs, useNotifications } from "@/lib/queries";
import { api } from "@/lib/api";
import { cn, timeAgo } from "@/lib/utils";

const PREFS: { key: string; label: string; desc: string }[] = [
  { key: "daily_summary", label: "Daily summary", desc: "Portfolio value, movers and XIRR every evening" },
  { key: "weekly_summary", label: "Weekly summary", desc: "Week in review vs NIFTY 50" },
  { key: "sip_reminders", label: "SIP reminders", desc: "Three days before each debit" },
  { key: "dividend_alerts", label: "Dividend notifications", desc: "When dividends are credited" },
  { key: "concentration_alerts", label: "Concentration warnings", desc: "Single position > 20% or sector > 35%" },
  { key: "broker_expiry", label: "Broker connection expiry", desc: "Before tokens lapse" },
  { key: "goal_updates", label: "Goal progress", desc: "Monthly progress on active goals" },
];

export default function NotificationsPage() {
  const [filter, setFilter] = useState("all");
  const list = useNotifications({ page_size: 50, unread_only: filter === "unread", category: !["all", "unread"].includes(filter) ? filter : undefined });
  const prefs = useNotifPrefs();
  const invalidate = useInvalidate();
  const refresh = () => invalidate(["notifications"]);
  const markAll = async () => { await api("/notifications/read-all", { method: "POST" }); refresh(); };
  const read = async (id: string) => { await api(`/notifications/${id}/read`, { method: "POST" }); refresh(); };
  const del = async (id: string) => { await api(`/notifications/${id}`, { method: "DELETE" }); refresh(); };
  const setPref = async (k: string, v: boolean | number) => {
    try {
      await api("/notifications/preferences", { method: "PUT", body: { [k]: v } });
      invalidate(["notifications", "prefs"]);
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const runRules = async () => {
    const r = await api<{ created: unknown[] }>("/notifications/run-rules", { method: "POST" });
    toast.success(`Checked rules: ${r.created.length} new notification${r.created.length === 1 ? "" : "s"}`);
    refresh();
  };
  return (
    <>
      <PageHeader title="Notifications" description="Alerts, summaries and reminders generated for you." actions={<><Button variant="outline" size="sm" onClick={runRules}>Check rules now</Button><Button size="sm" variant="outline" onClick={markAll} disabled={!list.data?.unread}><CheckCheck /> Mark all read</Button></>} />
      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <Card>
          <CardHeader className="gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div><CardTitle>Inbox</CardTitle><CardDescription>{list.data?.unread ?? 0} unread · {list.data?.total ?? 0} total</CardDescription></div>
            <Tabs value={filter} onValueChange={setFilter}><TabsList><TabsTrigger value="all">All</TabsTrigger><TabsTrigger value="unread">Unread</TabsTrigger><TabsTrigger value="pnl">P&L</TabsTrigger><TabsTrigger value="sip">SIP</TabsTrigger><TabsTrigger value="alert">Alerts</TabsTrigger><TabsTrigger value="broker">Broker</TabsTrigger></TabsList></Tabs>
          </CardHeader>
          <CardContent>
            {list.isLoading ? <SkeletonRows rows={6} /> : list.isError ? <ErrorState error={list.error} onRetry={() => list.refetch()} /> : !list.data?.items.length ? <EmptyState icon={Bell} title="You're all caught up" description="New alerts will appear here and in the bell icon." /> : (
              <ul className="divide-y divide-border">
                {list.data.items.map((n) => (
                  <li key={n.id} className={cn("flex gap-3 py-3", !n.read && "bg-accent/30 -mx-4 px-4 sm:-mx-5 sm:px-5")}>
                    <span className={cn("mt-1.5 h-2 w-2 shrink-0 rounded-full", n.severity === "critical" || n.severity === "warning" ? "bg-warning" : n.severity === "success" ? "bg-gain" : "bg-primary", n.read && "opacity-30")} />
                    <button type="button" onClick={() => !n.read && read(n.id)} className="min-w-0 flex-1 text-left">
                      <div className="flex flex-wrap items-center gap-2"><p className={cn("text-sm", !n.read && "font-semibold")}>{n.title}</p><Badge variant="muted" className="capitalize">{n.category}</Badge></div>
                      <p className="mt-0.5 text-xs text-muted-foreground">{n.body}</p>
                      <p className="mt-1 text-[11px] text-muted-foreground">{timeAgo(n.created_at)}</p>
                    </button>
                    <Button variant="ghost" size="icon-sm" aria-label="Delete" onClick={() => del(n.id)}><Trash2 /></Button>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Preferences</CardTitle><CardDescription>Automation rules evaluated by the background worker</CardDescription></CardHeader>
          <CardContent className="space-y-4">
            {prefs.isLoading ? <SkeletonRows rows={6} /> : (
              <>
                <div className="space-y-1"><Label>Alert me on a day move above (%)</Label><Input inputMode="decimal" defaultValue={String(prefs.data?.day_move_pct ?? 2)} onBlur={(e) => setPref("day_move_pct", Number(e.target.value) || 2)} /></div>
                {PREFS.map((p) => (
                  <label key={p.key} className="flex items-start justify-between gap-3">
                    <span><span className="block text-sm font-medium">{p.label}</span><span className="block text-xs text-muted-foreground">{p.desc}</span></span>
                    <Switch checked={Boolean(prefs.data?.[p.key] ?? true)} onCheckedChange={(v) => setPref(p.key, v)} />
                  </label>
                ))}
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
