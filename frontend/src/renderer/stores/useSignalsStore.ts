import { create } from "zustand";
import { api, tradingEndpoint } from "../api/client";
import { mockAccount, mockEquity, mockNotifications, mockOrders, mockPerformance, mockPositions, mockRisk, mockSignals } from "../api/mock";
import { useTradingModeStore } from "./useTradingModeStore";
import type { AccountSummary, EquityPoint, NotificationItem, PaperOrder, PaperPerformance, PaperPosition, RiskStatus, SignalItem, TradingMode } from "../../shared/types";

interface SignalsState {
  signals: SignalItem[];
  positions: PaperPosition[];
  orders: PaperOrder[];
  equity: EquityPoint[];
  account: AccountSummary | null;
  performance: PaperPerformance | null;
  risk: RiskStatus | null;
  notifications: NotificationItem[];
  loading: boolean;
  usingMock: boolean;
  fetchAll: () => Promise<void>;
  confirm: (id: number, decision: "confirm" | "reject", mode: TradingMode) => Promise<boolean>;
  resetPaper: (mode: TradingMode) => Promise<boolean>;
}

export const useSignalsStore = create<SignalsState>((set) => ({
  signals: [],
  positions: [],
  orders: [],
  equity: [],
  account: null,
  performance: null,
  risk: null,
  notifications: [],
  loading: false,
  usingMock: false,
  fetchAll: async () => {
    set({ loading: true });
    const mode = useTradingModeStore.getState().mode;
    try {
      const [signals, positions, orders, equity, account, performance, risk, notifications] = await Promise.all([
        api.get<SignalItem[]>("/signals?status=all"),
        api.get<PaperPosition[]>(tradingEndpoint(mode, "/positions")),
        api.get<PaperOrder[]>(tradingEndpoint(mode, "/orders")),
        api.get<EquityPoint[]>(tradingEndpoint(mode, "/equity")),
        api.get<AccountSummary>(tradingEndpoint(mode, "/account")),
        api.get<PaperPerformance>(tradingEndpoint(mode, "/performance")),
        api.get<RiskStatus>(`/risk/status?mode=${mode}`),
        api.get<NotificationItem[]>("/notifications"),
      ]);
      set({ signals, positions, orders, equity, account, performance, risk, notifications, loading: false, usingMock: false });
    } catch {
      set({ signals: mockSignals, positions: mockPositions, orders: mockOrders, equity: mockEquity, account: mockAccount, performance: mockPerformance, risk: mockRisk, notifications: mockNotifications, loading: false, usingMock: true });
    }
  },
  confirm: async (id, decision, mode) => {
    try {
      await api.post(`/signals/${id}/confirm`, { decision, mode });
      await get().fetchAll();
      return true;
    } catch {
      return false;
    }
  },
  resetPaper: async (mode) => {
    try {
      await api.post(tradingEndpoint(mode, "/reset"));
      await get().fetchAll();
      return true;
    } catch {
      return false;
    }
  },
}));

function get(): SignalsState {
  return useSignalsStore.getState();
}
