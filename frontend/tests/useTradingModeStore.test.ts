import { beforeEach, describe, expect, it, vi } from "vitest";

const STORAGE_KEY = "qt_trading_mode";

vi.mock("../src/renderer/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../src/renderer/api/client")>();
  return {
    ...actual,
    api: {
      get: vi.fn(),
      post: vi.fn(),
      put: vi.fn(),
    },
  };
});

import { api } from "../src/renderer/api/client";
import { readStoredMode, useTradingModeStore } from "../src/renderer/stores/useTradingModeStore";

describe("useTradingModeStore", () => {
  beforeEach(() => {
    localStorage.clear();
    useTradingModeStore.setState({
      mode: "paper",
      available: ["paper"],
      liveEnabled: false,
      loaded: false,
    });
    vi.clearAllMocks();
  });

  it("persists the selected mode to localStorage", () => {
    useTradingModeStore.getState().setMode("live");
    expect(useTradingModeStore.getState().mode).toBe("live");
    expect(localStorage.getItem(STORAGE_KEY)).toBe("live");

    useTradingModeStore.getState().setMode("paper");
    expect(useTradingModeStore.getState().mode).toBe("paper");
    expect(localStorage.getItem(STORAGE_KEY)).toBe("paper");
  });

  it("reads the persisted mode from localStorage", () => {
    expect(readStoredMode()).toBe("paper");
    localStorage.setItem(STORAGE_KEY, "live");
    expect(readStoredMode()).toBe("live");
    localStorage.setItem(STORAGE_KEY, "invalid-value");
    expect(readStoredMode()).toBe("paper");
  });

  it("syncs availability from /trading/mode and falls back to paper when unavailable", async () => {
    vi.mocked(api.get).mockResolvedValue({
      current: "paper",
      available: ["paper"],
      live_enabled: false,
    });
    useTradingModeStore.setState({ mode: "live", available: ["paper", "live"], liveEnabled: true });

    await useTradingModeStore.getState().refresh();

    expect(api.get).toHaveBeenCalledWith("/trading/mode");
    expect(useTradingModeStore.getState().available).toEqual(["paper"]);
    expect(useTradingModeStore.getState().liveEnabled).toBe(false);
    expect(useTradingModeStore.getState().mode).toBe("paper");
    expect(useTradingModeStore.getState().loaded).toBe(true);
  });

  it("keeps the current mode when live is available", async () => {
    vi.mocked(api.get).mockResolvedValue({
      current: "paper",
      available: ["paper", "live"],
      live_enabled: true,
    });
    useTradingModeStore.setState({ mode: "live", available: ["paper"], liveEnabled: false });

    await useTradingModeStore.getState().refresh();

    expect(useTradingModeStore.getState().available).toEqual(["paper", "live"]);
    expect(useTradingModeStore.getState().liveEnabled).toBe(true);
    expect(useTradingModeStore.getState().mode).toBe("live");
  });

  it("falls back to paper-only when the endpoint fails", async () => {
    vi.mocked(api.get).mockRejectedValue(new Error("offline"));
    useTradingModeStore.setState({ mode: "live", available: ["paper", "live"], liveEnabled: true });

    await useTradingModeStore.getState().refresh();

    expect(useTradingModeStore.getState().available).toEqual(["paper"]);
    expect(useTradingModeStore.getState().liveEnabled).toBe(false);
    expect(useTradingModeStore.getState().mode).toBe("paper");
  });
});
