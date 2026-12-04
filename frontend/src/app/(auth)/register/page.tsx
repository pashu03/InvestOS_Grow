import { Suspense } from "react";
import { RegisterForm } from "@/components/auth/auth-form";
import { AuthBootstrap } from "@/components/auth/bootstrap";

export const metadata = { title: "Create account" };

export default function RegisterPage() {
  return (
    <Suspense>
      <AuthBootstrap />
      <RegisterForm />
    </Suspense>
  );
}
