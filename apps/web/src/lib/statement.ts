import type { Transaction } from "./api";
import { CURRENCIES, dayKey, isMoneyIn, parseApiDate, type Currency } from "./utils";

/** The monthly statement covers the same window as the PDF: the last 30 days. */
export const STATEMENT_DAYS = 30;

export interface CurrencyTotals {
  moneyIn: number;
  moneyOut: number;
  net: number;
}

export interface StatementDay {
  key: string;
  date: Date;
  active: boolean;
}

export interface StatementFigures {
  periodStart: Date;
  periodEnd: Date;
  days: StatementDay[];
  activeDays: number;
  consistencyPct: number;
  totals: Record<Currency, CurrencyTotals>;
  entries: Transaction[];
}

/** Sums in whole cents so thirty days of entries never drift by a cent. */
function totalsFor(entries: Transaction[], currency: Currency): CurrencyTotals {
  let inCents = 0;
  let outCents = 0;
  for (const tx of entries) {
    if (tx.currency !== currency) continue;
    const cents = Math.round(parseFloat(tx.amount) * 100);
    if (Number.isNaN(cents)) continue;
    if (isMoneyIn(tx.tx_type)) inCents += cents;
    else outCents += cents;
  }
  return { moneyIn: inCents / 100, moneyOut: outCents / 100, net: (inCents - outCents) / 100 };
}

/**
 * Statement figures for the `days` calendar days ending on `today`, oldest
 * entry first. Currencies are reported side by side and never added together.
 */
export function buildStatement(
  transactions: Transaction[],
  today: Date = new Date(),
  days: number = STATEMENT_DAYS,
): StatementFigures {
  if (!Number.isInteger(days) || days < 1) {
    throw new RangeError(`days must be a positive integer, got ${days}`);
  }
  const calendar: StatementDay[] = [];
  for (let offset = days - 1; offset >= 0; offset -= 1) {
    const date = new Date(today.getFullYear(), today.getMonth(), today.getDate() - offset);
    calendar.push({ key: dayKey(date), date, active: false });
  }
  const byKey = new Map(calendar.map((day) => [day.key, day]));

  const entries = transactions
    .map((tx) => ({ tx, at: parseApiDate(tx.occurred_at) }))
    .filter(({ at }) => byKey.has(dayKey(at)))
    .sort((a, b) => a.at.getTime() - b.at.getTime())
    .map(({ tx, at }) => {
      const day = byKey.get(dayKey(at));
      if (day) day.active = true;
      return tx;
    });

  const activeDays = calendar.filter((day) => day.active).length;
  const totals = Object.fromEntries(
    CURRENCIES.map((currency) => [currency, totalsFor(entries, currency)]),
  ) as Record<Currency, CurrencyTotals>;

  return {
    periodStart: calendar[0].date,
    periodEnd: calendar[calendar.length - 1].date,
    days: calendar,
    activeDays,
    consistencyPct: Math.round((activeDays / days) * 100),
    totals,
    entries,
  };
}
