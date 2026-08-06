/** Offline mock data so the UI is demonstrable without the backend running. */

import type {
  AccountSummary,
  BarsResponse,
  EquityPoint,
  NotificationItem,
  PaperPerformance,
  PaperOrder,
  PaperPosition,
  ParamsResponse,
  Quote,
  RiskStatus,
  SentimentPoint,
  SentimentWord,
  SignalItem,
} from "../../shared/types";

function mockBars(symbol: string, count: number): BarsResponse {
  const base = 3 + ((symbol.charCodeAt(0) % 10) / 10);
  const bars = [];
  let price = base;
  const start = new Date("2026-01-01");
  for (let i = 0; i < count; i += 1) {
    const dt = new Date(start.getTime() + i * 86400000);
    const drift = Math.sin(i / 12) * 0.05 + (Math.random() - 0.48) * 0.03;
    const open = price;
    const close = Math.max(0.2, open * (1 + drift));
    const high = Math.max(open, close) * (1 + Math.random() * 0.01);
    const low = Math.min(open, close) * (1 - Math.random() * 0.01);
    bars.push({
      datetime: dt.toISOString().slice(0, 10),
      open: +open.toFixed(3),
      high: +high.toFixed(3),
      low: +low.toFixed(3),
      close: +close.toFixed(3),
      volume: Math.round(1e6 + Math.random() * 9e6),
    });
    price = close;
  }
  return { symbol, period: "1d", bars };
}

export const mockQuote: Quote = {
  symbol: "510300",
  name: "沪深300ETF",
  price: 4.714,
  change_pct: 1.35,
  volume: 1.42e9,
  updated_at: "2026-08-05",
};

export const mockAccount: AccountSummary = {
  initial_capital: 1000,
  cash: 418,
  equity: 1000,
  nav: 1,
};

export const mockPerformance: PaperPerformance = {
  total_return: 0.052,
  annual_return: 0.048,
  sharpe: 0.86,
  sortino: 1.12,
  max_drawdown: -0.062,
  win_rate: 0.42,
  trade_count: 14,
  annual_turnover: 6.5,
  turnover_per_year: 6.5,
  final_equity: 1052,
};

export const mockSentiment: SentimentPoint[] = Array.from({ length: 30 }, (_, i) => {
  const day = new Date(2026, 6, 8 + i);
  const score = 50 + Math.round(25 * Math.sin(i / 4) + (Math.random() - 0.5) * 12);
  return {
    date: day.toISOString().slice(0, 10),
    score: Math.max(0, Math.min(100, score)),
    pos: 0.6,
    neu: 0.1,
    neg: 0.3,
    news_count: 10 + Math.round(Math.random() * 40),
  };
});

export const mockWords: SentimentWord[] = [
  { word: "科技股", value: 90, sentiment: "positive" },
  { word: "上涨", value: 85, sentiment: "positive" },
  { word: "回购", value: 76, sentiment: "positive" },
  { word: "净利预增", value: 70, sentiment: "positive" },
  { word: "北向资金流入", value: 64, sentiment: "positive" },
  { word: "美联储", value: 58, sentiment: "neutral" },
  { word: "地缘风险", value: 52, sentiment: "negative" },
  { word: "下跌", value: 47, sentiment: "negative" },
];

export const mockParams: ParamsResponse = {
  version: 1,
  groups: {
    strategy: {
      momentum_fast: 20,
      momentum_slow: 60,
      trend_ma: 20,
      trend_ma_long: 60,
      market_trend_ma: 20,
      top_n: 2,
      max_holdings: 2,
      buffer_rank: 3,
      fee_scenario: "optimistic",
      commission_rate: 0.00005,
      min_commission: 5,
      slippage: 0.001,
      lot_size: 100,
    },
    risk: { max_position_pct: 0.6, stop_loss_pct: 0.08, circuit_breaker_pct: 0.15, max_holdings: 2 },
    data: { source: "akshare", retry: 3, timeout: 20, minute_build_enabled: true },
    sentiment: { news_weight: 0.4, structure_weight: 0.4, heat_weight: 0.2, extreme_high: 75, extreme_low: 25 },
  },
};

export const mockSignals: SignalItem[] = [
  {
    id: 1,
    trade_date: "2026-08-04",
    symbol: "512890",
    symbol_name: "红利低波ETF",
    action: "buy",
    score: 1,
    reason: "dual-momentum top rank (demo)",
    est_cost: 590,
    status: "pending",
    created_at: "2026-08-05T15:40:00",
  },
];

export const mockPositions: PaperPosition[] = [
  {
    symbol: "512890",
    symbol_name: "红利低波ETF",
    qty: 500,
    avg_cost: 1.1852,
    market_price: 1.164,
    market_value: 582,
    pnl: -10.6,
    pnl_pct: -0.0179,
    stop_loss_price: 1.0904,
  },
];

export const mockOrders: PaperOrder[] = [
  {
    id: 1,
    signal_id: 1,
    symbol: "512890",
    side: "buy",
    price: 1.1752,
    qty: 500,
    fee: 5,
    status: "filled",
    created_at: "2026-08-05T09:30:00",
  },
];

export const mockEquity: EquityPoint[] = Array.from({ length: 20 }, (_, i) => ({
  date: new Date(2026, 6, 8 + i).toISOString().slice(0, 10),
  equity: +(1000 - i * 0.7).toFixed(2),
  cash: +(400 - i).toFixed(2),
  nav: +(1 - i * 0.0007).toFixed(4),
}));

export const mockRisk: RiskStatus = {
  max_position_pct: 0.6,
  stop_loss_pct: 0.08,
  circuit_breaker_pct: 0.15,
  positions: mockPositions,
  circuit_breaker_triggered: false,
  notes: [],
};

export const mockNotifications: NotificationItem[] = [
  { id: 1, level: "info", title: "信号已生成", body: "512890 买入信号待确认", read: false, created_at: "2026-08-05T15:40:00" },
];

export function getMockBars(symbol: string, period: string, start?: string, end?: string): BarsResponse {
  const count = period === "1d" ? 140 : 96;
  const res = mockBars(symbol, count);
  if (start) res.bars = res.bars.filter((b) => b.datetime >= start);
  if (end) res.bars = res.bars.filter((b) => b.datetime <= end);
  return res;
}
