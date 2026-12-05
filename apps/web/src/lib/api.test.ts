import { describe, expect, it } from "vitest";
import { DEMO_TRADER_NAME, pickDefaultTrader } from "./api";

describe("pickDefaultTrader", () => {
  it("prefers the demo trader over newer traders", () => {
    const traders = [{ name: "Mai Chipo" }, { name: DEMO_TRADER_NAME }];
    expect(pickDefaultTrader(traders)?.name).toBe(DEMO_TRADER_NAME);
  });

  it("falls back to the newest trader", () => {
    expect(pickDefaultTrader([{ name: "Baba Tendai" }, { name: "Gogo" }])?.name).toBe("Baba Tendai");
  });

  it("returns undefined when there are no traders", () => {
    expect(pickDefaultTrader([])).toBeUndefined();
  });
});
