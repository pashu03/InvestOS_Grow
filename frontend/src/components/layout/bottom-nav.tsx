"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { MoreHorizontal } from "lucide-react";
import { MOBILE_PRIMARY, NAV } from "@/components/layout/nav-config";
import { useUI } from "@/stores/ui";
import { cn } from "@/lib/utils";

export function BottomNav() {
  const pathname = usePathname();
  const { setMobileNav } = useUI();
  const items = MOBILE_PRIMARY.map((href) => NAV.find((n) => n.href === href)!).filter(Boolean);
  return (
    <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-border glass lg:hidden safe-bottom" aria-label="Mobile navigation">
      <ul className="grid grid-cols-6">
        {items.map((item) => {
          const active = pathname === item.href || pathname.startsWith(item.href + "/");
          return (
            <li key={item.href}>
              <Link href={item.href} aria-current={active ? "page" : undefined} className={cn("flex min-h-[56px] flex-col items-center justify-center gap-1 text-[10px] font-medium", active ? "text-primary" : "text-muted-foreground")}>
                <item.icon className="h-5 w-5" strokeWidth={active ? 2.4 : 2} />
                <span className="truncate max-w-[64px]">{item.short ?? item.label}</span>
              </Link>
            </li>
          );
        })}
        <li>
          <button type="button" onClick={() => setMobileNav(true)} className="flex w-full min-h-[56px] flex-col items-center justify-center gap-1 text-[10px] font-medium text-muted-foreground">
            <MoreHorizontal className="h-5 w-5" />
            More
          </button>
        </li>
      </ul>
    </nav>
  );
}
