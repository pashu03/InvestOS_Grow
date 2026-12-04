"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useTheme } from "next-themes";
import { Bell, LogOut, Menu, Moon, Search, Settings, Sun, User as UserIcon, Monitor, Shield, BadgeCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Avatar, AvatarFallback, Kbd } from "@/components/ui/misc";
import { SidebarNav } from "@/components/layout/sidebar";
import { Logo } from "@/components/layout/logo";
import { FILE_ROUTE_TITLES } from "@/components/layout/nav-config";
import { CommandPalette } from "@/components/layout/command-palette";
import { useAuth } from "@/stores/auth";
import { useUI } from "@/stores/ui";
import { useNotifications } from "@/lib/queries";
import { initials } from "@/lib/utils";

function ModeBadges() {
  const { user } = useAuth();
  if (!user) return null;
  const mode = user.effective_trading_mode;
  return (
    <div className="hidden items-center gap-1.5 md:flex">
      <Badge variant={user.data_mode === "demo" ? "warning" : "gain"} className="uppercase tracking-wide">
        {user.data_mode === "demo" ? "Demo data" : "Connected"}
      </Badge>
      <Badge variant={mode === "live" ? "loss" : mode === "paper" ? "info" : "muted"} className="uppercase tracking-wide">
        {mode === "read_only" ? "Read-only" : mode === "paper" ? "Paper trading" : "Live trading"}
      </Badge>
    </div>
  );
}

function ThemeToggle() {
  const { setTheme, theme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" aria-label="Change theme">
          {mounted && theme === "dark" ? <Moon /> : <Sun />}
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem onClick={() => setTheme("light")}><Sun /> Light</DropdownMenuItem>
        <DropdownMenuItem onClick={() => setTheme("dark")}><Moon /> Dark</DropdownMenuItem>
        <DropdownMenuItem onClick={() => setTheme("system")}><Monitor /> System</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function Header() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();
  const { mobileNavOpen, setMobileNav, setCommandOpen } = useUI();
  const { data: notif } = useNotifications({ page_size: 1 });
  const title = Object.entries(FILE_ROUTE_TITLES).find(([href]) => pathname === href || pathname.startsWith(href + "/"))?.[1] ?? "InvestOS";

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [setCommandOpen]);

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b border-border glass px-3 sm:px-4 lg:px-6 safe-top">
      <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Open navigation" onClick={() => setMobileNav(true)}>
        <Menu />
      </Button>
      <div className="lg:hidden">
        <Logo compact className="sm:hidden" />
        <Logo className="hidden sm:flex" />
      </div>
      <h1 className="hidden lg:block text-base font-semibold truncate">{title}</h1>
      <div className="flex-1" />
      <ModeBadges />
      <button
        type="button"
        onClick={() => setCommandOpen(true)}
        className="hidden sm:flex h-9 w-44 lg:w-64 items-center gap-2 rounded-md border border-input bg-card px-3 text-xs text-muted-foreground hover:bg-accent/60"
        aria-label="Search stocks, funds and pages"
      >
        <Search className="h-3.5 w-3.5" />
        <span className="flex-1 text-left">Search…</span>
        <Kbd>⌘K</Kbd>
      </button>
      <Button variant="ghost" size="icon" className="sm:hidden" aria-label="Search" onClick={() => setCommandOpen(true)}>
        <Search />
      </Button>
      <Button variant="ghost" size="icon" asChild aria-label="Notifications">
        <Link href="/notifications" className="relative">
          <Bell />
          {!!notif?.unread && <span className="absolute right-1.5 top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-loss px-1 text-[10px] font-semibold text-white">{notif.unread > 9 ? "9+" : notif.unread}</span>}
        </Link>
      </Button>
      <ThemeToggle />
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <button className="ml-1 rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-ring" aria-label="Account menu">
            <Avatar>
              <AvatarFallback>{initials(user?.full_name, user?.email?.[0]?.toUpperCase())}</AvatarFallback>
            </Avatar>
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-60">
          <DropdownMenuLabel className="font-normal">
            <p className="text-sm font-medium text-foreground truncate">{user?.full_name || "Investor"}</p>
            <p className="truncate text-xs">{user?.email}</p>
            <div className="mt-1.5 flex gap-1 md:hidden">
              <Badge variant={user?.data_mode === "demo" ? "warning" : "gain"}>{user?.data_mode === "demo" ? "Demo" : "Connected"}</Badge>
              <Badge variant="info">{user?.effective_trading_mode?.replace("_", " ")}</Badge>
            </div>
          </DropdownMenuLabel>
          <DropdownMenuSeparator />
          <DropdownMenuItem onClick={() => router.push("/settings")}><UserIcon /> Profile</DropdownMenuItem>
          <DropdownMenuItem onClick={() => router.push("/settings?tab=security")}><Shield /> Security</DropdownMenuItem>
          <DropdownMenuItem onClick={() => router.push("/settings")}><Settings /> Settings</DropdownMenuItem>
          {!user?.is_verified && <DropdownMenuItem onClick={() => router.push("/settings")}><BadgeCheck /> Verify email</DropdownMenuItem>}
          <DropdownMenuSeparator />
          <DropdownMenuItem onClick={async () => { await logout(); window.location.replace("/login"); }}><LogOut /> Sign out</DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <Sheet open={mobileNavOpen} onOpenChange={setMobileNav}>
        <SheetContent side="left" className="p-0 flex flex-col">
          <SheetTitle className="sr-only">Navigation</SheetTitle>
          <div className="flex h-14 items-center border-b border-sidebar-border px-4">
            <Logo />
          </div>
          <SidebarNav onNavigate={() => setMobileNav(false)} />
        </SheetContent>
      </Sheet>
      <CommandPalette />
    </header>
  );
}
