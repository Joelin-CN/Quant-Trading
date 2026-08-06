import { describe, expect, it } from "vitest";
import { tradingEndpoint } from "../src/renderer/api/client";

describe("tradingEndpoint", () => {
  it("prepends the mode for paper", () => {
    expect(tradingEndpoint("paper", "/account")).toBe("/paper/account");
    expect(tradingEndpoint("paper", "positions")).toBe("/paper/positions");
  });

  it("prepends the mode for live", () => {
    expect(tradingEndpoint("live", "/account")).toBe("/live/account");
    expect(tradingEndpoint("live", "/orders")).toBe("/live/orders");
  });

  it("does not double slash when path has no leading slash", () => {
    expect(tradingEndpoint("paper", "equity")).toBe("/paper/equity");
  });
});
