export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_verified: boolean;
  totp_enabled: boolean;
  data_mode: "demo" | "connected";
  trading_mode: "read_only" | "paper" | "live";
  effective_trading_mode: "read_only" | "paper" | "live";
  ai_consent: boolean;
  ai_provider: string | null;
  preferences: Record<string, unknown>;
  google_linked: boolean;
  created_at: string | null;
}

export interface PublicConfig {
  app_name: string;
  app_env: string;
  app_mode: "demo" | "connected";
  investos_mode: "demo" | "connected" | "live";
  mode_locked_by_env: boolean;
  paper_trading_enabled: boolean;
  live_trading_enabled: boolean;
  google_oauth_enabled: boolean;
  ai_providers: string[];
}

export interface PortfolioSummary {
  as_of: string;
  is_demo: boolean;
  data_source: string;
  total_invested: number;
  current_value: number;
  day_pnl: number;
  day_pnl_pct: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  realized_pnl: number;
  dividends: number;
  total_pnl: number;
  xirr_pct: number | null;
  cagr_pct: number | null;
  available_cash: number;
  holdings_count: number;
  since: string | null;
}

export interface HoldingRow {
  id: string;
  instrument_id: string;
  symbol: string;
  name: string;
  exchange: string;
  isin: string | null;
  instrument_type: "EQ" | "ETF" | "MF" | "INDEX";
  asset_class: string;
  sector: string | null;
  market_cap: string | null;
  quantity: number;
  average_price: number;
  current_price: number;
  invested: number;
  current_value: number;
  pnl: number;
  pnl_pct: number;
  day_change: number;
  day_change_pct: number;
  weight_pct: number;
  source: string;
  first_buy_date: string | null;
  last_synced_at: string | null;
}

export interface SeriesPoint {
  date: string;
  value: number;
  invested: number;
  nifty: number | null;
  sensex: number | null;
}

export interface RiskStats {
  volatility_pct: number | null;
  sharpe: number | null;
  sortino: number | null;
  var_95_pct: number | null;
  max_drawdown_pct: number;
  peak_index: number;
  trough_index: number;
  recovered: boolean;
  beta: number | null;
}

export interface Performance {
  range: string;
  start: string;
  end: string;
  series: SeriesPoint[];
  rebased: { portfolio: number[]; nifty: number[]; sensex: number[] };
  period_pnl: number;
  comparison: {
    portfolio: { return_pct: number | null; annualised_pct: number | null };
    benchmarks: Record<string, { return_pct: number | null; annualised_pct: number | null; alpha_pct: number | null }>;
  } | null;
  capture: { up_capture: number | null; down_capture: number | null } | null;
  risk: RiskStats | null;
}

export interface AllocationRow {
  label: string;
  value: number;
  pct: number;
}

export interface Allocation {
  by_asset_class: AllocationRow[];
  by_sector: AllocationRow[];
  by_market_cap: AllocationRow[];
  concentration: {
    top_n: number;
    top_n_pct: number;
    largest_position: { symbol: string; name: string; pct: number } | null;
    hhi_positions: number;
    hhi_sectors: number;
    effective_positions: number;
    warnings: { type: string; label: string; pct: number; limit: number; message: string }[];
  };
  diversification: { score: number; components: Record<string, number> };
}

export interface HealthFactor {
  key: string;
  label: string;
  score: number;
  explanation: string;
  weight: number;
  contribution: number;
}

export interface HealthReport {
  score: number;
  grade: string;
  risk_level: string;
  factors: HealthFactor[];
  improvements: { key: string; label: string; score: number; explanation: string }[];
  history: { date: string; score: number }[];
}

export interface Scenario {
  label: string;
  portfolio_value: number;
  estimated_impact: number;
  estimated_impact_pct: number;
  value_after: number;
  positions: { symbol: string; name: string; value: number; impact_pct: number; impact_value: number; value_after: number }[];
  disclaimer: string;
}

export interface Transaction {
  id: string;
  date: string;
  instrument_id: string;
  symbol: string;
  name: string;
  asset_class: string;
  type: string;
  quantity: number;
  price: number;
  amount: number;
  fees: number;
  taxes: number;
  source: string;
  notes: string | null;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Instrument {
  id: string;
  symbol: string;
  name: string;
  exchange: string;
  isin: string | null;
  instrument_type: string;
  asset_class: string;
  sector: string | null;
  industry: string | null;
  market_cap: string | null;
}

export interface Quote {
  symbol: string;
  exchange: string;
  last_price: number | null;
  day_change: number | null;
  day_change_pct: number | null;
  open?: number | null;
  high?: number | null;
  low?: number | null;
  close?: number | null;
  volume?: number | null;
  week_52_high?: number | null;
  week_52_low?: number | null;
  market_cap?: number | null;
  source: string;
  is_live: boolean;
  as_of?: string;
}

export interface Bar {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface Order {
  id: string;
  mode: "paper" | "live";
  symbol: string;
  name: string;
  instrument_id: string;
  side: "BUY" | "SELL";
  order_type: string;
  product: string;
  quantity: number;
  price: number | null;
  trigger_price: number | null;
  status: string;
  filled_quantity: number;
  average_fill_price: number | null;
  broker_order_id: string | null;
  reference_id: string | null;
  remark: string | null;
  charges: { total: number; net_amount: number } | null;
  placed_at: string | null;
  executed_at: string | null;
  created_at: string;
}

export interface OrderPreview {
  mode: string;
  instrument: { id: string; symbol: string; name: string; exchange: string };
  side: string;
  quantity: number;
  order_type: string;
  product: string;
  price: number | null;
  trigger_price: number | null;
  reference_price: number;
  ltp: number;
  ltp_source: string;
  estimated_value: number;
  charges: Record<string, number>;
  available_cash: number;
  checks: { name: string; ok: boolean; detail: string; blocking: boolean }[];
  can_place: boolean;
  preview_token: string;
  warning: string;
}

export interface Goal {
  id: string;
  name: string;
  goal_type: string;
  target_amount: number;
  target_date: string;
  current_amount: number;
  monthly_contribution: number;
  expected_return_pct: number;
  priority: number;
  status: string;
  notes: string | null;
  months_remaining: number;
  progress_pct: number;
  projected_value: number;
  projected_shortfall: number;
  required_monthly: number;
  on_track: boolean;
  scenarios: { pessimistic: number; expected: number; optimistic: number };
  path: { month: number; value: number }[];
  linked_instrument_ids: string[];
}

export interface NewsItem {
  id: string;
  title: string;
  source: string;
  url: string | null;
  published_at: string;
  summary: string;
  sentiment: number | null;
  sentiment_label: "positive" | "negative" | "neutral" | null;
  tickers: string[];
  sectors: string[];
  relevant_to_portfolio: boolean;
  is_demo: boolean;
}

export interface Notification {
  id: string;
  category: string;
  severity: "info" | "warning" | "critical" | "success";
  title: string;
  body: string;
  data: Record<string, unknown>;
  read: boolean;
  created_at: string;
}

export interface BrokerConnection {
  id: string;
  broker: string;
  label: string;
  auth_method: string;
  status: "connected" | "expired" | "error" | "disconnected";
  api_key_masked: string;
  token_expires_at: string | null;
  last_sync_at: string | null;
  last_sync_status: string | null;
  last_error: string | null;
  sync_stats: Record<string, unknown>;
  capabilities: Record<string, unknown>;
  created_at: string;
}

export interface AIMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  provider: string | null;
  model: string | null;
  data: { intent?: string; sources?: string[]; kinds?: string[]; fallback_reason?: string; refused?: boolean };
  created_at: string | null;
}

export interface RebalanceProposal {
  id: string;
  name: string;
  status: string;
  target_allocation: Record<string, number>;
  current_allocation: Record<string, number>;
  trades: { action: "BUY" | "SELL"; symbol: string; name: string; asset_class: string; quantity: number | null; price: number | null; value: number; charges: number; estimated_tax: number; reason: string }[];
  estimated_charges: number;
  estimated_tax: number;
  rationale: string;
  created_at: string;
}

export interface MutualFundRow extends HoldingRow {
  scheme_code: string | null;
  amc: string | null;
  category: string | null;
  nav: number;
  nav_date: string | null;
  expense_ratio: number | null;
  aum_crore: number | null;
  risk_label: string | null;
  benchmark: string | null;
  top_holdings: { name: string; weight_pct: number; sector: string | null }[];
}

export interface SIPRow {
  id: string;
  instrument_id: string;
  name: string;
  symbol: string;
  amount: number;
  frequency: string;
  day_of_month: number;
  next_date: string;
  status: string;
}

export interface WatchlistItem {
  id: string;
  instrument_id: string;
  symbol: string;
  name: string;
  exchange: string;
  asset_class: string;
  sector: string | null;
  last_price: number | null;
  day_change: number | null;
  day_change_pct: number | null;
  week_52_high: number | null;
  week_52_low: number | null;
  target_price: number | null;
  notes: string | null;
  source: string;
}

export interface Watchlist {
  id: string;
  name: string;
  is_default: boolean;
  items: WatchlistItem[];
}

export interface PriceAlert {
  id: string;
  instrument_id: string;
  symbol: string;
  name: string;
  condition: "above" | "below";
  threshold: number;
  status: string;
  note: string | null;
  last_price: number | null;
  triggered_at: string | null;
}
