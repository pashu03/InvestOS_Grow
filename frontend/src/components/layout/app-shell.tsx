"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Sidebar } from "@/components/layout/sidebar";
import { Header } from "@/components/layout/header";
import { BottomNav } from "@/components/layout/bottom-nav";
import { useAuth } from "@/stores/auth";
import { useUI } from "@/stores/ui";
import { cn } from "@/lib/utils";
import { Skeleton } from "@/components/ui/skeleton";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { status, bootstrap } = useAuth();
  const { sidebarCollapsed } = useUI();
  const router = useRouter();

  useEffect(() => {
    if (status === "idle") void bootstrap();
  }, [status, bootstrap]);

  useEffect(() => {
    if (status === "anonymous") router.replace("/login");
  }, [status, router]);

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
