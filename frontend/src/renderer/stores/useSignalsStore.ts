import { create } from "zustand";
import { api } from "../api/client";
import { mockEquity, mockNotifications, mockOrders, mockPositions, mockRisk, mockSignals } from "../api/mock";
import type { EquityPoint, NotificationItem, PaperOrder, PaperPosition, RiskStatus, SignalItem } from "../../shared/types";

interface SignalsState {
  signals: SignalItem[];
  positions: PaperPosition[];
  orders: PaperOrder[];
  equity: EquityPoint[];
  risk: RiskStatus | null;
  notifications: NotificationItem[];
  loading: boolean;
  usingMock: boolean;
  fetchAll: () => Promise<void>;
  confirm: (id: number, decision: "confirm" | "reject") => Promise<boolean>;
}

export const useSignalsStore = create<SignalsState>((set) => ({
  signals: [],
  positions: [],
  orders: [],
  equity: [],
  risk: null,
  notifications: [],
  loading: false,
  usingMock: false,
  fetchAll: async () => {
    set({ loading: true });
    try {
      const [signals, positions, orders, equity, risk, notifications] = await Promise.all([
        api.get<SignalItem[]>("/signals?status=all"),
        api.get<PaperPosition[]>("/paper/positions"),
        api.get<PaperOrder[]>("/paper/orders"),
        api.get<EquityPoint[]>("/paper/equity"),
        api.get<RiskStatus>("/risk/status"),
        api.get<NotificationItem[]>("/notifications"),
      ]);
      set({ signals, positions, orders, equity, risk, notifications, loading: false, usingMock: false });
    } catch {
      set({ signals: mockSignals, positions: mockPositions, orders: mockOrders, equity: mockEquity, risk: mockRisk, notifications: mockNotifications, loading: false, usingMock: true });
    }
  },
  confirm: async (id, decision) => {
    try {
      await api.post(`/signals/${id}/confirm`, { decision });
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

