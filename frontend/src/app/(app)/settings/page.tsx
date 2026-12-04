"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertTriangle, KeyRound, Laptop, LogOut, ShieldCheck } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { SkeletonRows } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/finance/widgets";
import { keys, useAIStatus, useAudit, useInvalidate, useSessions } from "@/lib/queries";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/stores/auth";
import type { User } from "@/lib/types";
import { cn, formatDate, timeAgo } from "@/lib/utils";

function Row({ title, desc, children }: { title: string; desc?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0"><p className="text-sm font-medium">{title}</p>{desc && <p className="text-xs text-muted-foreground">{desc}</p>}</div>
      <div className="flex shrink-0 items-center gap-2">{children}</div>
    </div>
  );
}

function ProfileTab() {
  const { user, setUser } = useAuth();
  const [name, setName] = useState(user?.full_name ?? "");
  const [cur, setCur] = useState("");
  const [nw, setNw] = useState("");
  const save = async () => {
    try {
      const u = await api<User>("/users/me", { method: "PATCH", body: { full_name: name } });
      setUser(u);
      toast.success("Profile saved");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    }
  };
  const changePw = async () => {
    try {
      await api("/auth/change-password", { body: { current_password: cur, new_password: nw } });
      toast.success("Password changed");
      setCur("");
      setNw("");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    }
  };
  const resend = async () => {
    await api("/auth/resend-verification", { method: "POST" });
    toast.success("Verification email sent (printed in the API console in development)");
  };
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader><CardTitle>Profile</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <div className="space-y-1"><Label>Full name</Label><Input value={name} onChange={(e) => setName(e.target.value)} /></div>
          <div className="space-y-1"><Label>Email</Label><div className="flex items-center gap-2"><Input value={user?.email ?? ""} disabled />{user?.is_verified ? <Badge variant="gain">Verified</Badge> : <Button size="sm" variant="outline" onClick={resend}>Verify</Button>}</div></div>
          <Button onClick={save}>Save</Button>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Change password</CardTitle><CardDescription>10+ characters, three character classes.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          <div className="space-y-1"><Label>Current password</Label><Input type="password" value={cur} onChange={(e) => setCur(e.target.value)} autoComplete="current-password" /></div>
          <div className="space-y-1"><Label>New password</Label><Input type="password" value={nw} onChange={(e) => setNw(e.target.value)} autoComplete="new-password" /></div>
          <Button onClick={changePw} disabled={!cur || nw.length < 10}>Update password</Button>
        </CardContent>
      </Card>
    </div>
  );
}

function ModesTab() {
  const { user, setUser, config } = useAuth();
  const [target, setTarget] = useState(String((user?.preferences as { target_equity_pct?: number })?.target_equity_pct ?? 65));
  const setMode = async (body: Record<string, string>) => {
    try {
      setUser(await api<User>("/users/me/mode", { method: "PATCH", body }));
      toast.success("Mode updated");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    }
  };
  const saveTarget = async () => {
    setUser(await api<User>("/users/me", { method: "PATCH", body: { preferences: { target_equity_pct: Number(target) } } }));
    toast.success("Target saved");
  };
  const locked = !!config?.mode_locked_by_env;
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {locked && (
        <div className="lg:col-span-2 rounded-lg border border-border bg-muted/40 px-3 py-2 text-xs">
          <strong>Server master switch:</strong> <code className="font-mono">INVESTOS_MODE={config?.investos_mode}</code> in <code className="font-mono">backend/.env</code> controls data and trading for everyone. Change that one line (demo / connected / live) and restart to switch. You can still choose read-only below to opt out of trading.
        </div>
      )}
      <Card>
        <CardHeader><CardTitle>Data mode</CardTitle><CardDescription>Demo data is never mixed with real data; every number carries its source.</CardDescription></CardHeader>
        <CardContent className="divide-y divide-border">
          <Row title="Demo mode" desc="Simulated portfolio, deterministic prices"><Switch checked={user?.data_mode === "demo"} onCheckedChange={(v) => setMode({ data_mode: v ? "demo" : "connected" })} disabled={locked || config?.app_mode !== "connected"} /></Row>
          {!locked && config?.app_mode !== "connected" && <p className="pt-3 text-xs text-muted-foreground">The server runs with <code className="font-mono">APP_MODE=demo</code>; set <code className="font-mono">INVESTOS_MODE=connected</code> to enable real synchronisation.</p>}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Trading mode</CardTitle><CardDescription>Server limits: paper {config?.paper_trading_enabled ? "allowed" : "disabled"}, live {config?.live_trading_enabled ? "allowed" : "disabled"}.</CardDescription></CardHeader>
        <CardContent>
          <div className="grid gap-2">
            {([["read_only", "Read-only", "Monitoring and analysis only. No orders."], ["paper", "Paper trading", "Simulated fills against live/demo prices. No real money."], ["live", "Live trading", "Real orders via your broker. Requires server authorisation and per-order confirmation."]] as const).map(([k, label, desc]) => (
              <button key={k} type="button" onClick={() => setMode({ trading_mode: k })} disabled={(k === "live" && !config?.live_trading_enabled) || (locked && k === "paper" && config?.investos_mode === "live")} className={cn("rounded-lg border p-3 text-left transition-colors disabled:cursor-not-allowed disabled:opacity-50", user?.trading_mode === k ? "border-primary bg-accent/50" : "border-border hover:bg-muted/40")}>
                <p className="flex items-center gap-2 text-sm font-medium">{label}{k === "live" && <AlertTriangle className="h-3.5 w-3.5 text-loss" />}{user?.effective_trading_mode === k && <Badge variant="info">Active</Badge>}</p>
                <p className="text-xs text-muted-foreground">{desc}</p>
              </button>
            ))}
          </div>
        </CardContent>
      </Card>
      <Card className="lg:col-span-2">
        <CardHeader><CardTitle>Portfolio targets</CardTitle><CardDescription>Used by the asset-allocation factor of your health score.</CardDescription></CardHeader>
        <CardContent className="flex flex-wrap items-end gap-3"><div className="space-y-1"><Label>Target growth-asset share %</Label><Input inputMode="numeric" value={target} onChange={(e) => setTarget(e.target.value)} className="w-32" /></div><Button onClick={saveTarget}>Save</Button></CardContent>
      </Card>
    </div>
  );
}

function AITab() {
  const { user, setUser } = useAuth();
  const status = useAIStatus();
  const invalidate = useInvalidate();
  const update = async (body: Record<string, unknown>) => {
    try {
      setUser(await api<User>("/users/me/ai", { method: "PATCH", body }));
      invalidate(keys.aiStatus);
      toast.success("AI preferences saved");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    }
  };
  return (
    <Card>
      <CardHeader><CardTitle>AI assistant</CardTitle><CardDescription>Choose where your questions are answered. Portfolio context is only sent to an external provider after you consent.</CardDescription></CardHeader>
      <CardContent className="divide-y divide-border">
        <Row title="Allow sending portfolio data to an external AI provider" desc="Holdings, returns and risk metrics are included as structured context. No credentials are ever sent."><Switch checked={!!user?.ai_consent} onCheckedChange={(v) => update({ ai_consent: v })} /></Row>
        <Row title="Preferred provider" desc={`Configured on this server: ${status.data?.configured_providers.join(", ") ?? "…"}`}>
          <Select value={user?.ai_provider ?? status.data?.preferred ?? "local"} onValueChange={(v) => update({ ai_provider: v })}>
            <SelectTrigger className="w-44"><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="claude">Claude (Anthropic)</SelectItem>
              <SelectItem value="openai">OpenAI</SelectItem>
              <SelectItem value="gemini">Gemini (Google)</SelectItem>
              <SelectItem value="local">Local engine only</SelectItem>
            </SelectContent>
          </Select>
        </Row>
        <p className="pt-3 text-xs text-muted-foreground">Currently answering with: <b className="text-foreground">{status.data?.active_provider}</b>. Providers without an API key on the server fall back to the deterministic local engine.</p>
      </CardContent>
    </Card>
  );
}

function SecurityTab() {
  const { user, setUser, logout } = useAuth();
  const router = useRouter();
  const sessions = useSessions();
  const audit = useAudit();
  const invalidate = useInvalidate();
  const [setup, setSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [code, setCode] = useState("");
  const start2fa = async () => setSetup(await api("/auth/2fa/setup", { method: "POST" }));
  const enable = async () => {
    try {
      await api("/auth/2fa/enable", { body: { code } });
      setUser({ ...user!, totp_enabled: true });
      setSetup(null);
      setCode("");
      toast.success("Two-factor authentication enabled");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Invalid code");
    }
  };
  const disable = async () => {
    try {
      await api("/auth/2fa/disable", { body: { code } });
      setUser({ ...user!, totp_enabled: false });
      setCode("");
      toast.success("Two-factor authentication disabled");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Invalid code");
    }
  };
  const revoke = async (id: string) => { await api(`/auth/sessions/${id}`, { method: "DELETE" }); invalidate(keys.sessions); };
  const deleteAccount = async () => {
    if (!confirm("Delete your account and all data? This cannot be undone.")) return;
    await api("/users/me", { method: "DELETE" });
    await logout();
    router.replace("/login");
  };
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2"><KeyRound className="h-4 w-4" /> Two-factor authentication</CardTitle><CardDescription>Time-based one-time codes from any authenticator app.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          <div className="flex items-center gap-2 text-sm">{user?.totp_enabled ? <Badge variant="gain"><ShieldCheck className="h-3 w-3" /> Enabled</Badge> : <Badge variant="muted">Disabled</Badge>}</div>
          {!user?.totp_enabled && !setup && <Button onClick={start2fa}>Set up 2FA</Button>}
          {setup && (
            <div className="space-y-2 rounded-lg border border-border p-3 text-xs">
              <p>Add this secret to your authenticator app, then enter the current code.</p>
              <code className="block break-all rounded bg-muted p-2 font-mono">{setup.secret}</code>
              <a href={setup.otpauth_uri} className="text-primary underline">Open in authenticator app</a>
              <div className="flex gap-2"><Input inputMode="numeric" placeholder="123456" value={code} onChange={(e) => setCode(e.target.value)} className="w-32" /><Button onClick={enable} disabled={code.length < 6}>Enable</Button></div>
            </div>
          )}
          {user?.totp_enabled && <div className="flex gap-2"><Input inputMode="numeric" placeholder="Code to disable" value={code} onChange={(e) => setCode(e.target.value)} className="w-40" /><Button variant="outline" onClick={disable} disabled={code.length < 6}>Disable 2FA</Button></div>}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2"><Laptop className="h-4 w-4" /> Active sessions</CardTitle><CardDescription>Sign out of other devices.</CardDescription></CardHeader>
        <CardContent>
          {sessions.isLoading ? <SkeletonRows rows={3} /> : (
            <ul className="divide-y divide-border">
              {sessions.data?.map((s) => (
                <li key={s.id} className="flex items-center gap-2 py-2 text-xs">
                  <div className="min-w-0 flex-1"><p className="truncate font-medium">{s.user_agent.split(")")[0]?.replace("(", "· ") || "Unknown device"} {s.current && <Badge variant="info" className="ml-1">This device</Badge>}</p><p className="text-muted-foreground">{s.ip_address} · signed in {timeAgo(s.created_at)}</p></div>
                  {!s.current && <Button size="sm" variant="ghost" onClick={() => revoke(s.id)}><LogOut /> Revoke</Button>}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
      <Card className="lg:col-span-2">
        <CardHeader><CardTitle>Audit log</CardTitle><CardDescription>Security-relevant actions on your account.</CardDescription></CardHeader>
        <CardContent>
          {audit.isLoading ? <SkeletonRows rows={5} /> : (
            <ul className="max-h-80 overflow-y-auto divide-y divide-border text-xs">
              {audit.data?.map((a) => <li key={a.id} className="flex items-center justify-between gap-2 py-1.5"><span className="font-mono">{a.action}</span><span className="text-muted-foreground">{a.ip} · {formatDate(a.created_at)} {formatDate(a.created_at, "time")}</span></li>)}
            </ul>
          )}
        </CardContent>
      </Card>
      <Card className="border-destructive/40 lg:col-span-2">
        <CardHeader><CardTitle className="text-destructive">Danger zone</CardTitle></CardHeader>
        <CardContent><Row title="Delete account" desc="Removes your profile, broker credentials, ledger, goals and conversations."><Button variant="destructive" onClick={deleteAccount}>Delete account</Button></Row></CardContent>
      </Card>
    </div>
  );
}

function SettingsInner() {
  const params = useSearchParams();
  const router = useRouter();
  const tab = params.get("tab") ?? "profile";
  return (
    <>
      <PageHeader title="Settings" description="Profile, operating modes, AI preferences and security." />
      <Tabs value={tab} onValueChange={(v) => router.replace(`/settings?tab=${v}`)}>
        <TabsList><TabsTrigger value="profile">Profile</TabsTrigger><TabsTrigger value="modes">Modes</TabsTrigger><TabsTrigger value="ai">AI</TabsTrigger><TabsTrigger value="security">Security</TabsTrigger></TabsList>
        <TabsContent value="profile"><ProfileTab /></TabsContent>
        <TabsContent value="modes"><ModesTab /></TabsContent>
        <TabsContent value="ai"><AITab /></TabsContent>
        <TabsContent value="security"><SecurityTab /></TabsContent>
      </Tabs>
    </>
  );
}

export default function SettingsPage() {
  return (
    <Suspense>
      <SettingsInner />
    </Suspense>
  );
}
