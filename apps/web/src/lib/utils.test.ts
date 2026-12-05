import { describe, expect, it } from "vitest";
import { formatMoney, txTypeLabel } from "./utils";

describe("formatMoney", () => {
  it("formats USD amounts cleanly", () => {
    expect(formatMoney(12, "USD")).toBe("$12.00");
    expect(formatMoney("1234.5", "USD")).toBe("$1,234.50");
  });

  it("formats ZiG amounts cleanly", () => {
    expect(formatMoney(150, "ZiG")).toBe("ZiG 150.00");
  });
});

describe("txTypeLabel", () => {
  it("maps domain transaction types to user-friendly labels", () => {
    expect(txTypeLabel("sale")).toBe("Sale");
    expect(txTypeLabel("purchase")).toBe("Stock");
    expect(txTypeLabel("loan_out")).toBe("Credit Out");
  });
});
