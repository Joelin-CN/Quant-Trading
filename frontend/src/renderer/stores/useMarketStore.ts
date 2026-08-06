import { create } from "zustand";
import { api } from "../api/client";
import { getMockBars, mockQuote } from "../api/mock";
import type { Bar, Quote } from "../../shared/types";

export const ETF_POOL = [
  { symbol: "510300", name: "沪深300ETF", category: "宽基" },
  { symbol: "510500", name: "中证500ETF", category: "宽基" },
  { symbol: "159915", name: "创业板ETF", category: "成长" },
  { symbol: "588000", name: "科创50ETF", category: "成长" },
  { symbol: "512890", name: "红利低波ETF", category: "防守" },
  { symbol: "518880", name: "黄金ETF", category: "另类" },
  { symbol: "511010", name: "国债ETF", category: "债券" },
  { symbol: "513100", name: "纳指ETF", category: "跨境" },
];

export const PERIODS = [
  { key: "1m", label: "1分" },
  { key: "5m", label: "5分" },
  { key: "15m", label: "15分" },
  { key: "30m", label: "30分" },
  { key: "60m", label: "60分" },
  { key: "1d", label: "日" },
  { key: "1w", label: "周" },
  { key: "1M", label: "月" },
];

export const RANGES = [
  { key: "1w", label: "近1周", days: 7 },
  { key: "1m", label: "近1月", days: 31 },
  { key: "3m", label: "近3月", days: 92 },
  { key: "6m", label: "近半年", days: 183 },
  { key: "1y", label: "近1年", days: 366 },
];

interface MarketState {
  symbol: string;
  period: string;
  range: string;
  bars: Bar[];
  quote: Quote | null;
  loading: boolean;
  usingMock: boolean;
  setSymbol: (s: string) => void;
  setPeriod: (p: string) => void;
  setRange: (r: string) => void;
  fetchBars: () => Promise<void>;
}

export const useMarketStore = create<MarketState>((set, get) => ({
  symbol: "510300",
  period: "1d",
  range: "3m",
  bars: [],
  quote: null,
  loading: false,
  usingMock: false,
  setSymbol: (s) => {
    set({ symbol: s });
    void get().fetchBars();
  },
  setPeriod: (p) => {
    set({ period: p });
    void get().fetchBars();
  },
  setRange: (r) => {
    set({ range: r });
    void get().fetchBars();
  },
  fetchBars: async () => {
    const { symbol, period, range } = get();
    set({ loading: true });
    const days = RANGES.find((r) => r.key === range)?.days ?? 92;
    const end = new Date();
    const start = new Date(end.getTime() - days * 86400000);
    const startStr = start.toISOString().slice(0, 10);
    const endStr = end.toISOString().slice(0, 10);
    try {
      const res = await api.get<{ bars: Bar[] }>(
        `/market/bars?symbol=${symbol}&period=${period}&start=${startStr}&end=${endStr}&live=true`
      );
      const quote = await api.get<Quote>(`/market/quote?symbol=${symbol}`);
      set({ bars: res.bars, quote, loading: false, usingMock: false });
    } catch {
      const mock = getMockBars(symbol, period, startStr, endStr);
      set({ bars: mock.bars, quote: { ...mockQuote, symbol, name: ETF_POOL.find((e) => e.symbol === symbol)?.name ?? symbol }, loading: false, usingMock: true });
    }
  },
}));
