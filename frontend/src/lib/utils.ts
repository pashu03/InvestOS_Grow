import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const inr2 = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const num = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });

export function formatINR(v: number | null | undefined, opts: { decimals?: boolean; compact?: boolean; sign?: boolean } = {}): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  const sign = opts.sign && v > 0 ? "+" : "";
  if (opts.compact) return sign + formatCompactINR(v);
  return sign + (opts.decimals ? inr2.format(v) : inr.format(v));
}

export function formatCompactINR(v: number): string {
  const abs = Math.abs(v);
  const neg = v < 0 ? "-" : "";
  if (abs >= 1e7) return `${neg}₹${(abs / 1e7).toFixed(2)} Cr`;
  if (abs >= 1e5) return `${neg}₹${(abs / 1e5).toFixed(2)} L`;
  if (abs >= 1e3) return `${neg}₹${num.format(Math.round(abs))}`;
  return `${neg}₹${abs.toFixed(abs < 10 ? 2 : 0)}`;
}

export function formatNumber(v: number | null | undefined, digits = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: digits, minimumFractionDigits: Number.isInteger(v) ? 0 : Math.min(digits, 2) }).format(v);
}

export function formatPct(v: number | null | undefined, opts: { sign?: boolean; digits?: number } = { sign: true }): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  const d = opts.digits ?? 2;
  const s = opts.sign !== false && v > 0 ? "+" : "";
  return `${s}${v.toFixed(d)}%`;
}

export function formatDate(iso: string | null | undefined, style: "short" | "medium" | "long" | "time" = "medium"): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  if (style === "time") return d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
  if (style === "short") return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
  if (style === "long") return d.toLocaleDateString("en-IN", { day: "2-digit", month: "long", year: "numeric" });
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "";
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  if (diff < 86400 * 7) return `${Math.floor(diff / 86400)}d ago`;
  return formatDate(iso, "short");
}

export function pnlClass(v: number | null | undefined): string {
  if (v === null || v === undefined || v === 0) return "text-muted-foreground";
  return v > 0 ? "text-gain" : "text-loss";
}

export const SERIES = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)", "var(--series-5)", "var(--series-6)", "var(--series-7)", "var(--series-8)"];

export const ASSET_LABELS: Record<string, string> = {
  equity: "Stocks",
  mutual_fund: "Mutual Funds",
  etf: "ETFs",
  gold: "Gold",
  debt: "Debt",
  cash: "Cash",
  index: "Index",
};

export function assetLabel(key: string | null | undefined): string {
  if (!key) return "Other";
  return ASSET_LABELS[key] ?? key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function initials(name: string | null | undefined, fallback = "U"): string {
  if (!name) return fallback;
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]!.toUpperCase())
    .join("");
}
