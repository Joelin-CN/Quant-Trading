/** Shared types between main / preload / renderer. */

export type TradingMode = "paper" | "live";

export interface TradingModeInfo {
  current: TradingMode;
  available: TradingMode[];
  live_enabled: boolean;
}

export interface AccountSummary {
  initial_capital: number;
  cash: number;
  equity: number;
  nav: number;
}

export interface PaperPerformance {
  total_return?: number;
  annual_return?: number;
  annual_vol?: number;
  sharpe?: number;
  sortino?: number;
  calmar?: number;
  profit_factor?: number | null;
  sharpe_net_of_costs?: number;
  max_drawdown?: number;
  win_rate?: number;
  trade_count?: number;
  monthly_trades?: number;
  annual_turnover?: number;
  turnover_per_year?: number;
  long_short_pnl?: { long: number; short: number };
  final_equity?: number;
}

export interface Bar {
  datetime: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface BarsResponse {
  symbol: string;
  period: string;
  bars: Bar[];
}

export interface Quote {
  symbol: string;
  name: string;
  price: number;
  change_pct: number;
  volume: number;
  updated_at: string;
}

export interface SentimentPoint {
  date: string;
  score: number;
  pos: number;
  neu: number;
  neg: number;
  news_count: number;
}

export interface SentimentWord {
  word: string;
  value: number;
  sentiment?: "positive" | "negative" | "neutral";
}

export interface ParamGroups {
  [group: string]: Record<string, number | string | boolean | number[]>;
}

export interface ParamsResponse {
  version: number;
  groups: ParamGroups;
}

export interface SignalItem {
  id: number;
  trade_date: string;
  symbol: string;
  symbol_name: string;
  action: "buy" | "sell";
  score: number;
  reason: string;
  est_cost: number;
  status: "pending" | "confirmed" | "rejected" | "filled";
  created_at: string;
}

export interface PaperPosition {
  symbol: string;
  symbol_name: string;
  qty: number;
  avg_cost: number;
  market_price: number;
  market_value: number;
  pnl: number;
  pnl_pct: number;
  stop_loss_price: number;
}

export interface PaperOrder {
  id: number;
  signal_id: number | null;
  symbol: string;
  side: string;
  price: number;
  qty: number;
  fee: number;
  status: string;
  created_at: string;
}

export interface EquityPoint {
  date: string;
  equity: number;
  cash: number;
  nav: number;
}

export interface LivePosition {
  symbol: string;
  symbol_name: string;
  qty: number;
  avg_cost: number;
  market_price: number;
  market_value: number;
  pnl: number;
  pnl_pct: number;
}

export interface LiveOrder {
  id: number;
  signal_id: number | null;
  symbol: string;
  side: string;
  price: number;
  qty: number;
  status: string;
  created_at: string;
}

export interface LiveAccountSummary extends AccountSummary {
  available_cash: number;
  frozen: number;
}

export interface RiskStatus {
  max_position_pct: number;
  stop_loss_pct: number;
  circuit_breaker_pct: number;
  positions: PaperPosition[];
  circuit_breaker_triggered: boolean;
  notes: string[];
}

export interface NotificationItem {
  id: number;
  level: string;
  title: string;
  body: string;
  read: boolean;
  created_at: string;
}

export interface EtfMeta {
  symbol: string;
  name: string;
  category: string;
}
