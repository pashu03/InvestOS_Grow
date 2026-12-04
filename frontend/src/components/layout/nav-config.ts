import {
  Activity,
  BarChart3,
  Bell,
  Bot,
  Briefcase,
  Compass,
  Flag,
  LayoutDashboard,
  LineChart,
  Link2,
  ListOrdered,
  Newspaper,
  PieChart,
  Scale,
  Settings,
  Star,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  short?: string;
  icon: LucideIcon;
  group: "core" | "markets" | "intelligence" | "manage" | "system";
}

export const NAV: NavItem[] = [
  { href: "/overview", label: "Overview", icon: LayoutDashboard, group: "core" },
  { href: "/portfolio", label: "My Portfolio", short: "Portfolio", icon: Briefcase, group: "core" },
  { href: "/market", label: "Market Explorer", short: "Market", icon: Compass, group: "markets" },
  { href: "/stocks", label: "Stocks", icon: LineChart, group: "markets" },
  { href: "/mutual-funds", label: "Mutual Funds & SIPs", short: "Funds", icon: PieChart, group: "markets" },
  { href: "/watchlist", label: "Watchlist", icon: Star, group: "markets" },
  { href: "/assistant", label: "AI Assistant", short: "Assistant", icon: Bot, group: "intelligence" },
  { href: "/risk", label: "Risk Analysis", short: "Risk", icon: Activity, group: "intelligence" },
  { href: "/rebalance", label: "Rebalancing", icon: Scale, group: "intelligence" },
  { href: "/orders", label: "Orders & Transactions", short: "Orders", icon: ListOrdered, group: "manage" },
  { href: "/goals", label: "Financial Goals", short: "Goals", icon: Flag, group: "manage" },
  { href: "/news", label: "News & Insights", short: "News", icon: Newspaper, group: "manage" },
  { href: "/reports", label: "Reports & Analytics", short: "Reports", icon: BarChart3, group: "manage" },
  { href: "/brokers", label: "Broker Integrations", short: "Brokers", icon: Link2, group: "system" },
  { href: "/notifications", label: "Notifications", icon: Bell, group: "system" },
  { href: "/settings", label: "Settings", icon: Settings, group: "system" },
];

export const GROUP_LABELS: Record<NavItem["group"], string> = {
  core: "Portfolio",
  markets: "Markets",
  intelligence: "Intelligence",
  manage: "Manage",
  system: "System",
};

/** The five destinations pinned to the mobile bottom bar; everything else sits in "More". */
export const MOBILE_PRIMARY = ["/overview", "/portfolio", "/market", "/assistant", "/orders"];

export const FILE_ROUTE_TITLES: Record<string, string> = Object.fromEntries(NAV.map((n) => [n.href, n.label]));
