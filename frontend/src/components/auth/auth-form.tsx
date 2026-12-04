"use client";

import { useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Eye, EyeOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/stores/auth";
import type { User } from "@/lib/types";

const loginSchema = z.object({ email: z.string().email("Enter a valid email"), password: z.string().min(1, "Password is required"), totp_code: z.string().optional() });
const registerSchema = z.object({
  full_name: z.string().min(2, "Enter your name").max(120),
  email: z.string().email("Enter a valid email"),
  password: z.string().min(10, "At least 10 characters").regex(/(?=.*[a-z])(?=.*[A-Z])(?=.*\d)|(?=.*[a-z])(?=.*\d)(?=.*[^A-Za-z0-9])|(?=.*[A-Z])(?=.*\d)(?=.*[^A-Za-z0-9])|(?=.*[a-z])(?=.*[A-Z])(?=.*[^A-Za-z0-9])/, "Use three of: lowercase, uppercase, digits, symbols"),
});

function PasswordInput(props: React.ComponentProps<typeof Input>) {
  const [show, setShow] = useState(false);
  return (
    <div className="relative">
      <Input {...props} type={show ? "text" : "password"} className="pr-10" />
      <button type="button" onClick={() => setShow((s) => !s)} aria-label={show ? "Hide password" : "Show password"} className="absolute inset-y-0 right-0 flex w-10 items-center justify-center text-muted-foreground hover:text-foreground">
        {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
      </button>
    </div>
  );
}

function GoogleButton() {
  const { config } = useAuth();
  if (!config?.google_oauth_enabled) return null;
  const start = async () => {
    const redirect = `${window.location.origin}/auth/google/callback`;
    const r = await api<{ url: string }>(`/auth/google/url?redirect_uri=${encodeURIComponent(redirect)}`);
    window.location.href = r.url;
  };
  return (
    <>
      <div className="relative my-5 text-center text-xs text-muted-foreground before:absolute before:inset-x-0 before:top-1/2 before:h-px before:bg-border">
        <span className="relative bg-background px-2">or</span>
      </div>
      <Button type="button" variant="outline" className="w-full" onClick={start}>
        <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" /><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" /><path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" /><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" /></svg>
        Continue with Google
      </Button>
    </>
  );
}

export function LoginForm() {
  const params = useSearchParams();
  const { setUser, bootstrap } = useAuth();
  const [mfa, setMfa] = useState(false);
  const form = useForm<z.infer<typeof loginSchema>>({ resolver: zodResolver(loginSchema), defaultValues: { email: "", password: "", totp_code: "" } });

  const onSubmit = form.handleSubmit(async (values) => {
    try {
      const r = await api<{ user: User; csrf_token: string; mfa_required: boolean }>("/auth/login", { body: { ...values, totp_code: values.totp_code || undefined } });
      if (r.mfa_required) {
        setMfa(true);
        toast.message("Enter the 6-digit code from your authenticator app.");
        return;
      }
      setUser(r.user);
      await bootstrap();
      // Full navigation: clears any prefetched (pre-login) redirect in the router cache.
      const next = params.get("next") || "/overview";
      window.location.replace(next.startsWith("/") ? next : "/overview");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Sign-in failed");
    }
  });

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <div>
        <h1 className="text-2xl font-semibold">Welcome back</h1>
        <p className="mt-1 text-sm text-muted-foreground">Sign in to your InvestOS account.</p>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="email">Email</Label>
        <Input id="email" type="email" autoComplete="email" inputMode="email" {...form.register("email")} />
        {form.formState.errors.email && <p className="text-xs text-destructive">{form.formState.errors.email.message}</p>}
      </div>
      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <Label htmlFor="password">Password</Label>
          <Link href="/forgot-password" className="text-xs text-primary hover:underline">Forgot password?</Link>
        </div>
        <PasswordInput id="password" autoComplete="current-password" {...form.register("password")} />
        {form.formState.errors.password && <p className="text-xs text-destructive">{form.formState.errors.password.message}</p>}
      </div>
      {mfa && (
        <div className="space-y-1.5">
          <Label htmlFor="totp">Authenticator code</Label>
          <Input id="totp" inputMode="numeric" autoComplete="one-time-code" maxLength={8} placeholder="123 456" {...form.register("totp_code")} autoFocus />
        </div>
      )}
      <Button type="submit" className="w-full" loading={form.formState.isSubmitting}>Sign in</Button>
      <GoogleButton />
      <div className="rounded-lg border border-dashed border-border bg-muted/40 p-3 text-xs text-muted-foreground">
        <p className="font-medium text-foreground">Try the demo</p>
        <p className="mt-0.5">
          <button type="button" className="font-mono text-primary hover:underline" onClick={() => { form.setValue("email", "demo@investos.app"); form.setValue("password", "Demo@12345"); }}>demo@investos.app / Demo@12345</button>
        </p>
      </div>
      <p className="text-center text-sm text-muted-foreground">
        New here? <Link href="/register" className="font-medium text-primary hover:underline">Create an account</Link>
      </p>
    </form>
  );
}

export function RegisterForm() {
  const { setUser, bootstrap } = useAuth();
  const form = useForm<z.infer<typeof registerSchema>>({ resolver: zodResolver(registerSchema), defaultValues: { full_name: "", email: "", password: "" } });
  const onSubmit = form.handleSubmit(async (values) => {
    try {
      const r = await api<{ user: User }>("/auth/register", { body: values });
      setUser(r.user);
      await bootstrap();
      toast.success("Account created. Check your email to verify your address.");
      window.location.replace("/overview");
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Registration failed");
    }
  });
  const pw = form.watch("password");
  const strength = [pw.length >= 10, /[a-z]/.test(pw) && /[A-Z]/.test(pw), /\d/.test(pw), /[^A-Za-z0-9]/.test(pw)].filter(Boolean).length;
  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <div>
        <h1 className="text-2xl font-semibold">Create your account</h1>
        <p className="mt-1 text-sm text-muted-foreground">Start in demo mode; connect a broker whenever you are ready.</p>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="name">Full name</Label>
        <Input id="name" autoComplete="name" {...form.register("full_name")} />
        {form.formState.errors.full_name && <p className="text-xs text-destructive">{form.formState.errors.full_name.message}</p>}
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="email">Email</Label>
        <Input id="email" type="email" autoComplete="email" inputMode="email" {...form.register("email")} />
        {form.formState.errors.email && <p className="text-xs text-destructive">{form.formState.errors.email.message}</p>}
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="password">Password</Label>
        <PasswordInput id="password" autoComplete="new-password" {...form.register("password")} />
        <div className="flex gap-1" aria-hidden>
          {[0, 1, 2, 3].map((i) => <span key={i} className={`h-1 flex-1 rounded-full ${i < strength ? (strength >= 3 ? "bg-gain" : "bg-warning") : "bg-muted"}`} />)}
        </div>
        <p className="text-[11px] text-muted-foreground">10+ characters with three of: lowercase, uppercase, digits, symbols.</p>
        {form.formState.errors.password && <p className="text-xs text-destructive">{form.formState.errors.password.message}</p>}
      </div>
      <Button type="submit" className="w-full" loading={form.formState.isSubmitting}>Create account</Button>
      <GoogleButton />
      <p className="text-center text-sm text-muted-foreground">
        Already have an account? <Link href="/login" className="font-medium text-primary hover:underline">Sign in</Link>
      </p>
    </form>
  );
}
