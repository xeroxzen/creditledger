import { describe, expect, it } from "vitest";
import type { Transaction } from "./api";
import { buildStatement } from "./statement";

const TODAY = new Date(2026, 11, 5, 15, 0);

function tx(
  overrides: Partial<Transaction> & Pick<Transaction, "tx_type" | "amount" | "occurred_at">,
): Transaction {
  return {
    id: `${overrides.tx_type}-${overrides.occurred_at}-${overrides.amount}`,
    trader_id: "t1",
    source_message_id: null,
    item: "tomatoes",
    quantity: null,
    currency: "USD",
    counterparty: null,
    confidence: 0.95,
    is_edited: false,
    ...overrides,
  };
}

function localIso(year: number, month: number, day: number, hour = 10): string {
  return new Date(year, month, day, hour).toISOString();
}

describe("buildStatement", () => {
  it("covers 30 calendar days ending today", () => {
    const s = buildStatement([], TODAY);
    expect(s.days).toHaveLength(30);
    expect(s.periodEnd.getDate()).toBe(5);
    expect(s.periodStart).toEqual(new Date(2026, 10, 6));
    expect(s.activeDays).toBe(0);
    expect(s.consistencyPct).toBe(0);
  });

  it("keeps currencies apart and sums in cents", () => {
    const s = buildStatement(
      [
        tx({ tx_type: "sale", amount: "0.10", occurred_at: localIso(2026, 11, 5) }),
        tx({ tx_type: "sale", amount: "0.20", occurred_at: localIso(2026, 11, 5) }),
        tx({ tx_type: "purchase", amount: "30.00", occurred_at: localIso(2026, 11, 4) }),
        tx({ tx_type: "expense", amount: "150", currency: "ZiG", occurred_at: localIso(2026, 11, 4) }),
      ],
      TODAY,
    );
    expect(s.totals.USD).toEqual({ moneyIn: 0.3, moneyOut: 30, net: -29.7 });
    expect(s.totals.ZiG).toEqual({ moneyIn: 0, moneyOut: 150, net: -150 });
  });

  it("drops entries outside the window and orders the rest oldest first", () => {
    const s = buildStatement(
      [
        tx({ tx_type: "sale", amount: "5", occurred_at: localIso(2026, 11, 3) }),
        tx({ tx_type: "sale", amount: "9", occurred_at: localIso(2026, 10, 5) }),
        tx({ tx_type: "sale", amount: "7", occurred_at: localIso(2026, 10, 6) }),
      ],
      TODAY,
    );
    expect(s.entries.map((e) => e.amount)).toEqual(["7", "5"]);
    expect(s.activeDays).toBe(2);
    expect(s.consistencyPct).toBe(7);
  });

  it("rejects a non-positive window", () => {
    expect(() => buildStatement([], TODAY, 0)).toThrow(RangeError);
  });
});
