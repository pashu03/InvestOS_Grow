"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronsLeft, ChevronsRight } from "lucide-react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { GROUP_LABELS, NAV, type NavItem } from "@/components/layout/nav-config";
import { useUI } from "@/stores/ui";
import { cn } from "@/lib/utils";
import { Logo } from "@/components/layout/logo";

function NavLink({ item, collapsed, onNavigate }: { item: NavItem; collapsed: boolean; onNavigate?: () => void }) {
  const pathname = usePathname();
  const active = pathname === item.href || pathname.startsWith(item.href + "/");
  const link = (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "group flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors min-h-[40px]",
        active ? "bg-sidebar-accent text-sidebar-accent-foreground" : "text-sidebar-foreground/75 hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
        collapsed && "justify-center px-0",
      )}
    >
      <item.icon className={cn("h-[18px] w-[18px] shrink-0", active ? "text-primary" : "text-sidebar-foreground/60 group-hover:text-sidebar-foreground")} />
      {!collapsed && <span className="truncate">{item.label}</span>}
    </Link>
  );
  if (!collapsed) return link;
  return (
    <Tooltip>
      <TooltipTrigger asChild>{link}</TooltipTrigger>
      <TooltipContent side="right">{item.label}</TooltipContent>
    </Tooltip>
  );
}

export function SidebarNav({ collapsed = false, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  const groups = Array.from(new Set(NAV.map((n) => n.group)));
  return (
    <nav className="flex flex-1 flex-col gap-4 overflow-y-auto px-2 py-3" aria-label="Primary">
      {groups.map((g) => (
        <div key={g} className="space-y-0.5">
          {!collapsed && <p className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">{GROUP_LABELS[g]}</p>}
          {collapsed && <div className="mx-3 my-1 h-px bg-sidebar-border" />}
          {NAV.filter((n) => n.group === g).map((item) => (
            <NavLink key={item.href} item={item} collapsed={collapsed} onNavigate={onNavigate} />
          ))}
        </div>
      ))}
    </nav>
  );
}

export function Sidebar() {
  const { sidebarCollapsed, toggleSidebar } = useUI();
  return (
    <aside
      className={cn(
        "hidden lg:flex fixed inset-y-0 left-0 z-30 flex-col border-r border-sidebar-border bg-sidebar transition-[width] duration-200",
        sidebarCollapsed ? "w-[68px]" : "w-60 3xl:w-64",
      )}
      aria-label="Sidebar"
    >
      <div className={cn("flex h-14 items-center border-b border-sidebar-border px-4", sidebarCollapsed && "justify-center px-0")}>
        <Logo compact={sidebarCollapsed} />
      </div>
      <SidebarNav collapsed={sidebarCollapsed} />
      <button
        type="button"
        onClick={toggleSidebar}
        aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
        className="flex h-11 items-center justify-center gap-2 border-t border-sidebar-border text-xs text-muted-foreground hover:bg-sidebar-accent/60 hover:text-foreground"
      >
        {sidebarCollapsed ? <ChevronsRight className="h-4 w-4" /> : (
          <>
            <ChevronsLeft className="h-4 w-4" /> Collapse
          </>
        )}
      </button>
    </aside>
  );
}
