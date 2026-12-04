import { Suspense } from "react";
import { LoginForm } from "@/components/auth/auth-form";
import { AuthBootstrap } from "@/components/auth/bootstrap";

export const metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <Suspense>
      <AuthBootstrap />
      <LoginForm />
    </Suspense>
  );
}
