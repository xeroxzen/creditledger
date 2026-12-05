import { describe, expect, it } from "vitest";
import {
  dailySeries,
  formatMoney,
  formatMoneyShort,
  isMoneyIn,
  parseApiDate,
  txTypeLabel,
} from "./utils";

describe("formatMoney", () => {
  it("formats USD amounts cleanly", () => {
    expect(formatMoney(12, "USD")).toBe("$12.00");
    expect(formatMoney("1234.5", "USD")).toBe("$1,234.50");
  });

  it("formats ZiG amounts cleanly", () => {
    expect(formatMoney(150, "ZiG")).toBe("ZiG 150.00");
  });

  it("puts a real minus sign before the currency for negative amounts", () => {
    expect(formatMoney(-23.28, "USD")).toBe("−$23.28");
    expect(formatMoney(-5, "ZiG")).toBe("−ZiG 5.00");
  });

  it("has a short form for chart axes", () => {
    expect(formatMoneyShort(40.4, "USD")).toBe("$40");
    expect(formatMoneyShort(1500, "ZiG")).toBe("ZiG 1,500");
  });
});

describe("txTypeLabel", () => {
  it("maps domain transaction types to user-friendly labels", () => {
    expect(txTypeLabel("sale")).toBe("Sale");
    expect(txTypeLabel("purchase")).toBe("Stock");
    expect(txTypeLabel("loan_out")).toBe("Credit out");
  });
});

describe("isMoneyIn", () => {
  it("matches the API's income and outflow groups", () => {
    expect(isMoneyIn("sale")).toBe(true);
    expect(isMoneyIn("loan_in")).toBe(true);
    expect(isMoneyIn("purchase")).toBe(false);
    expect(isMoneyIn("expense")).toBe(false);
    expect(isMoneyIn("loan_out")).toBe(false);
  });
});

describe("parseApiDate", () => {
  it("reads a timestamp with no offset as UTC", () => {
    expect(parseApiDate("2026-12-05T13:04:24").toISOString()).toBe("2026-12-05T13:04:24.000Z");
  });

  it("keeps an explicit offset", () => {
    expect(parseApiDate("2026-12-05T13:04:24+02:00").toISOString()).toBe(
      "2026-12-05T11:04:24.000Z",
    );
    expect(parseApiDate("2026-12-05T13:04:24Z").toISOString()).toBe("2026-12-05T13:04:24.000Z");
  });
});

describe("dailySeries", () => {
  const today = new Date(2026, 11, 5, 15, 0, 0);
  const at = (day: number) => new Date(2026, 11, day, 10, 0, 0).toISOString();
  const txs = [
    { tx_type: "sale", amount: "12.00", currency: "USD", occurred_at: at(5) },
    { tx_type: "sale", amount: "8.50", currency: "USD", occurred_at: at(5) },
    { tx_type: "purchase", amount: "30.00", currency: "USD", occurred_at: at(5) },
    { tx_type: "expense", amount: "150.00", currency: "ZiG", occurred_at: at(5) },
    { tx_type: "sale", amount: "9.00", currency: "USD", occurred_at: at(3) },
    { tx_type: "sale", amount: "99.00", currency: "USD", occurred_at: at(1) },
    { tx_type: "sale", amount: "50.00", currency: "USD", occurred_at: "2026-11-01T10:00:00Z" },
  ];

  it("returns one point for each of the last 14 calendar days, oldest first", () => {
    const series = dailySeries(txs, "USD", 14, today);
    expect(series).toHaveLength(14);
    expect(series[0].key).toBe("2026-11-22");
    expect(series[13].key).toBe("2026-12-05");
  });

  it("keeps quiet days at zero and leaves out entries older than the window", () => {
    const series = dailySeries(txs, "USD", 14, today);
    const quiet = series.find((p) => p.key === "2026-12-04");
    expect(quiet).toMatchObject({ moneyIn: 0, moneyOut: 0 });
    const total = series.reduce((sum, p) => sum + p.moneyIn, 0);
    expect(total).toBeCloseTo(12 + 8.5 + 9 + 99);
  });

  it("never mixes currencies", () => {
    const usd = dailySeries(txs, "USD", 14, today)[13];
    const zig = dailySeries(txs, "ZiG", 14, today)[13];
    expect(usd).toMatchObject({ moneyIn: 20.5, moneyOut: 30 });
    expect(zig).toMatchObject({ moneyIn: 0, moneyOut: 150 });
  });
});
