"use client";

import { useEffect } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { useAuth } from "@/stores/auth";

/**
 * On public auth pages: loads public config and, if a valid session already exists,
 * forwards to the app. Stale cookies simply leave the user on the login form.
 */
export function AuthBootstrap() {
  const { status, bootstrap } = useAuth();
  const pathname = usePathname();
  const params = useSearchParams();
  useEffect(() => {
    if (status === "idle") void bootstrap();
  }, [status, bootstrap]);
  useEffect(() => {
    if (status === "authenticated" && (pathname === "/login" || pathname === "/register")) {
      const next = params.get("next");
      window.location.replace(next && next.startsWith("/") ? next : "/overview");
    }
  }, [status, pathname, params]);
  return null;
}
