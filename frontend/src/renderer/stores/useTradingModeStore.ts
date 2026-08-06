import { create } from "zustand";
import { api } from "../api/client";
import type { TradingMode, TradingModeInfo } from "../../shared/types";

const STORAGE_KEY = "qt_trading_mode";

export function readStoredMode(): TradingMode {
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    return value === "live" ? "live" : "paper";
  } catch {
    return "paper";
  }
}

function writeStoredMode(mode: TradingMode): void {
  try {
    localStorage.setItem(STORAGE_KEY, mode);
  } catch {
    // localStorage unavailable (e.g. privacy mode): keep in-memory only.
  }
}

interface TradingModeState {
  mode: TradingMode;
  available: TradingMode[];
  liveEnabled: boolean;
  loaded: boolean;
  setMode: (mode: TradingMode) => void;
  refresh: () => Promise<void>;
}

export const useTradingModeStore = create<TradingModeState>((set, get) => ({
  mode: readStoredMode(),
  available: ["paper"],
  liveEnabled: false,
  loaded: false,
  setMode: (mode) => {
    set({ mode });
    writeStoredMode(mode);
  },
  refresh: async () => {
    try {
      const info = await api.get<TradingModeInfo>("/trading/mode");
      const available: TradingMode[] =
        Array.isArray(info.available) && info.available.length > 0
          ? info.available
          : ["paper"];
      const current = available.includes(get().mode) ? get().mode : (available[0] ?? "paper");
      set({ mode: current, available, liveEnabled: info.live_enabled, loaded: true });
    } catch {
      set({ mode: "paper", available: ["paper"], liveEnabled: false, loaded: true });
    }
  },
}));
