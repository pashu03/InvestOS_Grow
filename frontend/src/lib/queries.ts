"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type {
  AIMessage,
  Allocation,
  BrokerConnection,
  Goal,
  HealthReport,
  HoldingRow,
  MutualFundRow,
  NewsItem,
  Notification,
  Order,
  OrderPreview,
  Paginated,
  Performance,
  PortfolioSummary,
  PriceAlert,
  RebalanceProposal,
  Scenario,
  SIPRow,
  Transaction,
  Watchlist,
} from "@/lib/types";

export const keys = {
  summary: ["portfolio", "summary"] as const,
  holdings: ["portfolio", "holdings"] as const,
  performance: (r: string, s?: string, e?: string) => ["portfolio", "performance", r, s, e] as const,
  allocation: ["portfolio", "allocation"] as const,
  movers: ["portfolio", "movers"] as const,
  upcoming: ["portfolio", "upcoming"] as const,
  dividends: ["portfolio", "dividends"] as const,
  tax: ["portfolio", "tax"] as const,
  overlap: ["portfolio", "overlap"] as const,
  mf: ["portfolio", "mf"] as const,
  transactions: (p: Record<string, unknown>) => ["transactions", p] as const,
  indices: ["market", "indices"] as const,
  instrument: (s: string) => ["market", "instrument", s] as const,
  history: (s: string, r: string) => ["market", "history", s, r] as const,
  screener: (p: Record<string, unknown>) => ["market", "screener", p] as const,
  heatmap: ["market", "heatmap"] as const,
  calendar: ["market", "calendar"] as const,
  watchlists: ["watchlist"] as const,
  alerts: ["watchlist", "alerts"] as const,
  health: ["risk", "health"] as const,
  riskMetrics: (r: string) => ["risk", "metrics", r] as const,
  scenario: (k: string) => ["risk", "scenario", k] as const,
  presets: ["risk", "presets"] as const,
  rebalanceModels: ["rebalance", "models"] as const,
  proposals: ["rebalance", "proposals"] as const,
  orders: (p: Record<string, unknown>) => ["orders", p] as const,
  orderMode: ["orders", "mode"] as const,
  goals: ["goals"] as const,
  news: (p: Record<string, unknown>) => ["news", p] as const,
  notifications: (p: Record<string, unknown>) => ["notifications", p] as const,
  notifPrefs: ["notifications", "prefs"] as const,
  brokers: ["brokers", "available"] as const,
  connections: ["brokers", "connections"] as const,
  aiStatus: ["ai", "status"] as const,
  aiBrief: ["ai", "brief"] as const,
  conversations: ["ai", "conversations"] as const,
  conversation: (id: string) => ["ai", "conversation", id] as const,
  sessions: ["auth", "sessions"] as const,
  audit: ["users", "audit"] as const,
  reportTypes: ["reports", "types"] as const,
};

function qs(params: Record<string, unknown>): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
  });
  const s = sp.toString();
  return s ? `?${s}` : "";
}

// ---- Portfolio -------------------------------------------------------------
export const useSummary = () => useQuery({ queryKey: keys.summary, queryFn: () => api<PortfolioSummary>("/portfolio/summary"), refetchInterval: 30_000 });
export const useHoldings = () => useQuery({ queryKey: keys.holdings, queryFn: () => api<{ items: HoldingRow[]; count: number; is_demo: boolean }>("/portfolio/holdings"), refetchInterval: 30_000 });
export const usePerformance = (range: string, start?: string, end?: string) =>
  useQuery({ queryKey: keys.performance(range, start, end), queryFn: () => api<Performance>(`/portfolio/performance${qs({ range: start ? "CUSTOM" : range, start, end })}`) });
export const useAllocation = () => useQuery({ queryKey: keys.allocation, queryFn: () => api<Allocation>("/portfolio/allocation") });
export const useMovers = () => useQuery({ queryKey: keys.movers, queryFn: () => api<Record<string, HoldingRow[]>>("/portfolio/movers") });
export const useUpcoming = () => useQuery({ queryKey: keys.upcoming, queryFn: () => api<{ sips: { id: string; name: string; symbol: string; amount: number; next_date: string; frequency: string }[]; corporate_actions: { id: string; symbol: string; name: string; type: string; ex_date: string; details: Record<string, string> }[] }>("/portfolio/upcoming") });
export const useDividends = () => useQuery({ queryKey: keys.dividends, queryFn: () => api<{ total: number; this_fy: number; by_month: { month: string; amount: number }[]; by_symbol: { symbol: string; amount: number }[]; recent: { date: string; symbol: string; amount: number }[] }>("/portfolio/dividends") });
export const useTax = () => useQuery({ queryKey: keys.tax, queryFn: () => api<{ realised: Record<string, unknown>; unrealised_if_sold_today: Record<string, unknown>; fees_and_taxes_paid: number }>("/portfolio/tax") });
export const useOverlap = () => useQuery({ queryKey: keys.overlap, queryFn: () => api<{ matrix: { funds: string[]; pairs: { fund_a: string; fund_b: string; overlap_pct: number }[] }; look_through: { isin: string; name: string; value: number; pct_of_mf: number }[]; double_exposure: { symbol: string; name: string; direct_value: number; via_funds_value: number; total: number }[]; penalty: number }>("/portfolio/overlap") });
export const useMutualFunds = () => useQuery({ queryKey: keys.mf, queryFn: () => api<{ funds: MutualFundRow[]; sips: SIPRow[]; monthly_sip_total: number }>("/portfolio/mutual-funds") });
export const useTransactions = (p: Record<string, unknown>) => useQuery({ queryKey: keys.transactions(p), queryFn: () => api<Paginated<Transaction>>(`/transactions${qs(p)}`) });

// ---- Market ----------------------------------------------------------------
export const useIndices = () => useQuery({ queryKey: keys.indices, queryFn: () => api<{ items: { symbol: string; name: string; last_price: number; day_change: number; day_change_pct: number; source: string; is_live: boolean; as_of: string }[]; is_demo: boolean }>("/market/indices"), refetchInterval: 20_000 });
export const useInstrument = (symbol: string) => useQuery({ queryKey: keys.instrument(symbol), queryFn: () => api<{ instrument: { id: string; symbol: string; name: string; exchange: string; isin: string | null; instrument_type: string; asset_class: string; sector: string | null; industry: string | null; market_cap: string | null }; quote: Record<string, unknown>; fundamentals: Record<string, number | null>; is_demo_fundamentals: boolean; scheme: Record<string, unknown> | null; corporate_actions: { type: string; ex_date: string; details: Record<string, string> }[] }>(`/market/instruments/${symbol}`), enabled: !!symbol });
export const useHistory = (symbol: string, range: string) => useQuery({ queryKey: keys.history(symbol, range), queryFn: () => api<{ symbol: string; bars: { time: string; open: number; high: number; low: number; close: number; volume: number }[]; indicators: Record<string, unknown>; source: string }>(`/market/instruments/${symbol}/history?range=${range}`), enabled: !!symbol });
export const useScreener = (p: Record<string, unknown>) => useQuery({ queryKey: keys.screener(p), queryFn: () => api<{ items: Record<string, unknown>[]; sectors: string[]; is_demo: boolean }>(`/market/screener${qs(p)}`) });
export const useHeatmap = () => useQuery({ queryKey: keys.heatmap, queryFn: () => api<{ sectors: { sector: string; change_pct: number; market_cap: number; stocks: { symbol: string; name: string; change_pct: number; market_cap: number }[] }[]; is_demo: boolean }>("/market/sectors/heatmap") });
export const useCalendar = () => useQuery({ queryKey: keys.calendar, queryFn: () => api<{ corporate_actions: { symbol: string; name: string; type: string; ex_date: string; details: Record<string, string> }[]; earnings: { symbol: string; name: string; date: string; event: string }[]; is_demo: boolean }>("/market/calendar") });

// ---- Watchlist -------------------------------------------------------------
export const useWatchlists = () => useQuery({ queryKey: keys.watchlists, queryFn: () => api<{ watchlists: Watchlist[] }>("/watchlist"), refetchInterval: 30_000 });
export const useAlerts = () => useQuery({ queryKey: keys.alerts, queryFn: () => api<{ items: PriceAlert[] }>("/watchlist/alerts") });

// ---- Risk ------------------------------------------------------------------
export const useHealth = () => useQuery({ queryKey: keys.health, queryFn: () => api<HealthReport>("/risk/health") });
export const useRiskMetrics = (range: string) => useQuery({ queryKey: keys.riskMetrics(range), queryFn: () => api<{ risk: Performance["risk"]; capture: Performance["capture"]; concentration: Allocation["concentration"]; diversification: Allocation["diversification"]; by_sector: Allocation["by_sector"]; by_asset_class: Allocation["by_asset_class"] }>(`/risk/metrics?range=${range}`) });
export const usePresets = () => useQuery({ queryKey: keys.presets, queryFn: () => api<{ presets: { key: string; label: string; type: string }[] }>("/risk/scenarios") });
export const useScenario = (key: string) => useQuery({ queryKey: keys.scenario(key), queryFn: () => api<Scenario>(`/risk/scenarios/${key}`), enabled: !!key });

// ---- Rebalance -------------------------------------------------------------
export const useRebalanceModels = () => useQuery({ queryKey: keys.rebalanceModels, queryFn: () => api<{ models: Record<string, Record<string, number>>; current: Record<string, number> }>("/rebalance/models") });
export const useProposals = () => useQuery({ queryKey: keys.proposals, queryFn: () => api<{ items: RebalanceProposal[] }>("/rebalance/proposals") });

// ---- Orders ----------------------------------------------------------------
export const useOrders = (p: Record<string, unknown>) => useQuery({ queryKey: keys.orders(p), queryFn: () => api<Paginated<Order>>(`/orders${qs(p)}`), refetchInterval: 15_000 });
export const useOrderMode = () => useQuery({ queryKey: keys.orderMode, queryFn: () => api<{ trading_mode: string; effective_mode: string; paper_allowed: boolean; live_allowed: boolean; paper_cash: number }>("/orders/mode") });
export const usePreviewOrder = () => useMutation({ mutationFn: (body: Record<string, unknown>) => api<OrderPreview>("/orders/preview", { body }) });

// ---- Goals -----------------------------------------------------------------
export const useGoals = () => useQuery({ queryKey: keys.goals, queryFn: () => api<{ items: Goal[]; types: string[]; summary: { total_target: number; total_current: number; on_track: number; active: number } }>("/goals") });

// ---- News ------------------------------------------------------------------
export const useNews = (p: Record<string, unknown>) => useQuery({ queryKey: keys.news(p), queryFn: () => api<{ items: NewsItem[]; portfolio_sentiment: { score: number; label: string; articles: number }; is_demo: boolean }>(`/news${qs(p)}`) });

// ---- Notifications ---------------------------------------------------------
export const useNotifications = (p: Record<string, unknown> = {}) => useQuery({ queryKey: keys.notifications(p), queryFn: () => api<{ items: Notification[]; total: number; unread: number; page: number }>(`/notifications${qs(p)}`), refetchInterval: 30_000 });
export const useNotifPrefs = () => useQuery({ queryKey: keys.notifPrefs, queryFn: () => api<Record<string, boolean | number>>("/notifications/preferences") });

// ---- Brokers ---------------------------------------------------------------
export const useBrokers = () => useQuery({ queryKey: keys.brokers, queryFn: () => api<{ brokers: { key: string; name: string; available: boolean; auth_methods: string[]; capabilities: Record<string, boolean | string> }[]; server_mode: string; connected_mode_enabled: boolean }>("/brokers/available") });
export const useConnections = () => useQuery({ queryKey: keys.connections, queryFn: () => api<{ items: BrokerConnection[] }>("/brokers/connections") });

// ---- AI --------------------------------------------------------------------
export const useAIStatus = () => useQuery({ queryKey: keys.aiStatus, queryFn: () => api<{ active_provider: string; consent: boolean; configured_providers: string[]; preferred: string; external_available: boolean; suggested_questions: string[] }>("/ai/status") });
export const useAIBrief = () => useQuery({ queryKey: keys.aiBrief, queryFn: () => api<{ as_of: string; is_demo: boolean; insights: { kind: string; text: string; severity?: string }[]; sources: string[] }>("/ai/brief") });
export const useConversations = () => useQuery({ queryKey: keys.conversations, queryFn: () => api<{ items: { id: string; title: string; updated_at: string; message_count: number }[] }>("/ai/conversations") });
export const useConversation = (id: string | null) => useQuery({ queryKey: keys.conversation(id ?? ""), queryFn: () => api<{ id: string; title: string; messages: AIMessage[] }>(`/ai/conversations/${id}`), enabled: !!id });

// ---- Misc ------------------------------------------------------------------
export const useSessions = () => useQuery({ queryKey: keys.sessions, queryFn: () => api<{ id: string; user_agent: string; ip_address: string; created_at: string; expires_at: string; current: boolean }[]>("/auth/sessions") });
export const useAudit = () => useQuery({ queryKey: keys.audit, queryFn: () => api<{ id: string; action: string; resource: string; resource_id: string | null; ip: string; created_at: string; meta: Record<string, unknown> }[]>("/users/me/audit") });

export function useInvalidate() {
  const qc = useQueryClient();
  return (...prefixes: readonly (readonly unknown[])[]) => prefixes.forEach((p) => qc.invalidateQueries({ queryKey: p as unknown[] }));
}
