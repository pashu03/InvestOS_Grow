"use client";

import { useEffect } from "react";
import { ServerOff } from "lucide-react";
import { Sidebar } from "@/components/layout/sidebar";
import { Header } from "@/components/layout/header";
import { BottomNav } from "@/components/layout/bottom-nav";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/stores/auth";
import { useUI } from "@/stores/ui";
import { API_URL } from "@/lib/api";
import { cn } from "@/lib/utils";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { status, error, bootstrap } = useAuth();
  const { sidebarCollapsed } = useUI();

  useEffect(() => {
    if (status === "idle") void bootstrap();
  }, [status, bootstrap]);

  useEffect(() => {
    if (status !== "anonymous") return;
    // Drop the readable csrf cookie too, so the next load does not re-probe a dead session.
    document.cookie = "investos_csrf=; Max-Age=0; path=/";
    // Loop guard: if we bounced to /login less than 3 s ago, stop redirecting and let the user act.
    const last = Number(sessionStorage.getItem("investos:lastAuthRedirect") || 0);
    if (Date.now() - last < 3000) return;
    sessionStorage.setItem("investos:lastAuthRedirect", String(Date.now()));
    window.location.replace(`/login?next=${encodeURIComponent(window.location.pathname)}`);
  }, [status]);

  if (status === "error") {
    return (
      <div className="flex min-h-dvh items-center justify-center p-6">
        <div className="w-full max-w-md rounded-xl border border-destructive/30 bg-card p-6 text-center">
          <ServerOff className="mx-auto mb-3 h-8 w-8 text-destructive" />
          <p className="font-semibold">Cannot reach the InvestOS API</p>
          <p className="mt-2 text-sm text-muted-foreground">{error}</p>
          <p className="mt-3 rounded-md bg-muted px-3 py-2 text-left font-mono text-xs break-all">API URL: {API_URL}</p>
          <ul className="mt-3 space-y-1 text-left text-xs text-muted-foreground">
            <li>• Start the backend: <span className="font-mono">npm run dev</span> from the repository root.</li>
            <li>• Make sure nothing else is using that port.</li>
            <li>• The URL comes from <span className="font-mono">NEXT_PUBLIC_API_URL</span> in <span className="font-mono">frontend/.env.local</span>.</li>
          </ul>
          <Button className="mt-4" onClick={() => bootstrap()}>Retry</Button>
        </div>
      </div>
    );
  }

  if (status === "anonymous") {
    return (
      <div className="flex min-h-dvh items-center justify-center p-6">
        <div className="w-full max-w-sm rounded-xl border border-border bg-card p-6 text-center">
          <p className="font-semibold">Your session has expired</p>
          <p className="mt-2 text-sm text-muted-foreground">Please sign in again to continue.</p>
          <Button className="mt-4" onClick={() => window.location.replace("/login")}>Go to sign in</Button>
        </div>
      </div>
    );
  }

  if (status !== "authenticated") {
    return (
      <div className="flex min-h-dvh items-center justify-center p-6">
        <div className="w-full max-w-sm space-y-3">
          <Skeleton className="h-6 w-32" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-3/4" />
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-dvh">
      <Sidebar />
      <div className={cn("flex min-h-dvh flex-col transition-[padding] duration-200", "lg:pl-60 3xl:pl-64", sidebarCollapsed && "lg:pl-[68px] 3xl:pl-[68px]")}>
        <Header />
        <main className="flex-1 pb-20 lg:pb-8">
          <div className="page py-4 sm:py-6 fade-in">{children}</div>
        </main>
      </div>
      <BottomNav />
    </div>
  );
}
