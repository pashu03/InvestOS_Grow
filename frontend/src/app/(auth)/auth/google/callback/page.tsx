"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/stores/auth";
import type { User } from "@/lib/types";

function Callback() {
  const params = useSearchParams();
  const { setUser, bootstrap } = useAuth();
  const [error, setError] = useState("");
  useEffect(() => {
    const code = params.get("code");
    if (!code) {
      setError("No authorization code returned by Google.");
      return;
    }
    api<{ user: User }>("/auth/google", { body: { code, redirect_uri: `${window.location.origin}/auth/google/callback` } })
      .then(async (r) => {
        setUser(r.user);
        await bootstrap();
        window.location.replace("/overview");
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Google sign-in failed."));
  }, [params, setUser, bootstrap]);
  return <p className="text-center text-sm text-muted-foreground">{error || "Completing sign-in…"}</p>;
}

export default function GoogleCallbackPage() {
  return (
    <Suspense>
      <Callback />
    </Suspense>
  );
}
