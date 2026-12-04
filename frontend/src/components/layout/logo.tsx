import Link from "next/link";
import { cn } from "@/lib/utils";

export function Logo({ compact = false, className }: { compact?: boolean; className?: string }) {
  return (
    <Link href="/overview" prefetch={false} className={cn("flex items-center gap-2.5 font-semibold tracking-tight", className)} aria-label="InvestOS home">
      <span className="relative flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
        <svg viewBox="0 0 24 24" className="h-4.5 w-4.5" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M4 17l5-6 4 4 7-9" />
          <path d="M16 6h4v4" />
        </svg>
      </span>
      {!compact && (
        <span className="text-[15px]">
          Invest<span className="text-primary">OS</span>
        </span>
      )}
    </Link>
  );
}
