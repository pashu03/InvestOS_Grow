"use client";

import { useEffect } from "react";
import { useAuth } from "@/stores/auth";

/** Loads public config (e.g. whether Google sign-in is enabled) on auth pages. */
export function AuthBootstrap() {
  const { status, bootstrap } = useAuth();
  useEffect(() => {
    if (status === "idle") void bootstrap();
  }, [status, bootstrap]);
  return null;
}
