import { create } from "zustand";
import { api } from "../api/client";
import { mockSentiment, mockWords } from "../api/mock";
import type { Bar, SentimentPoint, SentimentWord } from "../../shared/types";
import { ETF_POOL } from "./useMarketStore";

export const SENTIMENT_SYMBOLS = [
  { symbol: "ALL", name: "全网" },
  { symbol: "POOL", name: "池内汇总" },
  ...ETF_POOL.map((e) => ({ symbol: e.symbol, name: e.name })),
];

interface SentimentState {
  symbol: string;
  days: number;
  points: SentimentPoint[];
  words: SentimentWord[];
  prices: { date: string; price: number }[];
  loading: boolean;
  usingMock: boolean;
  setSymbol: (s: string) => void;
  fetch: () => Promise<void>;
}

export const useSentimentStore = create<SentimentState>((set, get) => ({
  symbol: "ALL",
  days: 30,
  points: [],
  words: [],
  prices: [],
  loading: false,
  usingMock: false,
  setSymbol: (s) => {
    set({ symbol: s });
    void get().fetch();
  },
  fetch: async () => {
    const { symbol, days } = get();
    set({ loading: true });
    try {
      const res = await api.get<{ points: SentimentPoint[] }>(`/sentiment?symbol=${symbol}&days=${days}`);
      const words = await api.get<SentimentWord[]>(`/sentiment/words?symbol=${symbol}`);
      let prices: { date: string; price: number }[] = [];
      if (symbol !== "ALL" && symbol !== "POOL") {
        const end = new Date().toISOString().slice(0, 10);
        const start = new Date(Date.now() - days * 86400000).toISOString().slice(0, 10);
        try {
          const bars = await api.get<{ bars: Bar[] }>(
            `/market/bars?symbol=${symbol}&period=1d&start=${start}&end=${end}&live=true`
          );
          prices = bars.bars.map((b) => ({ date: b.datetime.slice(0, 10), price: b.close }));
        } catch {
          prices = [];
        }
      }
      set({ points: res.points, words, prices, loading: false, usingMock: false });
    } catch {
      set({ points: mockSentiment, words: mockWords, prices: [], loading: false, usingMock: true });
    }
  },
}));
