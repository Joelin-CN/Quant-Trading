import { create } from "zustand";
import { api } from "../api/client";
import { mockParams } from "../api/mock";
import type { ParamGroups, ParamsResponse } from "../../shared/types";

interface ParamsState {
  groups: ParamGroups;
  version: number;
  loading: boolean;
  saving: boolean;
  usingMock: boolean;
  lastMessage: string;
  load: () => Promise<void>;
  updateGroup: (group: string, key: string, value: number | string | boolean) => void;
  save: () => Promise<boolean>;
  reset: () => Promise<void>;
  applyPreset: (name: "保守" | "均衡" | "激进") => void;
}

function preset(name: "保守" | "均衡" | "激进"): Partial<Record<string, Record<string, number | string | boolean>>> {
  if (name === "保守") {
    return { strategy: { momentum_fast: 30, trend_ma: 30, top_n: 1, buffer_rank: 4, fee_scenario: "conservative" }, risk: { max_position_pct: 0.4, stop_loss_pct: 0.06, circuit_breaker_pct: 0.1 } };
  }
  if (name === "激进") {
    return { strategy: { momentum_fast: 10, trend_ma: 10, top_n: 2, buffer_rank: 3, fee_scenario: "optimistic" }, risk: { max_position_pct: 0.8, stop_loss_pct: 0.1, circuit_breaker_pct: 0.2 } };
  }
  return {};
}

export const useParamsStore = create<ParamsState>((set, get) => ({
  groups: {},
  version: 1,
  loading: false,
  saving: false,
  usingMock: false,
  lastMessage: "",
  load: async () => {
    set({ loading: true });
    try {
      const res = await api.get<ParamsResponse>("/params");
      set({ groups: res.groups, version: res.version, loading: false, usingMock: false });
    } catch {
      set({ groups: mockParams.groups, version: mockParams.version, loading: false, usingMock: true, lastMessage: "后端不可达，使用本地缓存" });
    }
  },
  updateGroup: (group, key, value) => {
    const groups = { ...get().groups };
    groups[group] = { ...groups[group], [key]: value };
    set({ groups });
  },
  save: async () => {
    set({ saving: true });
    try {
      const res = await api.put<ParamsResponse>("/params", { groups: get().groups });
      set({ groups: res.groups, version: res.version, saving: false, lastMessage: "已保存，参数将在下次信号计算时生效" });
      localStorage.setItem("qt_params", JSON.stringify(res));
      return true;
    } catch (e) {
      localStorage.setItem("qt_params", JSON.stringify({ version: get().version, groups: get().groups }));
      set({ saving: false, lastMessage: `保存失败（${e instanceof Error ? e.message : e}），已缓存本地` });
      return false;
    }
  },
  reset: async () => {
    try {
      const res = await api.post<ParamsResponse>("/params/reset");
      set({ groups: res.groups, version: res.version, lastMessage: "已恢复默认参数" });
    } catch {
      set({ lastMessage: "后端不可达，无法重置" });
    }
  },
  applyPreset: (name) => {
    const p = preset(name);
    const groups = { ...get().groups };
    for (const [g, items] of Object.entries(p)) {
      groups[g] = { ...groups[g], ...items };
    }
    set({ groups, lastMessage: `已应用「${name}」预设，请点击保存` });
  },
}));

