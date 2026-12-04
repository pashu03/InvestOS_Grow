"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, XCircle } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";

function Verify() {
  const token = useSearchParams().get("token") ?? "";
  const [state, setState] = useState<"pending" | "ok" | "error">("pending");
  const [msg, setMsg] = useState("");
  useEffect(() => {
    if (!token) {
      setState("error");
      setMsg("Missing verification token.");
      return;
    }
    api("/auth/verify-email", { body: { token } })
      .then(() => setState("ok"))
      .catch((e) => {
        setState("error");
        setMsg(e instanceof ApiError ? e.message : "Verification failed.");
      });
  }, [token]);
  return (
    <div className="space-y-4 text-center">
      {state === "pending" && <p className="text-sm text-muted-foreground">Verifying…</p>}
      {state === "ok" && (
        <>
          <CheckCircle2 className="mx-auto h-10 w-10 text-gain" />
          <h1 className="text-xl font-semibold">Email verified</h1>
          <Button asChild className="w-full"><Link href="/overview">Go to dashboard</Link></Button>
        </>
      )}
      {state === "error" && (
        <>
          <XCircle className="mx-auto h-10 w-10 text-destructive" />
          <h1 className="text-xl font-semibold">Link invalid</h1>
          <p className="text-sm text-muted-foreground">{msg}</p>
          <Button asChild variant="outline" className="w-full"><Link href="/settings">Resend from settings</Link></Button>
        </>
      )}
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense>
      <Verify />
    </Suspense>
  );
}
